"""Recover both native text layers for the additional dated windows."""
from __future__ import annotations

import argparse
import gc
import json
from pathlib import Path
import shutil

from scripts.cn_paired_share_pages import inspect_pages, regions
from scripts.cn_paired_share_readings import (
    ENGINES, PREVIOUS, ROOT as PAIRS, cached, counts, index, norm, stores,
)
from scripts.cn_preceding_share_files import (
    COMPLETE, DEFAULT, PLAN, PRIOR, PUBLICATIONS, RESERVE, ROOT, SAFETY, inspect, load, observation,
    persist, pin, requests, require, resolve,
)


INDEX = {"first": "0474465d33b5d0cc4e602e2682b40a483069531cd12d88ff23ecbc9db3b4ca12", "complete": "52dfc50eeaa67354b9ca3689570f9a30cc26a7fa0e2b43a1ebc6f3020ecf197d"}


def assignments(base, first):
    docs = load(base / ROOT / "titles", PUBLICATIONS)
    allocation = load(base / ROOT / "assignment", PLAN)
    proof = PRIOR if first else COMPLETE
    packet = load(base / ROOT / "pdfs", proof)
    require(packet == inspect(base, requests(base), first=first) and not allocation["retained"],
            "Different earlier document assignment")
    found = packet["ledger"]
    require(not found.keys() & docs["retained"].keys(), "Repeated earlier PDF")
    schedule = found if first else found | docs["retained"]
    require(len(schedule) == (6 if first else 177) and
            (first or schedule.keys() == docs["documents"].keys()), "Changed earlier support")
    return schedule


def local(base, path, expected, roots, *, refresh=False):
    entry = resolve(path, roots)
    require(entry and observation(*entry) == expected, "Unexpected local file or receipt")
    file, version = entry
    folder = base / ROOT / "readings"
    area = base.parent / "takeover-20261224" / "filing-readers30"
    prior = [area / n for n in PREVIOUS] + [base / PAIRS / 'readings']
    folder = next((d for d in prior if (d / (version + ".json.gz")).exists()), folder)
    if refresh or not (folder / (version + ".json.gz")).exists():
        require(shutil.disk_usage(base).free >= RESERVE, "Local PDF reading reserve low")
    return cached(file, version, folder, refresh=refresh)


def review(data):
    info = index(data)
    require(info["clean"], "Missing native text receipt")
    page_info = regions(data)
    return dict(**info, positions=pin(page_info), events=inspect_pages(page_info))


def audit(base, first, *, progress=False):
    ledger = assignments(base, first)
    roots, results = stores(base), {}
    for i, (p, row) in enumerate(sorted(ledger.items()), 1):
        item, proof = local(base, p, row, roots)
        results[p] = dict(text=proof, source=row[0], **review(item))
        if i % 10 == 0:
            gc.collect()
        if progress and (i % 20 == 0 or i == len(ledger)):
            print("verified", i, flush=True)
    return dict(host="quantitative", selection=PUBLICATIONS, ledger=pin(ledger), records=results, **SAFETY)


def report(base=DEFAULT.parent, *, first=False, save=False):
    packet = audit(base, first)
    proof = INDEX["first" if first else "complete"]
    require(pin(packet) == proof, "Different historical PDF reading")
    if save:
        persist(base / ROOT / "readings-index", packet)
    return dict(proof=proof, summary=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
