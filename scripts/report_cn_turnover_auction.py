"""Separate a reported closing transaction volume from the final bar. No replacement data."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_turnover_auction import STORE, collect as auction
from scripts.report_cn_turnover_intraday import (
    AREA, DEFAULT, DEST, OBSERVATIONS, SAFETY, batches, collect, common, complete, inspect as previous, pairing,
    pin, primary, read_batch, require, selected, shares, units,
)

BASELINE = "25019f00e2ed6c845100e75b49c243b57843fb89ea5d8e5234f08b0119e7b15f"
AUCTION = "c3d35bb2dd6c97cf748094b4349449dce1f3e4e2d90c45247105cae68d8346ef"


def position(volume, bounds):
    if bounds is None:
        return "no_common"
    if volume < bounds[0]:
        return "below"
    return "above" if volume > bounds[1] else "inside"


def volume_test(volume, removed, one, two):
    joint = common(one, two)
    def check(value):
        status = position(value, joint)
        return dict(primary=one[0] <= value <= one[1], free=two[0] <= value <= two[1],
                    both=status == "inside", position=status)
    return dict(total=check(volume), remainder=check(volume - removed) if volume >= removed else None)


def separate(row, other, info, series, closing):
    d, _, c, side, _, qty, floating, _, price, rate, *_ = row
    require(d == info["trade_date"] and c == info["ts_code"] and price == units(other[0], 100),
            "Changed original quote")
    compared = units(info["close"], 1000000)
    evidence = dict(day=d, code=c, side=side, different=abs(price * 10000 - compared) > 5000,
                    grid=complete(series), absent=closing is None)
    if closing is None:
        return evidence
    require(closing["ts_code"] == c and closing["trade_date"] == d, "Wrong auction key")
    p, quantity, amount = [units(closing[k], s) for k, s in (("close", 100), ("vol", 1), ("amount", 100))]
    evidence["partial"] = None in (p, quantity, amount)
    if evidence["partial"] or not evidence["grid"]:
        return evidence
    require(min(p, quantity, amount) >= 0, "Negative closing field")
    peer = units(other[1], 1)
    total = sum(q for _, q in series.values())
    last, final_bar = series["1500"]
    one = shares(rate, floating)
    two = shares(units(info["turnover_rate_f"], 10000), units(info["free_share"], 10000))
    primary_fit = volume_test(qty, quantity, one, two)
    secondary_fit = volume_test(peer, quantity, one, two)
    agreement = qty == peer == total and price == p == last
    balanced = p * quantity == amount
    return dict(evidence, primary=primary_fit, secondary=secondary_fit, same_price=p == price,
                indicator_price=abs(p * 10000 - compared) <= 5000, amounts_agree=balanced,
                amount_direction="exact" if balanced else "lower" if amount < p * quantity else "higher",
                zero=quantity == 0, exceeds_last=quantity > final_bar, exceeds_daily=quantity > min(qty, peer),
                same_last=quantity == final_bar, daily_match=agreement,
                clean=agreement and balanced and 0 < quantity <= final_bar and p > 0,
                primary_same=qty == total, secondary_same=peer == total)


def profile(group):
    rows = [row for row in group if "primary" in row]
    summary = {k: sum(r[k] for r in rows) for k in ("same_price", "indicator_price", "amounts_agree", "zero",
               "exceeds_last", "exceeds_daily", "same_last", "daily_match", "clean", "primary_same", "secondary_same")}
    counts = {}
    for source in ("primary", "secondary"):
        for label in ("total", "remainder"):
            observed = [r[source][label] for r in rows if r[source][label] is not None]
            counts[source + "_" + label] = dict(tested=len(observed), both=sum(r["both"] for r in observed),
                primary=sum(r["primary"] for r in observed), free=sum(r["free"] for r in observed),
                position=dict(Counter(r["position"] for r in observed)))
    return dict(records=len(group), tested=len(rows), absent=sum(r["absent"] for r in group),
                partial=sum(bool(r.get("partial")) for r in group), **summary, **counts)


def summarize(records):
    groups = defaultdict(list)
    for r in records:
        side = r["side"]
        groups[side].append(r)
        groups[r["day"] + "_" + side].append(r)
        if r["day"] == "20201023" and side == "case":
            groups["october_" + ("changed" if r["different"] else "same")].append(r)
        if r.get("daily_match"):
            groups["matched_" + side].append(r)
        if r.get("clean"):
            groups["clean_" + side].append(r)
    return {k: profile(rows) for k, rows in groups.items()}


def inspect(base):
    original = previous(base)
    require(pin(original) == BASELINE, "Full intraday check changed")
    closing, stamp = auction(base)
    require(not stamp["stopped"] and stamp["proof"] == AUCTION, "Closing version changed")
    pairs, days = pairing(base)
    bars, packet = read_batch(base / AREA / DEST, selected(pairs))
    require(pin(packet) == OBSERVATIONS and closing.keys() == bars.keys(), "Unmatched auction records")
    rows, _ = primary(base, pairs)
    info, _ = collect(base)
    secondary, _ = batches(base, pairs, days)
    items = []
    for row in rows:
        key = row[0], row[2]
        if key in closing:
            items.append(separate(row, secondary[key], info[key], bars[key], closing[key]))
    for before, after in zip(original["records"], items, strict=True):
        require((before["day"], before["code"], before["side"], before["close_difference"]) ==
                (after["day"], after["code"], after["side"], after["different"]), "Changed original key")
        if "primary" in after:
            require(before["fit_primary"] == after["primary"]["total"]["both"] and
                    before["fit_second"] == after["secondary"]["total"]["both"], "Changed full-day fit")
    return dict(baseline=BASELINE, auction=AUCTION, records=items, groups=summarize(items), **SAFETY)


def report(base, save=False):
    packet = inspect(base)
    if save:
        require(persist(base / STORE / "review", packet) == pin(packet), "Changed auction record")
    return dict(proof=pin(packet), groups=packet["groups"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
