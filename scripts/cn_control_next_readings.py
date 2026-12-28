"""Recover native readings where each selected control document is held."""
from __future__ import annotations

import argparse
import gc
import json
from pathlib import Path
import shutil

from scripts.cn_control_disclosure_readings import EARLIER, ENGINES, PAIRS, PREVIOUS, ROOT as CONTROL, cached, counts, norm, review
from scripts.cn_control_next_files import (
    COMPLETE, DEFAULT, PLAN, PUBLICATIONS, RESERVE, ROOT, SAFETY, inspect, load, observation, persist, pin, requests,
    require, resolve,
)
from scripts.cn_control_next_titles import dispatch, stores


INDEX = {"server": "446102bbe2671bee1429a43158b4805166ab2055d47e3299a0e15e7d72fe2d4b", "quantitative": "b8bebf6c991ab7091142a43dfb612380c509a8a5f9e8051a29007fb337e5d202"}


def assignments(base, host):
    documents = load(base / ROOT / "titles", PUBLICATIONS)
    allocation = load(base / ROOT / "assignment", PLAN)
    held = allocation["retained"]
    require(allocation["source"] == PUBLICATIONS and len(held) == 1, "Unverified prior server assignment")
    if host == "server":
        require(dispatch(base) == allocation, "Changed earlier PDF receipts")
        return held
    packet = load(base / ROOT / "pdfs", COMPLETE)
    prior = documents["retained"]
    found = packet["ledger"]
    require(host == "quantitative" and packet == inspect(base, requests(base)) and len(prior) == 8
            and not found.keys() & prior.keys() and not (found.keys() | prior.keys()) & held.keys()
            and (found.keys() | prior.keys() | held.keys()) == documents["documents"].keys(), "Changed local coverage")
    return found | prior


def local(base, path, expected, roots):
    original = resolve(path, roots)
    require(original and observation(*original) == expected, "Missing or changed publication file")
    file, version = original
    old = base.parent / "takeover-20261224" / "filing-readers30"
    folders = [old / n for n in PREVIOUS] + [base / tag / "readings" for tag in (PAIRS, EARLIER, CONTROL, ROOT)]
    saved = next((d for d in folders if (d / (version+".json.gz")).exists()), None)
    if not saved:
        require(shutil.disk_usage(base).free >= RESERVE, "Insufficient PDF reader reserve")
    return cached(file, version, saved or folders[-1])


def audit(base, host, *, progress=False):
    ledger = assignments(base, host)
    roots, results = stores(base), {}
    for i, (path, record) in enumerate(sorted(ledger.items()), 1):
        item, proof = local(base, path, record, roots)
        results[path] = dict(text=proof, source=record[0], **review(item))
        if i % 10 == 0:
            gc.collect()
            if progress:
                print("verified", i, flush=True)
    return dict(host=host, selection=PUBLICATIONS, ledger=pin(ledger), records=results, **SAFETY)


def report(host, *, base=DEFAULT.parent, save=False):
    packet = audit(base, host)
    require(pin(packet) == INDEX[host], "Changed later native reading")
    if save:
        persist(base / ROOT / "readings-index", packet)
    return dict(proof=pin(packet), summary=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=list(INDEX))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
