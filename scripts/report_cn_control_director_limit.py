"""Recheck the 18 director and release alternatives against all original positive control dates."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_director_limit import (
    DEFAULT, LISTED, METHODS, NOTICE, PROOF as TERMS, RELEASE, ROOT, SAFETY, TABLES, load, persist, pin, require,
)
from scripts.report_cn_control_common_shares import (
    CODE, DATES, PERIOD, PRIOR, PROOF as SHARED, ROOT as RANGES, STAGES, SYMBOL, inputs, intervals, observations,
    pinned_sessions, rates,
)
from scripts.report_cn_control_release_bases import RATES, comparisons, relative


PROOF = "db078511d46f18384724ed2c6684863563837e533e9fa9265d861c0cc432b581"


def fixed(base):
    packet = load(base / ROOT / "terms", TERMS)
    release = load(base / PRIOR / "listing-amounts", RELEASE)["events"]["march"]
    notice = load(base / PRIOR / "published-balance", NOTICE)
    targets = packet["methods"]
    require(packet["host"] == "quantitative" and packet["inputs"] == [TABLES, NOTICE, RELEASE]
            and len(targets) == 18 and len({pin(t["markers"]) for t in targets.values()}) == 18
            and release["effective"] == notice["trading"] == LISTED == PERIOD, "Changed March evidence")
    for key, date in (("june", "62972804"), ("december", "63868852"), ("march", None)):
        for method in METHODS:
            target = targets[key+"/"+method]
            if method in ("nominal", "actual"):
                earlier = (release["bases"][date+"/"+method]["intervals"] if date
                           else notice["records"][method]["markers"])
                require(target["markers"] == earlier, "Changed prior release test")
            later = key == "december" or method.startswith("annual")
            require(target["day"] == ("20140419" if later else "20140307"), "Shifted availability")
    return targets


def compare(day, tests, checked, live):
    results = {}
    require(tests.keys() == checked.keys(), "Missing control test")
    for key, source in sorted(tests.items()):
        statuses = checked[key]
        matches = [field for field in RATES if statuses[field] != "out"]
        if matches or source["markers"] == live:
            results[key] = dict(timing=relative(day, source["day"]), matches=matches,
                                edges=[f for f in matches if statuses[f] == "edge"], exact=live == source["markers"])
    return results


def inspect(base):
    cases = fixed(base)
    targets = {k: v["markers"] for k, v in cases.items()}
    dates = load(base / PRIOR / "full-comparison", DATES)["records"][SYMBOL]
    groups = load(base / RANGES / "feasibility", SHARED)["segments"]
    a, b = observations(base)
    other = a | b
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    rows = []
    sizes = Counter()
    for row in dates:
        day = row["day"]
        if "different" not in row:
            rows.append(row)
            continue
        stage = max(v for v in STAGES if v <= day)
        sizes[stage] += 1
        first, second, current = inputs(day, read, other, symbol=SYMBOL)
        require(rates(first, second, current) == row["readings"]["current"], "Changed daily control inputs")
        readouts = comparisons(first, second, targets, code=CODE)
        result = compare(day, cases, readouts, intervals(current, code=CODE))
        rows.append(dict(day=day, stage=stage, source=pin(row), different=row["different"], tests=result))
    require(sizes == {k: v["days"] for k, v in groups.items()} and sizes[PERIOD] == 44
            and len(rows) == 489, "Changed control periods")
    return dict(host="server", inputs=[TERMS, DATES, SHARED], records=rows, **SAFETY)


def stats(rows):
    output = {}
    for family in (*RATES, "exact"):
        pairs = [{k: v["timing"] for k, v in r["tests"].items()
                  if (v["exact"] if family == "exact" else family in v["matches"])} for r in rows]
        totals = Counter(k for hits in pairs for k in hits)
        output[family] = dict(days=sum(bool(a) for a in pairs), counts=totals,
                common=sorted(k for k, n in totals.items() if n == len(rows)),
                timings=Counter(t for hits in pairs for t in hits.values()))
    return dict(size=len(rows), edge=sum(any(r["edges"] for r in row["tests"].values()) for row in rows), **output)


def counts(data):
    rows = [r for r in data["records"] if "tests" in r]
    return dict(release=stats([r for r in rows if r["stage"] == PERIOD]),
                controls=stats([r for r in rows if r["stage"] != PERIOD]), other=len(data["records"])-len(rows))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed March or historical comparisons")
    if save:
        persist(base / ROOT / "comparison", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
