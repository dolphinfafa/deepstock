"""Test the original turnover, price and market fields at fixed five-minute endpoints. No estimates."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_turnover_intraday import (
    AREA, DEFAULT, DEST, SAFETY, SELECTION, STAMPS, batches, complete, pairing, pin, read_batch, require, selected,
)
from scripts.report_cn_indicator_controls import market_match
from scripts.report_cn_turnover_alignment import (
    FULL, INDICATORS, PAIRED, WINDOWS, collect, load, matches, measure, pair_check, primary, units,
)

PROBE = "0eca4fa8f43fec753b31f97e04dfc936d8b508ece605530edbd2a98e9c13173b"
OBSERVATIONS = "8212b94c9f52f47539c93d4a0a7a2e5bdc0857d59bb7104f3aa0a663f1c6554b"
TESTS = ("close", "basic", "free", "both", "capital", "complete")


def shares(rate, denominator):
    """Inclusive half of 0.0001 percentage point on an integer number of shares."""
    require(type(rate) is int and type(denominator) is int and rate >= 0 and denominator > 0, "Invalid printed basis")
    low = (denominator * (2 * rate - 1) + 1999999) // 2000000
    high = denominator * (2 * rate + 1) // 2000000
    return max(0, low), high


def common(a, b):
    left, right = max(a[0], b[0]), min(a[1], b[1])
    return (left, right) if left <= right else None


def locate(interval, subtotal, final):
    """Keep both endpoints distinct, including a flat last bar or a wide rounding interval."""
    require(0 <= subtotal <= final, "Negative last activity")
    if interval is None:
        return "no_common_quantity"
    low, high = interval
    if high < subtotal:
        return "below_1455"
    if low > final:
        return "above_1500"
    if low <= subtotal and high >= final:
        return "both_endpoints"
    if low <= subtotal:
        return "at_1455"
    if high >= final:
        return "at_1500"
    return "inside_last_bar"


def endpoint(price, volume, args):
    """Handle a genuine zero-volume prefix without assuming any missing observations."""
    if volume:
        return matches([price, volume], *args)
    fine, qty, floating, total, rate, cap, whole, free, other = args
    basic, free_rate = rate == 0, other == 0
    close = abs(price * 10000 - fine) <= 5000
    capital = market_match(price * 10000, floating, cap) and market_match(price * 10000, total, whole)
    return dict(close=close, exact_price=price * 10000 == fine, volume=qty == 0, basic=basic,
                free=free_rate, both=basic and free_rate, capital=capital,
                complete=close and capital and basic and free_rate)


def compare(row, other_day, info, series):
    day, label, code, side, _, qty, floating, total, price, rate, cap, whole = row
    fine = units(info["close"], 1000000)
    free, second = (units(info[k], 10000) for k in ("free_share", "turnover_rate_f"))
    daily_price, daily_qty = units(other_day[0], 100), units(other_day[1], 1)
    require(daily_price == price and (day, code) == (info["trade_date"], info["ts_code"]),
            "Changed bar or historical code")
    args = (fine, qty, floating, total, rate, cap, whole, free, second)
    lo = shares(rate, floating)
    hi = shares(second, free)
    interval = common(lo, hi)
    key = dict(day=day, code=code, side=side, label=label, close_difference=abs(fine - price * 10000) > 5000,
               inputs=pin([row, other_day, args]), bars=pin(series), grid=complete(series),
               interval_exists=interval is not None, endpoints=len(series))
    if not key["grid"]:
        return key
    volume, matched, flags = 0, {k: [] for k in TESTS}, {}
    for stamp in STAMPS:
        close, q = series[stamp]
        volume += q
        at = endpoint(close, volume, args)
        require(at["basic"] == (lo[0] <= volume <= lo[1]) and at["free"] == (hi[0] <= volume <= hi[1]) and
                at["both"] == (interval is not None and interval[0] <= volume <= interval[1]),
                "Different turnover interval convention")
        for k in TESTS:
            if at[k]:
                matched[k].append(stamp)
        if stamp in ("1455", "1500"):
            flags[stamp] = at
    last_price, last_qty = series["1500"]
    pct_class = locate(interval, volume - last_qty, volume)
    return dict(key, hits=matched, final=flags, bound=pct_class, flat_last=last_qty == 0,
                daily_price=last_price == price, primary_volume=volume == qty, second_volume=volume == daily_qty,
                sources_agree=qty == daily_qty, fit_primary=interval is not None and interval[0] <= qty <= interval[1],
                fit_second=interval is not None and interval[0] <= daily_qty <= interval[1],
                both_daily=qty == volume == daily_qty and last_price == price)


def profile(group):
    rows = [r for r in group if r["grid"]]
    counts = {k: sum(r[k] for r in rows) for k in ("interval_exists", "daily_price", "primary_volume",
                                                   "second_volume", "sources_agree", "both_daily", "flat_last",
                                                   "fit_primary", "fit_second")}
    counts["bound"] = dict(Counter(r["bound"] for r in rows))
    for name in TESTS:
        series = [r["hits"][name] for r in rows]
        hits = [sum(t < "1500" for t in matches) for matches in series]
        counts[name] = dict(before=sum(n > 0 for n in hits), once=hits.count(1),
                            at1455=sum("1455" in m for m in series), at1500=sum("1500" in m for m in series),
                            at_either=sum("1455" in m or "1500" in m for m in series))
    return dict(records=len(group), complete_grids=len(rows), **counts)


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["side"]].append(r)
        groups[r["day"] + "_" + r["side"]].append(r)
        if r["day"] == "20201023" and r["side"] == "case":
            groups["october_price_" + ("different" if r["close_difference"] else "same")].append(r)
        if r.get("both_daily"):
            groups["matched_sources_" + r["side"]].append(r)
    return {label: profile(v) for label, v in groups.items()}


def inspect(base):
    pairs, days = pairing(base)
    secondary, stamp = batches(base, pairs, days)
    daily, calendar = primary(base, pairs)
    require(pin(pair_check(daily, secondary, days, stamp)) == PAIRED and days == calendar, "Changed daily observations")
    inputs, meta = collect(base)
    source = load(base / AREA / "review", WINDOWS)
    check = measure(daily, inputs, days, source["records"])
    require(meta["proof"] == FULL and pin(check) == INDICATORS, "Changed indicator history")
    chosen = selected(pairs)
    root = base / AREA / DEST
    _, first = read_batch(root, chosen, probe=True)
    bars, packet = read_batch(root, chosen)
    require(pin(first) == PROBE and pin(packet) == OBSERVATIONS, "Different intraday version")
    keys = {(d, c): (k, side) for d, k, issuer, peer in chosen for c, side in ((issuer, "case"), (peer, "peer"))}
    records = []
    for row in daily:
        key = row[0], row[2]
        if key in keys:
            require(keys[key] == (row[1], row[3]), "Mismatched daily control")
            records.append(compare(row, secondary[key], inputs[key], bars[key]))
    require(len(records) == len(bars) == len(keys) == 46 and keys.keys() == bars.keys(), "Missing intraday record")
    return dict(sources=[PAIRED, FULL, WINDOWS, INDICATORS, SELECTION, PROBE, OBSERVATIONS],
                records=records, groups=summarize(records), **SAFETY)


def report(base, save=False):
    packet = inspect(base)
    if save:
        require(persist(base / AREA / DEST / "review", packet) == pin(packet), "Incorrect saved evidence")
    return dict(proof=pin(packet), groups=packet["groups"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
