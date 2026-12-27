"""Audit all September reports against the original positions without amending any register."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import INVENTORY, ROOT, ledger, locations, manifest
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_fields import HELD_SOURCES
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.cn_september_attribution import inspect, original
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_prior_readings import expanded


def cohort(scope, i, row):
    if scope != "additional":
        return scope
    if i >= 6656:
        return "later"
    return "design" if original(row) in ("missing", "current_only") else "earlier_control"


def audit(scope, files, stores, cache, folder, *, refresh=False, progress=False):
    records = {}
    for i, (path, row) in enumerate(sorted(files.items())):
        if not row["period"].endswith("0930"):
            continue
        found = inspect(path, row, stores, cache, folder, refresh=refresh)
        records[path] = dict(cohort=cohort(scope, i, row), **found)
        if progress and (len(records) == 1 or len(records) % 100 == 0):
            print(json.dumps(dict(verified=len(records))), flush=True)
    return records


def measure(base, collection, cache, folder, reading, *, refresh=False, progress=False):
    require(collection in INVENTORY and DIGEST.fullmatch(reading), "Unknown population or digest")
    source = open_register(base / ROOT / "readings", reading)
    receipts = ledger(base, collection)
    schedule = manifest(base, collection)
    require(source["versions"] == VERSIONS and not source["returns_examined"] and source["holdout_locked"]
            and not source["strategy_input_approved"] and source["ledger"] == receipts
            and source["records"].keys() == receipts.keys() == schedule.keys()
            and source["source"] == pin(schedule) == INVENTORY[collection][2]
            and source["host"] == ("server" if collection == "server" else "quantitative")
            and pin({k: r["proof"] for k, r in source["records"].items()}) == source["texts"],
            "September documentary source changed")
    if collection in HELD_SOURCES:
        require([reading, pin(receipts)] == HELD_SOURCES[collection], "Wrong control inputs")
    files = expanded(source)
    require(all([r["period"], r["code"]] == schedule[p][:2] and r["source"] == receipts[p][0]
                for p, r in files.items()), "Unrelated period, issuer or original document")
    # Never feed a second-pass legacy stream into a native page rule.
    subset = source["records"]
    records = audit(collection, subset, locations(base, collection), cache, folder, refresh=refresh, progress=progress)
    for path, r in records.items():
        r["registered"] = pin(files[path])
        if files[path] != subset[path]:
            require(not subset[path]["complete"] and r["result"] == "incomplete", "Native grid was replaced")
            r["result"] = "legacy"
    return dict(host=source["host"], scope=collection, versions=VERSIONS, archive=reading, ledger=pin(receipts),
                examined=len(files), records=records, provider_values_used=False, returns_examined=False, **LOCKS)


def counts(items):
    found = [r for r in items if r["result"] in ("additional", "confirmed")]
    checked = [r for r in items if "comparison" in r]
    return dict(reports=len(items), outcomes=Counter(r["result"] for r in items),
                grids=Counter(r["grid"] for r in items if "grid" in r),
                original=Counter(r["previous"] for r in items), reviewed=len(checked),
                mismatches=sum(c["comparison"]["current_conflict"] or c["comparison"]["prior_conflict"]
                               for c in checked),
                shared=sum(c["comparison"]["common"] for c in checked),
                before=sum(c["comparison"]["before"] for c in checked),
                scales=Counter(str(w["scale"]) for w in found),
                split_labels=sum(any(len(p["label"]) == 2 for p in w["trace"]["positions"]) for w in found),
                years=Counter(r["period"][:4] for r in found if r["result"] == "additional"))


def summarize(records):
    items = list(records.values())
    return dict(total=counts(items), cohorts={k: counts([r for r in items if r["cohort"] == k])
               for k in sorted({r["cohort"] for r in items})})


def report(base, collection, cache, folder, reading, *, save=False, refresh=False, progress=False):
    packet = measure(base, collection, cache, folder, reading, refresh=refresh, progress=progress)
    if save:
        require(persist(base / ROOT / "september", packet) == pin(packet), "September evidence changed")
    return dict(proof=pin(packet), scope=collection, archive=reading, examined=packet["examined"],
                **summarize(packet["records"]), provider_values_used=False, returns_examined=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("collection", choices=sorted(INVENTORY))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--reading", required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
