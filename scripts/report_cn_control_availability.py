"""Measure release scenarios against positive trading days, preserving all announcement boundaries."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_availability import EVENTS, PROOF as RELEASE
from scripts.report_cn_control_fixed_balances import (
    DATES, DEFAULT, FIXED, INDEX, PROOF as ENDPOINTS, ROOT, SAFETY, SYMBOL, TABLES, comparisons, inputs, intervals,
    load, observations, persist, pin, pinned_sessions, rates, require,
)


PROOF = "195a7f62df2190aabff7ebc82ee78b754a9c6875560203a391621ff3ef589521"


def timing(day, publication, effective, basis, stop):
    require(publication < effective < stop, "Impossible release schedule")
    if day < publication:
        return "earlier"
    if day == publication:
        return "publication"
    if day < effective:
        return "pending"
    if day == effective:
        return "listing"
    if day >= stop:
        return "subsequent"
    if basis >= day:
        return "basis_later_or_same"
    return "window"


def labels(source, fixed):
    markers, limits = {}, {}
    for event, info in source["events"].items():
        public, listing = info["published"], info["effective"]
        require([public, listing] == EVENTS[event][:2], "Changed announcement dates")
        stop = "20140515" if event == "march" else "20141231"
        for name, basis in sorted(info["bases"].items()):
            key = event+"/"+name
            markers[key] = basis["intervals"]
            require((name.split("/")[0]+"/closing") in fixed, "No original basis")
            limits[key] = [public, listing, basis["date"], stop]
    require(len(limits) == 8 and len(set(tuple(v) for v in markers.values())) <= 5, "Missing or extra tests")
    return markers, limits


def inspect(base):
    issue = load(base / ROOT / "listing-amounts", RELEASE)
    fixed = load(base / ROOT / "fixed-amounts", FIXED)
    full = load(base / ROOT / "full-comparison", DATES)["records"][SYMBOL]
    old = load(base / ROOT / "fixed-checks", ENDPOINTS)["records"]
    require(issue["host"] == "quantitative" and issue["inputs"] == [FIXED, TABLES, INDEX["complete"]],
            "Changed public release")
    baseline = fixed["intervals"]
    targets, limits = labels(issue, baseline)
    held, extra = observations(base)
    secondary = held | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    output = []
    for date, original in zip(full, old, strict=True):
        day = date["day"]
        require(original["day"] == day, "Changed exchange day")
        if "different" not in date:
            require(original == dict(day=day, status=date["status"]), "Changed gap day")
            output.append(original)
            continue
        a, b, current = inputs(day, read, secondary)
        choices = comparisons(a, b, baseline | targets)
        require(a[0] == b[0] and date["different"] == original["different"] and date["quantity"]
                and rates(a, b, current) == date["readings"]["current"]
                and all(choices[k] == original["observations"][k]["rates"] for k in baseline),
                "Changed price basis or baseline observation")
        markers = intervals(current)
        checks = {k: dict(rates=choices[k], exact=markers == targets[k],
                          stage=timing(day, *limits[k]), known=day > limits[k][2])
                  for k in targets}
        output.append(dict(day=day, different=date["different"], checks=checks))
    require(len(output) == 489 and sum("different" in v for v in output) == 402, "Missing trading session")
    return dict(host="server", inputs=[RELEASE, ENDPOINTS, DATES], limits=limits, observations=output, **SAFETY)


def counts(data):
    rows = [row for row in data["observations"] if "checks" in row]
    details = {}
    for key in sorted(data["limits"]):
        states = {}
        for row in rows:
            r = row["checks"][key]
            totals = states.setdefault(r["stage"], Counter())
            totals["dates"] += 1
            totals["different"] += row["different"]
            totals["basis_before"] += r["known"]
            totals["exact"] += r["exact"]
            for k, test in r["rates"].items():
                totals[k] += test != "out"
                totals[k+"_different"] += test != "out" and row["different"]
                totals["edges"] += test == "edge"
        details[key] = states
    return details


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different release fit")
    if save:
        persist(base / ROOT / "listing-checks", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
