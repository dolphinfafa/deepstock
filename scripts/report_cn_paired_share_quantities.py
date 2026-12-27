"""Compare printed share bases at the observed full and closing quantities without replacing data."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_paired_fiscal_counts import (
    DEFAULT, REPURCHASE, RESULT as CALENDAR, ROOT, SAFETY, load, persist, pin, require,
)
from scripts.report_cn_turnover_alignment import (
    AREA, FULL, INDICATORS, PAIRED, WINDOWS, batches, collect, measure, pair_check, pairing, primary, units,
)
from scripts.report_cn_turnover_auction import AUCTION, auction, inspect as check_auction


CHECKED = "8a8ef21cbe8d3c069e529bf594e7ec6656b0e7cd184e7d387a8a0d8334a2a238"
PROOF = "8e8811a4c3ec184c48e47b6fe633b68442268fdc431278b345ab15ba18908193"
EARLY = {("20130715", code + ".SZ") for code in ("002357", "002358")}


def fit(quantity, basis, printed, places, tolerance):
    """Three states around a rounded rate, including the exact half-increment."""
    require(all(type(v) is int for v in (quantity, basis, printed, places, tolerance))
            and quantity > 0 and basis > 0 and printed >= 0 and (places, tolerance) in {(4, 4), (6, 4), (6, 6)},
            "Invalid rate, shares or precision")
    deviation = 2 * abs(quantity * 100 * 10**places - printed * basis)
    limit = basis * 10**(places - tolerance)
    return "edge" if deviation == limit else "in" if deviation < limit else "out"


def examine(quantity, first, second, free_rate, floating, total, free):
    require(0 < free <= floating <= total, "Share ranking changed")
    decision = dict(free=fit(quantity, free, free_rate, 4, 4))
    for field, basis in (("floating", floating), ("issued", total)):
        decision[field] = dict(first=fit(quantity, basis, first, 4, 4),
                               second=fit(quantity, basis, second, 6, 4),
                               fine=fit(quantity, basis, second, 6, 6))
    return decision


def check(row, alt, indicator, bar, earlier):
    d, _, symbol, side, _, quantity, floating, total, _, first, *_ = row
    key = d, symbol
    require(key == (indicator["trade_date"], indicator["ts_code"]) and (key in EARLY) == (bar is None)
            and (bar is None) == (earlier is None), "Unknown daily or auction key")
    other = units(alt[1], 1)
    args = (first, units(alt[2], 10**6), units(indicator["turnover_rate_f"], 10000),
            floating, total, units(indicator["free_share"], 10000))
    removed = None
    if bar is not None:
        removed = units(bar["vol"], 1)
        require(key == (bar["trade_date"], bar["ts_code"]) == (earlier["day"], earlier["code"])
                and earlier["side"] == side and 0 < removed < min(quantity, other), "Invalid closing quantity")
    readings = {}
    for name, q in (("primary", quantity), ("secondary", other)):
        tests = dict(total=examine(q, *args))
        if bar is not None:
            tests["remainder"] = examine(q-removed, *args)
            for clock, test in tests.items():
                rates = earlier[name][clock]
                require((test["floating"]["first"] != "out") == rates["primary"]
                        and (test["free"] != "out") == rates["free"], "Changed intraday checks")
        readings[name] = tests
    return dict(day=d, code=symbol, side=side, same=quantity == other, equal=floating == total,
                price_changed=earlier["different"] if earlier else None, observed=pin([row, alt, args, removed]),
                readings=readings)


def published(calendar):
    bases = {}
    for n, expected in (("1207408953", "open"), (REPURCHASE, "issued")):
        row = calendar["records"][n]
        require((row["issuer"], row["target"]) == ("601126", "20201023") and row["complete"],
                "Unverified publication")
        exact = row["checks"]["closing"]["target_checks"]["open"]["equal"]
        require(exact == [expected], "No unique equality with a reported share basis")
        bases[n] = "floating" if expected == "open" else "issued"
    return bases


def inspect(base):
    calendar = load(base / ROOT / "report-dates", CALENDAR)
    closing, source = auction(base)
    previous = check_auction(base)
    require(source["proof"] == AUCTION and not source["stopped"] and pin(previous) == CHECKED,
            "Missing closing inputs")
    paired = {(r["day"], r["code"]): r for r in previous["records"]}
    pairs, days = pairing(base)
    second, metadata = batches(base, pairs, days)
    daily, sessions = primary(base, pairs)
    info, stamp = collect(base)
    original = load(base / AREA / "review", WINDOWS)
    require(closing.keys() == paired.keys() and not EARLY.intersection(closing) and len(closing) == 46
            and stamp["proof"] == FULL and days == sessions and pin(pair_check(daily, second, days, metadata)) == PAIRED
            and pin(measure(daily, info, days, original["records"])) == INDICATORS, "Changed turnover group")
    selected = set(closing) | EARLY
    records = []
    for row in daily:
        k = row[0], row[2]
        if k in selected:
            records.append(check(row, second[k], info[k], closing.get(k), paired.get(k)))
    require(len(records) == len(selected) and {(r["day"], r["code"]) for r in records} == selected,
            "Repeated or missing observation")
    return dict(host="server", inputs=[CALENDAR, CHECKED, AUCTION, FULL, WINDOWS, PAIRED, INDICATORS],
                mapping=published(calendar), records=records, **SAFETY)


def tally(records, source, clock):
    counts = Counter()
    for r in records:
        trial = r["readings"][source].get(clock)
        if trial is None:
            counts["absent"] += 1
            continue
        counts["observed"] += 1
        free = trial["free"] != "out"
        counts["free"] += free
        counts["edges"] += trial["free"] == "edge"
        for field in ("floating", "issued"):
            rates = trial[field]
            for k, v in rates.items():
                counts[field+"_"+k] += v != "out"
                counts["edges"] += v == "edge"
            counts[field+"_both"] += free and rates["first"] != "out"
            counts[field+"_three"] += free and rates["first"] != "out" and rates["fine"] != "out"
    return dict(counts)


def stats(packet):
    return {side: {name+"_"+t: tally([r for r in packet["records"] if r["side"] == side], name, t)
                   for name in ("primary", "secondary") for t in ("total", "remainder")}
            for side in ("case", "peer")}


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different quantity test")
    if save:
        persist(base / ROOT / "quantity-cross", data)
    return dict(proof=PROOF, counts=stats(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
