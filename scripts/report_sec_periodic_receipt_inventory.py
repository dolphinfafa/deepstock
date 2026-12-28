"""Verify locally held SEC originals and identify missing documents. No client or network activity."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
import re

from scripts.capture_sec_periodic_pairs import BASE, OUTPUT, DataStore, receipt
from scripts.capture_sec_periodic_risk_annuals import PREVIOUS, ROOT as ANNUALS
from scripts.capture_sec_spacing_supplement import SUPPLEMENT
from scripts.report_sec_periodic_issuer_inventory import (
    ALL, GUARDS, PROOF as INVENTORY, ROOT, SOURCE, earlier, pin, previous, require, submissions, write_json,
)


INDEX = "24e22885ad0627d3de8f5bd8e956f20a48718f722640930ad39ae84b2b9491fb"
PROOF = "9c7e61de32ea5901a84f703edbff88db7c6fea1b677d4f83cd8b52e522bc5d99"
ACCESSION = re.compile(r"(?<![0-9])[0-9]{10}-[0-9]{2}-[0-9]{6}(?![0-9])")
FOLDERS = (OUTPUT, OUTPUT / "prior-outlook/notices/periodics", OUTPUT / "prior-outlook/notices/primaries",
           OUTPUT / "prior-outlook/primary", OUTPUT / "linked-annual/supplement", SUPPLEMENT, SUPPLEMENT / "between",
           BASE / "sec-news-20261225", BASE / "us-live-amendments-20261228", ANNUALS)


def entries(doc, history):
    result = {}
    for item in doc["records"]:
        cik = item["cik"]
        current = history[cik][item["accession"]]
        prior = earlier(current, history[cik].values())
        require(pin(current) == item["report"] and [pin(v) for v in prior] == item["older"] and
                (len(prior), item["status"]) in ((0, "none"), (1, "one")), "Different original or comparator")
        for row in [current, *prior]:
            key = pin(row)
            require(key not in result, "Document occurs in multiple comparisons")
            result[key] = row
    require(len(result) == len({v["url"] for v in result.values()}) ==
            len({v["accession"] for v in result.values()}), "Ambiguous filing identity")
    return result


def find(entries):
    targets = {v["url"]: k for k, v in entries.items()}
    by_number = {v["accession"]: k for k, v in entries.items()}
    found, snapshot, other = {}, [], []
    for folder in FOLDERS:
        refs = []
        for path in sorted((folder / "receipts").glob("*.json")):
            text = path.read_text(encoding="utf-8")
            meta = json.loads(text)
            refs.append([path.stem, pin(meta)])
            key = targets.get(meta.get("url"))
            if key:
                require(key == path.stem and key not in found, "Different key or repeated primary receipt")
                found[key] = folder, pin(meta)
            else:
                require(path.stem not in entries, "Historical key with different URL")
                numbers = set(ACCESSION.findall(text)) & by_number.keys()
                for number in sorted(numbers):
                    other.append([by_number[number], folder.relative_to(BASE).as_posix(), pin(meta)])
        snapshot.append([folder.relative_to(BASE).as_posix(), refs])
    require(pin(snapshot[:-1]) == PREVIOUS and pin(snapshot) == INDEX, "Changed prior receipt directories")
    require(not any((SOURCE / "documents" / a[:10] / (a+".json.gz")).exists() for a in by_number),
            "New historical copy needs review")
    return found, other


def verify(rows, found, *, progress=False):
    available = {}
    stores = {f: DataStore(f) for f in {folder for folder, _ in found.values()}}
    for i, (key, (folder, version)) in enumerate(sorted(found.items()), 1):
        row = rows[key]
        body, ref = receipt(folder, stores[folder], row)
        timestamp = datetime.fromisoformat(ref["observed_at"])
        require(body and pin(ref) == version and timestamp > datetime.fromisoformat(row["accepted"]) and
                timestamp.year > 2024, "Changed receipt or historical observation requires review")
        available[key] = dict(source=folder.relative_to(BASE).as_posix(), receipt=version, local_by_cutoff=False)
        if progress and not i % 100:
            print("verified", i, flush=True)
    return available


def pair(row, held):
    key = row["report"]
    prior = row["older"]
    require((row["status"], len(prior)) in (("one", 1), ("none", 0)), "Ambiguous comparator")
    current = held.get(key)
    earlier = held.get(prior[0]) if prior else None
    if row["linked"]:
        require(current and current["source"] == OUTPUT.name and
                (not prior or earlier and earlier["source"] == OUTPUT.name), "Original linked copies unavailable")
    todo = [k for k in [key, *prior] if k not in held]
    status = ("no_comparator" if not prior else "complete" if not todo else "neither" if len(todo) == 2
              else "only_current" if current else "only_earlier")
    return dict(cik=row["cik"], form=row["form"], first=row["first"], history=pin(row), linked=row["linked"],
                earlier=earlier, current=current, status=status, need=todo)


def inspect(*, progress=False):
    inventory = previous(ROOT / "issuer-inventory", INVENTORY)
    history = submissions(SOURCE, set(inventory["issuers"]))
    require(pin(history) == ALL, "Different issuer roster or filings")
    rows = entries(inventory, history)
    require(len(rows) == 1370, "Different periodic document set")
    found, other = find(rows)
    retained = verify(rows, found, progress=progress)
    result = [pair(v, retained) for v in inventory["records"]]
    require(len(retained) + sum(len(v["need"]) for v in result) == len(rows) and
            sum(r["linked"] and r["status"] == "complete" for r in result) == 181,
            "Different coverage of original pairs")
    return dict(host="quantitative", inputs=[INVENTORY, ALL, INDEX], records=result, other_references=other,
                checked=len(retained), outcomes_examined=False, **GUARDS)


def profile(rows):
    return dict(originals=len(rows), held=sum(bool(r["current"]) for r in rows),
                earlier=sum(bool(r["earlier"]) for r in rows), status=Counter(r["status"] for r in rows),
                issuers=len({r["cik"] for r in rows if r["status"] == "complete"}),
                candidate_files=sum(len(r["need"]) for r in rows if r["status"] != "no_comparator"),
                all_missing=sum(len(r["need"]) for r in rows),
                sources=Counter(v["source"] for r in rows for v in (r["current"], r["earlier"]) if v))


def counts(doc):
    rows = doc["records"]
    extra = [r for r in rows if not r["linked"]]
    return dict(verified=doc["checked"], references=len(doc["other_references"]), all=profile(rows),
                linked=profile([r for r in rows if r["linked"]]), other=profile(extra),
                annual=profile([r for r in extra if r["form"] == "10-K"]),
                quarterly=profile([r for r in extra if r["form"] == "10-Q"]))


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Changed issuer receipt inventory")
    if save:
        path = ROOT / "held-inventory" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Different saved receipt inventory")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
