"""Check every initially uncertain C1 company name against the same report and the fixed direct-code control."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_printed_issuer import DIRECT, evidence
from scripts.cn_prior_text import extract, supplement
from scripts.report_cn_statement_units import BATCH
from scripts.report_cn_unshared_pages import (
    DEFAULT, LOCKS, READERS, ROOT, digest, expanded, load, load_text, locations, persist, pin, population, require, resolve,
)


REGISTER = "legal-identity"


def native(path, row, cache, stores, supplemental):
    file, sha = resolve(path, stores)
    require(sha == row["source"] == digest(file), "Different source bytes")
    if (cache / (sha + ".json.gz")).is_file():
        return load_text(path, row, cache, stores, supplemental)
    # The host may have kept only the PDF plus the proof. Re-read in memory without creating another text archive.
    item = dict(extract(file), source=sha)
    if supplemental:
        more = supplement(file, item)
        require(more and more["outcome"] == "expanded", "Different legacy result")
        item = dict(item, pages=dict(item["pages"], pypdf=more["pages"]), issues=dict(item["issues"], pypdf=[]))
    require(pin(item) == row["proof"] and not any(item["issues"].values())
            and all(len(v) == row["pages"] for v in item["pages"].values()), "Original text did not reproduce")
    return item


def inspect(base, host, cache, *, progress=False):
    entries, originals = {}, {}
    for s in BATCH[host]:
        packet, _ = population(base, s)
        rows = expanded(packet)
        stores = locations(base, s)
        selected = {p: r for p, r in rows.items() if r["status"] == "uncertain_name"}
        originals[s] = pin(selected)
        for p, r in sorted(selected.items()):
            require(p not in entries and r["source"] == packet["ledger"][p][0], "Changed receipt or overlap")
            item = None
            if r["complete"] and all(r[k]["identity"]["printed"] in DIRECT for k in READERS):
                alternate = packet["secondary"].get(p, {}).get("outcome") == "expanded"
                item = native(p, r, cache, stores, alternate)
            verdict = evidence(r, item)
            entries[p] = dict(origin=pin(r), scope=s, **verdict)
            if progress and not len(entries) % 100:
                print(json.dumps(dict(examined=len(entries))), flush=True)
    require(len(entries) == {"server": 6, "quantitative": 321}[host], "Changed original issuer population")
    return dict(host=host, records=entries, original=originals, provider_values_used=False, **LOCKS)


def report(base, host, cache, *, save=False, progress=False):
    data = inspect(base, host, cache, progress=progress)
    proof = pin(data)
    if save:
        require(persist(base / ROOT / REGISTER, data) == proof and load(base / ROOT / REGISTER, proof) == data,
                "Unreadable legal identity evidence")
    entries = data["records"]
    good = [v for v in entries.values() if v["status"] == "corroborated"]
    return dict(proof=proof, host=host, copies=len(entries), results=Counter(v["status"] for v in entries.values()),
                categories=Counter("+".join(v["categories"]) for v in good),
                short=sum(v["short"] for v in good), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(BATCH))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
