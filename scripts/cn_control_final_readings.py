"""Verify both native readers across the remaining 22 public 002563 filings."""
from __future__ import annotations

import argparse
import gc
import json
from pathlib import Path
import shutil

from scripts.cn_control_final_files import (
    COMPLETE, DEFAULT, PUBLICATIONS, RESERVE, ROOT, SAFETY, inspect, load, observation, persist, pin, requests, require,
    resolve,
)
from scripts.cn_control_disclosure_readings import ENGINES, cached, counts, norm, review


INDEX = "dc8f3b18ca7b33730eee30b956465963906cdb1635e86fb9dbab05ae02dea25a"


def original(base, p, entry):
    value = resolve(p, [base / ROOT / "additional"])
    require(value and observation(*value) == entry and shutil.disk_usage(base).free >= RESERVE, "Different local PDF")
    return value


def local(base, p, entry):
    source, version = original(base, p, entry)
    return cached(source, version, base / ROOT / "readings")


def ledger(base):
    receipt = load(base / ROOT / "pdfs", COMPLETE)
    require(receipt == inspect(base, requests(base)) and len(receipt["ledger"]) == 22, "Different 002563 evidence")
    return receipt["ledger"]


def audit(base, *, progress=False):
    documents = ledger(base)
    results = {}
    for i, (p, entry) in enumerate(sorted(documents.items()), 1):
        data, key = local(base, p, entry)
        results[p] = dict(text=key, source=entry[0], **review(data))
        if i % 5 == 0:
            gc.collect()
            if progress:
                print("verified", i, flush=True)
    return dict(host="quantitative", inputs=[PUBLICATIONS, COMPLETE], records=results, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = audit(base)
    require(pin(data) == INDEX, "Changed filing text measurements")
    if save:
        persist(base / ROOT / "readings-index", data)
    return dict(proof=INDEX, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
