"""Audit the observed precision of the second rates across the full dated controls."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.report_cn_paired_share_quantities import (
    DEFAULT, PAIRED, ROOT, SAFETY, batches, fit, pair_check, pairing, persist, pin, primary, require, units,
)


RESULT = "18b29720ecabc90d347a398465ac68089f343872d491765529db5aa58f9b81d8"


def printed(value):
    require(type(value) is str and re.fullmatch(r"(?:[1-9]\d*|0)\.[0-9]{6}", value) is not None,
            "Changed second-source precision")
    return 6 - len(value.partition(".")[2].rstrip("0")), units(value, 10**6)


def rounded(q, basis, places):
    require(type(places) is int and places in (4, 6) and type(q) is int and type(basis) is int
            and min(q, basis) > 0, "Invalid quantity or precision")
    a, b = divmod(q * 100 * 10**places, basis)
    return (a + (2*b >= basis)) * 10**(6 - places), 2*b == basis


def rates(q, basis, value):
    wide, tie = rounded(q, basis, 4)
    fine, exact = rounded(q, basis, 6)
    a = fit(q, basis, value, 6, 4)
    b = fit(q, basis, value, 6, 6)
    return dict(half_four=tie, half_six=exact, wide=a != "out", fine=b != "out", four=wide == value,
                six=fine == value, either=value in (wide, fine), both=wide == fine == value)


def compare(row, other, evidence):
    day, label, symbol, side, _, _, floating, issued, _, first, *_ = row
    places, value = printed(other[2])
    q = units(other[1], 1)
    result = rates(q, floating, value)
    require((day, symbol, side, label) == tuple(evidence[k] for k in ("day", "code", "group", "label"))
            and result["wide"] == evidence["second_fits4"] and result["fine"] == evidence["second_fits6"]
            and (value == first * 100) == evidence["same_rate"], "Different daily check")
    return dict(day=day, code=symbol, side=side, label=label, source=evidence["proof"], zeros=places,
                displayed_zero=value == 0, same=evidence["same_rate"], close=evidence["within_rate"],
                same_bases=floating == issued, invalid=floating > issued, floating=result, issued=rates(q, issued, value))


def profile(group):
    def totals(field):
        return dict(Counter(k for r in group for k, v in r[field].items() if v))
    return dict(size=len(group), multiple=sum(r["zeros"] >= 2 for r in group),
                positive=sum(not r["displayed_zero"] for r in group),
                within=sum(r["close"] for r in group), same=sum(r["same"] for r in group),
                invalid=sum(r["invalid"] for r in group), floating=totals("floating"), issued=totals("issued"))


def inspect(base):
    pairs, days = pairing(base)
    others, metadata = batches(base, pairs, days)
    daily, calendar = primary(base, pairs)
    previous = pair_check(daily, others, days, metadata)
    require(calendar == days and pin(previous) == PAIRED, "Different original source")
    result = {}
    for row, before in zip(daily, previous["records"], strict=True):
        key = row[0], row[2]
        require(key not in result, "Duplicate paired record")
        result[key] = compare(row, others[key], before)
    matches = []
    for day, label, code, peer in pairs:
        values = [result.pop((day, name)) for name in (code, peer)]
        require([r["side"] for r in values] == ["case", "peer"] and all(v["label"] == label for v in values),
                "Reversed or inconsistent comparisons")
        matches.append(values)
    require(len(matches) == 367 and not result, "Incomplete pairing")
    return dict(host="server", source=PAIRED, records=matches, **SAFETY)


def stats(data):
    return {name: profile([p[i] for p in data["records"]]) for i, name in enumerate(("case", "peer"))}


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == RESULT, "Different second-source precision")
    if save:
        persist(base / ROOT / "rate-scale", data)
    return dict(proof=RESULT, counts=stats(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
