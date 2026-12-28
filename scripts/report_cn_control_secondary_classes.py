"""Compare both management conventions independently on original and disputed 002564 dates."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_secondary_classes import BASES, PROOF as CLASSES, SOURCE
from scripts.report_cn_control_secondary_ledger import (
    CODE, DATED, DATES, DEFAULT, PRIOR, PROOF as PREVIOUS, RATES, ROOT, SAFETY, SERIES, SYMBOL, comparisons,
    inputs, intervals, load, matches, observations, persist, pin, pinned_sessions, rates, require, stats,
)


PROOF = "36c9bd499c53196855a43b2e8b2d0e71ad61df463683edead4547ea0b8e24d6a"


def targets(rows, key):
    width = BASES[key]
    require(rows.keys() == DATED.keys(), "Mismatched issuer changes")
    markers = {(day, int(i)): m for day, row in rows.items() for i, m in row["tests"][key]["markers"].items()}
    require(set(markers) == {(d, i) for d in DATED for i in range(-width, width+1)}, "Missing sensitivity")
    return markers


def timing(day, matched, key):
    dates = [d for d, fields in matched.items() if fields[key]]
    available = [d for d in dates if max(d, DATED[d][0]) <= day]
    if available:
        return "earlier" if min(max(d, DATED[d][0]) for d in available) < day else "same_day"
    return "later" if dates else "none"


def compare(prior, sources, first, second, current):
    tests = {(key, d, i): mark for key, group in sources.items() for (d, i), mark in group.items()}
    results = comparisons(first, second, tests, code=CODE)
    live = intervals(current, code=CODE)
    output = {}
    for key, width in BASES.items():
        subset = {(d, i): field for (k, d, i), field in results.items() if k == key}
        values = matches(sources[key], subset, live, range(-width, width+1))
        types = {k: timing(prior["day"], values, k) for k in (*RATES, "float")}
        edges = [[d, i, k] for (d, i), field in subset.items() for k in RATES if field[k] == "edge"]
        output[key] = dict(matches=values, types=types, edges=edges)
    return dict(day=prior["day"], source=pin(prior), unknown=prior["unknown"], different=prior["different"],
                checks=output)


def inspect(base, *, progress=False):
    source = load(base / ROOT / "classes", CLASSES)
    rejected = load(base / ROOT / "comparison", PREVIOUS)
    require(source["inputs"][0] == SOURCE and rejected["inputs"][:3] == [SOURCE, DATES, SERIES]
            and source["host"] == "quantitative" and rejected["host"] == "server", "Different evidence series")
    sources = {k: targets(source["rows"], k) for k in BASES}
    originals = load(base / PRIOR / "full-comparison", DATES)["records"][SYMBOL]
    a, b = observations(base)
    secondary = a | b
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    records = []
    for r, prior in zip(originals, rejected["records"], strict=True):
        day = r["day"]
        require(day == prior["day"], "Shifted calendar")
        if "different" not in r:
            require(r == prior, "Altered missing date")
            records.append(r)
            continue
        values = inputs(day, read, secondary, symbol=SYMBOL)
        require(rates(*values) == r["readings"]["current"] and r["different"] == prior["different"],
                "Disagreement in source rate")
        records.append(compare(prior, sources, *values))
        if progress and len(records) % 100 == 0:
            print("verified", len(records), flush=True)
    return dict(host="server", inputs=[CLASSES, PREVIOUS], records=records, **SAFETY)


def counts(data):
    rows = [r for r in data["records"] if "checks" in r]
    summary = {}
    for key in BASES:
        active = [r["checks"][key] for r in rows]
        unresolved = [r["checks"][key] for r in rows if r["unknown"]]
        clocks = {f: Counter(row["types"][f] for row in active) for f in (*RATES, "float")}
        summary[key] = dict(all=stats(active), unknown=stats(unresolved), clocks=clocks)
    return summary


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed register comparison")
    if save:
        persist(base / ROOT / "joint", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
