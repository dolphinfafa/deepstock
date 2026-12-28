"""Compare the March notice balances on the original dates without replacing a source."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_publication_balance import PROOF as NOTICE, RELEASE, TABLES
from scripts.report_cn_control_availability import (
    DATES, DEFAULT, ENDPOINTS, PROOF as DATED, ROOT, SAFETY, SYMBOL, comparisons, inputs, intervals, load,
    observations, persist, pin, pinned_sessions, rates, require,
)


PROOF = "80e168a40a7cb0ac4e9bbd199c1ce4ee029e6b1f001912155105db128e40e9b9"


def dated(day):
    if day < "20140307":
        return "before"
    if day <= "20140311":
        return {"20140307": "published", "20140310": "between", "20140311": "listing"}[day]
    if day < "20140515":
        return "before_distribution"
    if day < "20140523":
        return "distribution_day" if day == "20140515" else "distribution_pending"
    return "new_basis"


def checks(day, live, hypotheses, prior, release, matches):
    flags = {}
    for field in ("first", "wide", "second"):
        fits = {k for k, values in matches.items() if values[field] != "out"}
        flags[field] = dict(notice=sorted(fits),
            original=any(v["rates"][field] != "out" for v in prior["observations"].values()),
            release=any(v["rates"][field] != "out" for v in release["checks"].values()))
    return dict(day=day, stage=dated(day), different=prior["different"], flags=flags,
                exact=sorted(k for k, markers in hypotheses.items() if markers == live),
                edges=sum(status == "edge" for r in matches.values() for status in r.values()))


def inspect(base):
    posted = load(base / ROOT / "published-balance", NOTICE)
    require(posted["inputs"] == [RELEASE, TABLES] and posted["host"] == "quantitative"
            and [posted[k] for k in ("announced", "trading", "comparison")] == ["20140307", "20140311", "20140515"],
            "Different March reference")
    targets = {key: row["markers"] for key, row in posted["records"].items()}
    require(targets.keys() == {"prior", "nominal", "actual"}, "Changed announcement hypotheses")
    original = load(base / ROOT / "full-comparison", DATES)["records"][SYMBOL]
    balances = load(base / ROOT / "fixed-checks", ENDPOINTS)["records"]
    earlier = load(base / ROOT / "listing-checks", DATED)["observations"]
    held, extra = observations(base)
    secondary = held | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    output = []
    for row, fiscal, listed in zip(original, balances, earlier, strict=True):
        day = row["day"]
        require(day == listed["day"] == fiscal["day"], "Changed source date")
        if "different" not in row:
            require(listed == fiscal == row, "Changed gap")
            output.append(row)
            continue
        first, second, current = inputs(day, read, secondary)
        matches = comparisons(first, second, targets)
        require(rates(first, second, current) == row["readings"]["current"] and
                row["different"] == fiscal["different"] == listed["different"], "Previously verified rates changed")
        output.append(checks(day, intervals(current), targets, fiscal, listed, matches))
    require(len(output) == 489 and sum("flags" in r for r in output) == 402, "Incomplete original record")
    return dict(host="server", inputs=[NOTICE, ENDPOINTS, DATED, DATES], records=output, **SAFETY)


def counts(packet):
    totals = {}
    for row in packet["records"]:
        if "flags" not in row:
            continue
        for name in [row["stage"], "all"] + (["different"] if row["different"] else []):
            v = totals.setdefault(name, Counter())
            v["days"] += 1
            v["edges"] += row["edges"]
            v.update("exact_"+k for k in row["exact"])
            for field, flags in row["flags"].items():
                v.update(field+"_"+k for k in flags["notice"])
                v[field+"_union"] += any(flags.values())
                v[field+"_additional"] += bool(flags["notice"]) and not flags["original"] and not flags["release"]
    return totals


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different publication balance comparison")
    if save:
        persist(base / ROOT / "publication-checks", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
