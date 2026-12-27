"""Check the eleven original operative forms named by the closed SEC amendment review."""
from __future__ import annotations

import argparse
from contextlib import closing
import json
import sqlite3

from scripts.capture_us_live_amendments import (
    BOUNDARY, FOLDER, GUARDS, ORIGINALS, SOURCE, TARGET, collect, locked, pin, preserve, require,
)
from scripts.report_us_live_amendments import (
    DEFAULT_ROOT, ISSUERS, DataStore, header, primary, snapshot, source,
)

REFERENCES = "7733d2e486b2b72b10870f71c79663caea76ae9b316acd58c08876b82097fea7"
REQUESTS = "aed9477fa5bd2c7035bb5f8b6157703d7d46237e00db8fc161d8e20e03ad8518"
SELECTION = "6a3c6cc09708f5592abaa678479e4cc4d98f6b0040366893e852a1db53a9c129"


def selection(annotations, group):
    links = {v["key"]: v for v in group["links"]}
    selected = []
    for row in annotations["records"]:
        key, code = row["key"], row["cik"]
        link = links[key]
        require(link["cik"] == code and pin(link) == row["link"] and link["at_link"] == row["choices"],
                "Changed original issuer, link or observation")
        keys = set(row["choices"] + row["matches"] + link["same_period"])
        require(keys <= set(link["candidates"]), "Not in the original candidate set")
        for candidate in sorted(keys):
            record = group["records"][candidate]
            require(record["form"] == "8-K" and record["complete"] and record["filers"] == [code]
                    and "2026-12-04" <= record["filed"] <= "2026-12-21", "Different filing, window or party")
            selected.append(dict(cik=code, amendment=key, original=candidate, source=record["sha"]))
    return selected


def requests(root=DEFAULT_ROOT):
    annotations = locked(FOLDER / "references", REFERENCES)
    group = locked(TARGET / "amendments", BOUNDARY)
    selected = selection(annotations, group)
    require(pin(selected) == SELECTION and len(selected) == len({x["original"] for x in selected}) == 11,
            "Changed fixed list")
    files, _, _ = source(root)
    verified = locked(TARGET / "issuers", ISSUERS)["observations"]
    store = DataStore()
    rows = []
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(root, db)
        for r in selected:
            key, code = r["original"], r["cik"]
            fact, raw, url = header(db, store, files[key], verified[key], {code})
            require(fact == group["records"][key] and fact["sha"] == r["source"], "Changed observed header")
            address = primary(raw, url, key, code, form="8-K")
            rows.append(dict(accession=key, cik=code, form="8-K", url=address, header=fact["sha"],
                             accepted=fact["accepted"], filed=fact["filed"], observed=fact["captured"]))
    return rows


def earlier_receipts(rows):
    """Check candidate filenames only. Do not open strategy documents, manifests or text."""
    prior = []
    for row in rows:
        key = row["accession"]
        path = SOURCE / "documents" / key[:10] / (key + ".json.gz")
        if path.exists():
            prior.append(row["accession"])
    return prior


def approved(rows, held):
    require(pin(rows) == REQUESTS and len(held) == 1, "Changed pilot list or earlier receipt")
    allowed = [r for r in rows if r["accession"] not in held]
    require(pin(allowed) == ORIGINALS and len(allowed) == 10, "Unexpected archive overlap")
    return allowed


def report(*, fetch=False, progress=False, save=False):
    rows = requests()
    held = earlier_receipts(rows)
    allowed = approved(rows, held)
    records = collect(fetch=fetch, progress=progress, selected=allowed)
    summary = dict(candidates=len(rows), excluded=len(held), received=len(records),
                   size=sum(r["size"] for r in records), first=min(r["observed"] for r in records),
                   last=max(r["observed"] for r in records))
    out = dict(sources=[BOUNDARY, REFERENCES, SELECTION, REQUESTS, ORIGINALS], candidates=rows,
               sealed=held, records=records, summary=summary, **GUARDS)
    return dict(proof=preserve(FOLDER, "original_receipts", out, save=save), **summary, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
