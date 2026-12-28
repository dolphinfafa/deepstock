"""Verify signed daily residual bounds on the 61 incomplete Shanghai grids and 55 controls."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_monthly_gap_reference import (
    BASE, KEYS, PERCENT, PROOF as PUBLIC, REQUESTS, RESOLUTION, ROOT, SAFETY, VOLUME, load,
    persist, pin, require,
)
from scripts.report_cn_monthly_quantity_precision import (
    BOOK, HALTS, PROOF as NATIVE, display, read_quantities,
)
from scripts.report_cn_monthly_source_intersections import PROOF as MONTHS


PROOF = "1b3befdd0ac4fc5a8f8d7a5af75e4d9cad57dfd8c9694feae13041ac18a9dd39"


def compare_public(s, d, row, a, b):
    refs = [display(s, d, v) for v in (a, b)]
    given = row["printed"]
    require((given is None and not row["ranges"]) or (given and len(row["ranges"]) == 2),
            "Different public reading")
    matches = [bool(given) and v["nearest"] == given for v in refs]
    ties = [v["tie"] for v in refs]
    label = ("missing" if not given else "daily_dispute" if a != b else "different" if not all(matches)
             else "tie" if any(ties) else "confirmed")
    active = label in ("tie", "confirmed")
    test = row["ranges"][int(any(ties))] if active else None
    if test:
        require(test["direction"] in ("below", "above", "overlap"), "Wrong residual direction")
        if test["direction"] == "below":
            require(set(test["certain"]) <= set(test["possible"]) <= set(PERCENT)
                    and test["largest"] in ("above", "within", "straddles"), "Inconsistent residual bounds")
    return dict(label=label, nearest=matches, floor=[v["floor"] == given for v in refs], tied=ties, test=test)


def inspect(base):
    register = load(base / BOOK / "dates", HALTS)["records"]
    episodes = load(base / BOOK / "months", MONTHS)["episodes"]
    normal = {(r["issuer"], r["cutoff"]) for r in episodes if r["group"] == "normal_quoted"}
    gaps = [r for r in register if r["grid"] == "partial"]
    require(pin([[r["symbol"], r["day"], r["prior"]["day"] if r["prior"] else None] for r in gaps]) == KEYS,
            "Different Shanghai observations")
    selected = {(v["symbol"], v["day"]): (r, v) for r in gaps for v in (r["prior"], r) if v}
    earlier = load(base / VOLUME.name / "verified", NATIVE)
    previous = {(v["symbol"], v["day"]): v for v in earlier["records"]}
    grids = load(base / VOLUME.name / "checks", RESOLUTION)
    profiles = {(item["symbol"], r["day"]): r for item in grids["records"] for r in item["dates"]}
    packet = load(base / ROOT.name / "checks", PUBLIC)
    require(packet["host"] == "quantitative" and packet["stages"] == 3 and
            packet["inputs"] == [KEYS, REQUESTS, RESOLUTION] and len(packet["records"]) == len(selected) == 116,
            "Unexpected Windows evidence")
    amounts = read_quantities(base)
    results = []
    for item in packet["records"]:
        s, d = k = item["symbol"], item["day"]
        question, original = selected.pop(k)
        prior = previous[k]
        require(prior["source"] == pin(original) and prior["evidence"] == pin(profiles[k])
                and pin(profiles[k]["primary"]) == item["source"] and original["missing"] == item["missing"]
                and original["main"] == item["main"] == bool(item["missing"]) and item["question"] == question["day"]
                and original["daily_equal"] == prior["daily_same"] == (amounts[k][0] == amounts[k][1]),
                "Different file, amount, label or pairing")
        checked = compare_public(s, d, item, *amounts[k])
        if original["grid"] == "exact" and checked["test"]:
            require(checked["test"]["direction"] == "overlap", "Native total missing from display interval")
        results.append(dict(symbol=s, day=d, input=pin(item), original=pin(original), main=item["main"],
                            grid=original["grid"], question=question["day"], first=question["first"],
                            slot=question["offset"], hour=question["known"] == "0930_to_1030",
                            normal=(question["issuer"], question["cutoff"]) in normal,
                            crossed=not prior["primary"]["first"]["bucket"], **checked))
    require(not selected and sum(r["main"] for r in results) == 61 and
            sum(r["main"] and r["normal"] for r in results) == 9, "Unverified missing or normal days")
    return dict(host="server", inputs=[HALTS, MONTHS, NATIVE, RESOLUTION, PUBLIC], records=results, **SAFETY)


def profile(rows):
    valid = [r["test"] for r in rows if r["test"]]
    positive = [v for v in valid if v["direction"] == "below"]
    return dict(days=len(rows), checked=len(valid), status=Counter(r["label"] for r in rows),
                direction=Counter(v["direction"] for v in valid), largest=Counter(v["largest"] for v in positive),
                thresholds={str(p): [sum(p in v[k] for v in positive) for k in ("certain", "possible")] for p in PERCENT},
                crossed=sum(r["crossed"] for r in rows))


def counts(rows):
    gaps = [v for v in rows if v["main"]]
    groups = dict(gaps=gaps, controls=[v for v in rows if not v["main"]],
                  first=[v for v in gaps if v["slot"] == 1], normal=[v for v in gaps if v["normal"]],
                  timed=[v for v in gaps if v["hour"]], late=[v for v in gaps if v["first"] == 633],
                  march=[v for v in gaps if v["day"].startswith("201203")],
                  august=[v for v in gaps if v["day"].startswith("201208")])
    for d in sorted({v["day"] for v in gaps}):
        groups[d] = [v for v in gaps if v["day"] == d]
    return {k: profile(v) for k, v in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "New daily residual evidence")
    if save:
        persist(base / ROOT.name / "bounded", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
