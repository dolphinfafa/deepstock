"""Retain both volume units and all contrary observations in the original C1 checks."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_monthly_source_register import PROOF as REGISTER, ROOT
from scripts.report_cn_turnover_earlier import (
    AREA, DEFAULT, FIVE, FULL, INDICATORS, PAIRED, SAFETY, TARGET, WINDOWS, batches, collect, common, load, measure,
    pair_check, pairing, persist, pin, primary, require, sample, shares, units,
)
from scripts.report_cn_turnover_precision import digits, distance
from scripts.report_cn_turnover_windows import CODE_CHANGES, pinned_sessions


PREVIOUS = "1ee22f10dadef654d9840de3e0644c89ee60b6672cc0ed9076b23b84670add12"
DATES = {"20140529": "600109.SH", "20141027": "600023.SH", "20141225": "002241.SZ", "20190520": "601828.SH"}
PROOF = "f4be747121c63b97380e8fdd40a361bde048f246adbc3c40dc6982d9ba825618"


def sizes(n):
    require(type(n) is int and n > 0, "Invalid printed quantity")
    return dict(original=n, lower=n//100*100, nearest=(n+50)//100*100, upper=(n+99)//100*100)


def cross_section(day, venue, rows):
    require(day in DATES and DATES[day].endswith(venue), "Unexpected venue")
    index = {}
    identical = 0
    for row in rows:
        s = row["ts_code"]
        if not s.endswith(venue):
            continue
        require(row["trade_date"] == day, "Wrong date within archive")
        symbol, threshold = CODE_CHANGES.get(s, (s, None))
        require(not threshold or day < threshold, "Inactive alias")
        if symbol in index:
            old = index[symbol]["ts_code"]
            require(old != s and (s in CODE_CHANGES or old in CODE_CHANGES)
                    and dict(index[symbol], ts_code=s) == row, "Conflicting or repeated symbol")
            identical += 1
        else:
            index[symbol] = row
    return index, identical


def venue_check(day, issuer, bars, basic):
    require(DATES[day] == issuer, "Not a selected date")
    first, n = cross_section(day, issuer[-3:], bars)
    second, m = cross_section(day, issuer[-3:], basic)
    keys = sorted(first.keys() | second.keys())
    totals, others = Counter(), Counter()
    comparisons = {}
    evidence = []
    for symbol in keys:
        bar, attr = first.get(symbol), second.get(symbol)
        evidence.append([bar, attr])
        if bar is None or attr is None:
            totals["no_bar" if bar is None else "no_rate_row"] += 1
            continue
        qty = units(bar["vol"], 100)
        floating, rate = [units(attr[k], 10000) for k in ("float_share", "turnover_rate")]
        if None in (qty, floating, rate) or min(qty, floating) <= 0 or rate < 0:
            totals["unusable"] += 1
            continue
        result = {k: digits(v, floating, rate) for k, v in sizes(qty).items()}
        raw, rounded = result["original"]["inside"], result["nearest"]["inside"]
        flags = dict(checked=True, fractional=qty%100 != 0, half=qty%100 == 50, zero=rate == 0,
                     tie=any(v["tie"] for v in result.values()), original=raw, nearest=rounded,
                     lower=result["lower"]["inside"], upper=result["upper"]["inside"],
                     kept=raw and rounded, lost=raw and not rounded, gained=rounded and not raw,
                     neither=not raw and not rounded)
        comparisons[symbol] = flags
        totals.update(flags)
        if issuer != symbol:
            others.update(flags)
    require(issuer in comparisons and not comparisons[issuer]["original"]
            and sum(totals[k] for k in ("no_bar", "no_rate_row", "unusable", "checked")) == len(keys)
            and sum(totals[k] for k in ("kept", "lost", "gained", "neither")) == totals["checked"]
            and others["checked"]+1 == totals["checked"], "Changed cross-section coverage")
    return dict(day=day, code=issuer, input=pin(evidence), observations=pin(comparisons), keys=len(keys),
                duplicate=[n, m], total=totals, others=others, case=comparisons[issuer])


def variants(qty, floating, rate, free, other, alt):
    allowed = common(shares(rate, floating), shares(other, free))
    tests = {}
    for tag, value in sizes(qty).items():
        a = digits(value, floating, rate)
        b = digits(value, free, other)
        opposite = 2*abs(alt*floating-value*100000000)
        inside = a["inside"] and b["inside"]
        require(inside == bool(allowed and allowed[0] <= value <= allowed[1]), "Different common interval")
        tests[tag] = dict(first=a["inside"], free=b["inside"], both=inside,
                          strict=a["half_up"] and b["half_up"], tie=a["tie"] or b["tie"],
                          wide=opposite <= 100*floating, second=opposite <= floating)
    return dict(distance=distance(qty, allowed) if allowed else "disjoint", tests=tests, half=qty%100 == 50,
                endpoint="up" if qty%100 >= 50 else "down" if qty%100 else "same")


def observation(raw, alternate, basic, pair, old):
    day, label, code, group, _, qty, floating, _, price, rate, *_ = raw
    require((day, label, code, group) == (pair["day"], pair["label"], pair["code"], pair["group"])
            and (basic["ts_code"], basic["trade_date"]) == (code, day), "Different raw date")
    free, other = [units(basic[k], 10000) for k in ("free_share", "turnover_rate_f")]
    quantity, alt = units(alternate[1], 1), units(alternate[2], 1000000)
    require(alt >= 0 and qty > 0 and quantity > 0 and (quantity == qty) == pair["shares"], "Changed daily print")
    params = floating, rate, free, other, alt
    first, second = [variants(v, *params) for v in (qty, quantity)]
    a, b = first["tests"]["original"], second["tests"]["original"]
    require(a["first"] == pair["first_fits4"] and b["wide"] == pair["second_fits4"]
            and b["second"] == pair["second_fits6"], "Changed rate evidence")
    if old:
        require(old["day"] == day and old["symbol"] == code and old["side"] == group
                and old["volume_equal"] and a == b and old["other_fits6"] == b["second"]
                and old["primary"]["primary"] == a["first"] and old["primary"]["free"] == a["free"],
                "Unmatched earlier record")
    return dict(day=day, code=code, group=group, old=bool(old), study=day in DATES and bool(old),
                source=pin([raw, alternate, {k: str(v) for k, v in basic.items()}, pair, old]),
                amount_equal=qty == quantity,
                price_equal=price*100 == units(alternate[0], 10000),
                close_conflict=abs(price*10000-units(basic["close"], 1000000)) > 5000,
                positive=rate > 0, secondary_positive=alt > 0, first=first, second=second)


def inspect(base):
    pairs, sessions = pairing(base)
    old, _ = sample(pairs)
    earlier = load(base / TARGET / "review", PREVIOUS)
    require(len(old) == 5 and {day: case for day, _, case, _ in old if day in DATES} == DATES,
            "Missing original observations")
    former = {(r["day"], r["symbol"]): r for r in earlier["records"]}
    alternate, stamp = batches(base, pairs, sessions)
    primary_rows, days = primary(base, pairs)
    previous = pair_check(primary_rows, alternate, days, stamp)
    require(days == sessions and pin(previous) == PAIRED, "Changed comparison pairs")
    basic, versions = collect(base)
    dated = load(base / AREA / "review", WINDOWS)
    require(versions["proof"] == FULL and pin(measure(primary_rows, basic, days, dated["records"])) == INDICATORS,
            "Changed secondary field archive")
    observations = []
    for raw, control in zip(primary_rows, previous["records"], strict=True):
        key = raw[0], raw[2]
        observations.append(observation(raw, alternate[key], basic[key], control, former.pop(key, None)))
    require(len(observations) == 734 and sum(r["old"] for r in observations) == 10 and not former,
            "Dropped comparison")
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    universe = []
    for day, case in DATES.items():
        cross = venue_check(day, case, read(day, "daily"), read(day, "daily_basic"))
        source, = [r for r in observations if r["study"] and r["group"] == "case" and r["day"] == day]
        require(case == source["code"] and all(row["first"] == cross["case"][k]
                for k, row in source["first"]["tests"].items()), "Different venue check on studied observation")
        universe.append(cross)
    months = Counter()
    for item in load(base / ROOT / "register", REGISTER)["records"]:
        if len(item["days"]) == 1:
            link, = item["days"]
            if DATES.get(link["day"]) == item["issuer"]:
                require(link["original"] == "rate_disagreement", "Different source of dispute")
                months[link["day"]] += 1
    require(sum(r["keys"] for r in universe) == 4652 and sum(months.values()) == 49,
            "Different venue or monthly population")
    return dict(host="server", inputs=[REGISTER, FIVE, PREVIOUS, WINDOWS, PAIRED, FULL, INDICATORS],
                records=observations, venues=universe, months=months, **SAFETY)


def summary(rows, key):
    use = [r[key] for r in rows]
    flags = {}
    for label in ("original", "lower", "nearest", "upper"):
        flags[label] = {k: sum(r["tests"][label][k] for r in use)
                        for k in ("first", "free", "both", "strict", "tie", "wide", "second")}
    return dict(rows=len(use), half=sum(r["half"] for r in use), results=flags,
                lost=sum(r["tests"]["original"]["both"] and not r["tests"]["nearest"]["both"] for r in use),
                gained=sum(not r["tests"]["original"]["both"] and r["tests"]["nearest"]["both"] for r in use))


def counts(data):
    rows = data["records"]
    all_venues = Counter()
    for row in data["venues"]:
        all_venues.update(row["total"])
    selected = {r["day"]: dict(distance=r["first"]["distance"], direction=r["first"]["endpoint"],
                fits={k: v["both"] for k, v in r["first"]["tests"].items()},
                exact_second={k: v["second"] for k, v in r["second"]["tests"].items()})
                for r in rows if r["study"] and r["group"] == "case"}
    return dict(venues=all_venues, dated=selected, months=data["months"],
                groups={side+"_"+f: {key: summary([r for r in rows if r["group"] == side and
                (f == "all" or r["study"])], key) for key in ("first", "second")}
                for side in ("case", "peer") for f in ("all", "study")})


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Original unit checks changed")
    if save:
        persist(base / ROOT / "volume", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
