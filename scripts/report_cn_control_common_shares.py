"""Check exact-integer consistency of fixed turnover periods without reconstructing a strategy field."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_control_change_register import BITS, DAYS, PROOF as LEAD, ROOT, intervals, range_labels
from scripts.report_cn_control_secondary_classes import (
    CODE, DATES, DEFAULT, PRIOR, PROOF as CLASS, ROOT as REGISTER, SAFETY, SYMBOL, inputs, load, observations, persist,
    pin, pinned_sessions, rates, require,
)


PROOF = "6bf2b5af61d260b9ec8cee83d4e0a91b1566a0b46f00b8ce2562f44f54457d86"
STAGES = ("20140101", "20140307", "20140311", "20140515", "20140523", "20140912", "20141231", "20150423", "20151231")
PERIOD = "20140311"


def joint(values, precision, *, strict):
    require(precision in (4, 6) and type(strict) is bool and values, "No admissible observations")
    left, right = 1, (1 << BITS)-1
    for amount, rounded in values:
        require(type(amount) is int and type(rounded) is int and amount > 0 and rounded >= 0,
                "Not a positive share date")
        level = 2*amount*100*10**precision
        upper, lower = 2*rounded+1, 2*rounded-1
        left = max(left, (level+upper-1+int(strict))//upper)
        if lower > 0:
            right = min(right, (level-int(strict))//lower)
    return (left, right) if left <= right else None


def overlap(span, lead):
    if span is None:
        return False
    low, high = span
    endpoints = set(intervals(low, code=CODE)) | set(intervals(high, code=CODE))
    if endpoints.intersection(lead["blocks"]):
        return True
    return bool(set(range_labels(low, high)).intersection(lead["low"]+lead["high"]))


def describe(values, precision, leads):
    result = {}
    for policy, strict in (("strict", True), ("inclusive", False)):
        span = joint(values, precision, strict=strict)
        result[policy] = dict(consistent=span is not None, unique=span is not None and span[0] == span[1],
                              compatible=sorted(k for k, v in leads.items() if overlap(span, v)))
    return result


def summarize(block, leads):
    positive = [v for v in block if v[1] is not None]
    require(positive, "Empty frozen interval")
    result = dict(first_day=positive[0][0], last_day=positive[-1][0], days=len(positive), missing=len(block)-len(positive))
    for field, precision, i in (("first", 4, 0), ("second", 6, 1)):
        values = [row[1][i] for row in positive]
        result[field] = describe(values, precision, leads)
    return result


def inspect(base):
    leads = load(base / ROOT / "ranges", LEAD)
    require(leads["receipt"]["status"] == 403 and leads["reference_only"] and set(leads["ranges"]) == set(DAYS),
            "Changed source status")
    dates = load(base / PRIOR / "full-comparison", DATES)["records"][SYMBOL]
    earlier = load(base / REGISTER / "joint", CLASS)["records"]
    a, b = observations(base)
    series = a | b
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    tests = {k: [] for k in STAGES}
    for row, prior in zip(dates, earlier, strict=True):
        day = row["day"]
        require(day == prior["day"] and STAGES[0] <= day <= STAGES[-1], "Different historical period")
        start = max(k for k in STAGES if day >= k)
        observation = None
        if "different" in row:
            observation = inputs(day, read, series, symbol=SYMBOL)
            require(row["readings"]["current"] == rates(*observation) and prior["unknown"] == (start == PERIOD),
                    "Changed turnover or release dates")
        else:
            require(prior == row, "Missing date changed")
        tests[start].append((day, observation))
    out = {k: summarize(block, leads["ranges"]) for k, block in tests.items()}
    require(sum(g["days"] for g in out.values()) == 402 and sum(g["missing"] for g in out.values()) == 87
            and out[PERIOD]["days"] == 44, "Changed observed blocks")
    return dict(host="server", inputs=[LEAD, DATES, CLASS], segments=out, reference_only=True, **SAFETY)


def counts(data):
    return {k: dict(days=r["days"], other=r["missing"],
                first=r["first"]["strict"]["consistent"], second=r["second"]["strict"]["consistent"],
                unique=r["second"]["strict"]["unique"], wider=any(r[f]["strict"] != r[f]["inclusive"] for f in ("first", "second")),
                matches=r["second"]["strict"]["compatible"]) for k, r in data["segments"].items()}


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed period or feasibility")
    if save:
        persist(base / ROOT / "feasibility", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
