"""Test the complete seven-row register on unchanged archived 002564 dates."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_secondary_ledger import CODE, DATES as DATED, OFFSETS, PROOF as REGISTER, ROOT
from scripts.report_cn_control_release_bases import (
    DATES, DEFAULT, PRIOR, PROOF as SERIES, RATES, ROOT as PREVIOUS, SAFETY, comparisons, inputs,
    intervals, load, observations, persist, pin, pinned_sessions, rates, require,
)
from scripts.report_cn_control_publication_balance import NOTICE


SYMBOL = CODE + ".SZ"
PROOF = "c9e4178cfdd8c581e51bc7c5b3e76afb1b690296abae0663ddc51e507bc2da9b"


def fixed(sources):
    require(sources.keys() == DATED.keys(), "Changed issuer date set")
    result = {}
    for day, source in sorted(sources.items()):
        require(source["published"] == DATED[day][0] and set(source["opened"]) == {str(i) for i in OFFSETS},
                "Incomplete issued classes")
        for key, marker in source["opened"].items():
            result[day, int(key)] = marker
    return result


def matches(tests, values, live, offsets=OFFSETS):
    require(tests.keys() == values.keys(), "Inconsistent precision checks")
    results = {}
    for day in DATED:
        current = {k: [] for k in (*RATES, "float")}
        for i in offsets:
            rates_at_point = values[day, i]
            if tests[day, i] == live:
                current["float"].append(i)
            for field in RATES:
                if rates_at_point[field] != "out":
                    current[field].append(i)
        results[day] = current
    return results


def inspect(base, *, progress=False):
    source = load(base / ROOT / "register", REGISTER)
    require(source["host"] == "quantitative", "Wrong source")
    candidates = fixed(source["rows"])
    originals = load(base / PRIOR / "full-comparison", DATES)["records"][SYMBOL]
    chronology = load(base / PREVIOUS / "chronology", SERIES)["records"][SYMBOL]
    notice = load(base / PRIOR / "published-balance", NOTICE)["records"]
    same = {n: [[d, i] for (d, i), m in candidates.items() if m == v["markers"]] for n, v in notice.items()}
    held, extra = observations(base)
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    other = held | extra
    rows = []
    for r, old in zip(originals, chronology, strict=True):
        day = r["day"]
        require(old["day"] == day, "Misplaced date")
        if "different" not in r:
            require(old == r, "Missing data changed")
            rows.append(old)
            continue
        require(old["source"] == pin(r) and old["different"] == r["different"], "Original comparison changed")
        first, second, current = inputs(day, read, other, symbol=SYMBOL)
        require(rates(first, second, current) == r["readings"]["current"], "Different current reading")
        values = comparisons(first, second, candidates, code=CODE)
        matched = matches(candidates, values, intervals(current, code=CODE))
        unknown = not old["details"]["second"]["combined"]
        require(unknown == ("20140311" <= day < "20140515"), "Unexpected original disagreement")
        edges = [[d, i, k] for (d, i), g in values.items() for k in RATES if g[k] == "edge"]
        rows.append(dict(day=day, source=pin(old), different=r["different"], unknown=unknown,
                         matches=matched, edges=edges))
        if progress and len(rows) % 200 == 0:
            print("verified", len(rows), flush=True)
    return dict(host="server", inputs=[REGISTER, DATES, SERIES, NOTICE], same=same, records=rows, **SAFETY)


def stats(rows):
    counts = {}
    for field in (*RATES, "float"):
        sets = [{(d, i) for d, data in r["matches"].items() for i in data[field]} for r in rows]
        counts[field] = dict(center=sum(any(i == 0 for d, i in s) for s in sets), any=sum(map(bool, sets)),
                             common=[list(pair) for pair in sorted(set.intersection(*sets))] if sets else [],
                             dates=Counter(d for s in sets for d in {d for d, i in s}))
    return dict(size=len(rows), edge=sum(bool(r["edges"]) for r in rows), **counts)


def counts(data):
    rows = [v for v in data["records"] if "matches" in v]
    return dict(same=data["same"], other=len(data["records"])-len(rows), all=stats(rows),
                unresolved=stats([v for v in rows if v["unknown"]]),
                different=stats([v for v in rows if v["different"]]))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed secondary comparison")
    if save:
        persist(base / ROOT / "comparison", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
