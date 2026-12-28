"""Compare six cumulative volumes to two pre-existing rounding intervals on Windows. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_monthly_closing_minutes import (
    DATES, ENTRIES, PREVIOUS, PROOFS, REUSED, ROOT, SAFETY, STORE, closing, extract, inventory, persist, pin,
    quantity, require, verify,
)
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_turnover_auction import AUCTION


BOUNDS = "64b1f371f755ea1ca8b77c5aa7a689c222067c84d15b5f31141ac944aedef038"
PROOF = "321d365a1de654033db025fa37d1b16d4b969d6c29ab463b1bfc956885788eb6"
LABELS = tuple(range(895, 901))


def position(value, interval):
    low, high = interval
    require(all(type(n) is int for n in (value, low, high)) and value >= 0 and 0 <= low <= high,
            "Invalid cumulative quantity or share interval")
    return -1 if value < low else int(value > high)


def check(symbol, day, values, item, limits):
    require((day, symbol) == (limits["day"], limits["symbol"]) == (item["day"], item["symbol"]),
            "Different closing key")
    checkup = closing(symbol, day, values)
    require(all(item[k] == v for k, v in checkup.items()) and checkup["grid"] == "complete",
            "Prior grid or observations changed")
    first, second = limits["bounds"]
    results = []
    for t, digest in zip(LABELS, item["prefix"], strict=True):
        total = sum(n for k, n in values if k <= t)
        require(quantity(symbol, day, total) == digest, "Changed cumulative quantity")
        results.append([position(total, first), position(total, second)])
    return dict(day=day, symbol=symbol, source=pin(item), limits=pin(limits), comparisons=results)


def inspect(root):
    previous = load(root / "checks", PROOFS[2])
    intervals = load(root / "bounds", BOUNDS)
    require(intervals["host"] == "server" and intervals["inputs"] == [DATES, PREVIOUS, AUCTION]
            and previous["host"] == "quantitative" and previous["stage"] == 2, "Different source scope")
    records = []
    for job, item, pair in zip(inventory(root, 2), previous["records"], intervals["records"], strict=True):
        day, symbol, row = job
        source = root.parent / STORE.name if symbol in REUSED else root
        raw, ref = verify(source, row)
        require(item["receipt"] == ref and item["file"] == pin(row), "Changed minute file")

        def calculate(code, session, data):
            return check(code, session, data, item, pair)

        record, = extract(raw, symbol, [day], compute=calculate)
        records.append(record)
    require([(v["day"], v["symbol"]) for v in records] == list(ENTRIES), "Partial closing register")
    return dict(host="quantitative", inputs=[PROOFS[2], BOUNDS], records=records, **SAFETY)


def report(root=ROOT, *, save=False):
    doc = inspect(root)
    require(pin(doc) == PROOF, "Changed minute interval audit")
    if save:
        persist(root / "intervals", doc)
    counts = Counter(t for r in doc["records"] for t, row in zip(LABELS, r["comparisons"], strict=True)
                     if row == [0, 0])
    return dict(proof=PROOF, counts=counts, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
