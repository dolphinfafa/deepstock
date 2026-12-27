"""Evaluate quantity bounds, decimal ties, wrong-issuer controls and auction amount precision."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path
import struct

from scripts.audit_cn_statement_timeline import persist
from scripts.report_cn_turnover_auction import (
    AUCTION, DEFAULT, SAFETY, STORE, auction, batches, collect, common, inspect as earlier,
    pairing, pin, primary, require, selected, shares, units,
)

SOURCE = "8a8ef21cbe8d3c069e529bf594e7ec6656b0e7cd184e7d387a8a0d8334a2a238"


def amount_check(price, quantity, reported):
    """Price and amounts in fen. Keep the observed quantity, amount and differences off the report."""
    require(all(type(n) is int and n > 0 for n in (price, quantity, reported)), "Invalid closing evidence")
    exact = price * quantity
    distance = abs(exact - reported)
    group = next((name for ceiling, name in ((0, "exact"), (50, "half_yuan"), (500, "five_yuan"),
                                             (5000, "fifty_yuan")) if distance <= ceiling), "larger")
    unit = {"exact": 1, "half_yuan": 100, "five_yuan": 1000, "fifty_yuan": 10000}.get(group)
    nearest = (exact + 50) // 100 * 100
    binary = struct.unpack("!f", struct.pack("!f", exact / 100))[0]
    approximate = (Decimal.from_float(binary) * 100).to_integral_value(rounding=ROUND_HALF_UP)
    return dict(band=group, exact=distance == 0, higher=reported > exact, aligned=unit is not None and reported % unit == 0,
                nearest_yuan=nearest == reported, whole_yuan=reported % 100 == 0, truncated=exact // 100 * 100 == reported,
                binary32=approximate == reported, back=(2 * reported + price) // (2 * price) == quantity)


def digits(qty, denominator, printed):
    """Determine rounding at exactly four decimals of a percentage, without binary float."""
    require(qty >= 0 and denominator > 0 and printed >= 0, "Invalid turnover basis")
    n, r = divmod(qty * 1000000, denominator)
    tie = r * 2 == denominator
    up = n + int(r * 2 >= denominator)
    even = n + int(r * 2 > denominator or (tie and n % 2))
    inclusive = printed in (n, n + 1) if tie else printed == up
    lower, upper = shares(printed, denominator)
    require(inclusive == (lower <= qty <= upper), "Independent quantity interval mismatch")
    return dict(inside=inclusive, tie=tie, even=printed == even, half_up=printed == up)


def distance(qty, bounds):
    require(bounds is not None, "Empty original joint interval")
    gap = max(0, bounds[0] - qty, qty - bounds[1])
    return next((k for n, k in ((0, "inside"), (1, "one"), (50, "half_lot"), (100, "lot"))
                 if gap <= n), "larger")


def controls(total, interval, original, quantities, peer):
    """Compare every other published auction quantity at the same venue on the same day."""
    lo, hi = total - interval[1], total - interval[0]
    require(original in quantities and peer in quantities and peer != original, "Missing same-day peer")
    alternatives = {k: lo <= v <= hi for k, v in quantities.items() if k != original}
    return dict(own=lo <= quantities[original] <= hi, alternatives=len(alternatives), peer=alternatives[peer],
                collisions=sum(alternatives.values()), unique=lo <= quantities[original] <= hi and not any(alternatives.values()))


def check(row, raw, second, published, available, counterpart, before):
    day, _, code, side, _, qty, fl, _, close, rate, *_ = row
    free, extra = (units(raw[k], 10000) for k in ("free_share", "turnover_rate_f"))
    price, auction_qty, amount = (units(published[k], scale) for k, scale in (("close", 100), ("vol", 1), ("amount", 100)))
    require(code == published["ts_code"] == before["code"] == raw["ts_code"] and
            day == published["trade_date"] == before["day"] == raw["trade_date"] and
            side == before["side"] and close == price and auction_qty == available[code], "Different closing inputs")
    result = dict(day=day, code=code, side=side, different=before["different"], amount=amount_check(price, auction_qty, amount))
    require(result["amount"]["exact"] == before["amounts_agree"], "Different consideration")
    interval = common(shares(rate, fl), shares(extra, free))
    require(interval is not None, "No common quantity")
    for name, volume in (("primary", qty), ("secondary", units(second[1], 1))):
        c = controls(volume, interval, code, available, counterpart)
        for kind, q in (("total", volume), ("remainder", volume - auction_qty)):
            a, b = digits(q, fl, rate), digits(q, free, extra)
            original = before[name][kind]
            require(a["inside"] == original["primary"] and b["inside"] == original["free"]
                    and (kind != "remainder" or original["both"] == c["own"]), "Different published rate match")
            result[name + "_" + kind] = dict(ties=int(a["tie"]) + int(b["tie"]),
                    inside=original["both"], primary=a["inside"], free=b["inside"],
                    half_up=a["half_up"] and b["half_up"], even=a["even"] and b["even"],
                    gap=distance(q, interval))
        result[name] = c
    return result


def profile(items):
    rows = [r["amount"] for r in items]
    bands = Counter(r["band"] for r in rows)
    fields = ("exact", "higher", "aligned", "nearest_yuan", "whole_yuan", "truncated", "binary32", "back")
    checks = {label: {key: sum(r[key] for r in subset) for key in fields}
              for label, subset in (("amount", rows), ("nonexact", [r for r in rows if not r["exact"]]))}
    results = dict(records=len(items), bands=dict(bands), **checks)
    for name in ("primary", "secondary"):
        results[name] = {k: sum(r[name][k] for r in items)
                         for k in ("own", "alternatives", "peer", "collisions", "unique")}
        for suffix in ("_total", "_remainder"):
            key = name + suffix
            stats = {k: sum(r[key][k] for r in items) for k in ("ties", "primary", "free", "inside", "half_up", "even")}
            results[key] = dict(gaps=dict(Counter(r[key]["gap"] for r in items)), **stats)
    return results


def report(base, save=False):
    before = earlier(base)
    require(pin(before) == SOURCE, "Closing comparison changed")
    closing, stamp = auction(base)
    require(stamp["proof"] == AUCTION, "Different closing receipts")
    pairs, days = pairing(base)
    hints = {(d, c): p for d, _, a, b in selected(pairs) for c, p in ((a, b), (b, a))}
    require(hints.keys() == closing.keys(), "Unmatched cases")
    prices, _ = primary(base, pairs)
    daily, _ = batches(base, pairs, days)
    info, _ = collect(base)
    quantities = defaultdict(dict)
    for (d, c), v in closing.items():
        quantities[d, c[-2:]][c] = units(v["vol"], 1)
    original = {(r["day"], r["code"]): r for r in before["records"]}
    cases = []
    for row in prices:
        d, _, c = row[:3]
        k = d, c
        if k in hints:
            cases.append(check(row, info[k], daily[k], closing[k], quantities[d, c[-2:]], hints[k], original[k]))
    require(len(cases) == len(original) == len(hints), "Missing paired quantity bounds")
    groups = defaultdict(list)
    for r in cases:
        groups[r["side"]].append(r)
        groups[r["day"] + "_" + r["side"]].append(r)
        if r["side"] == "case" and not r["secondary"]["own"]:
            groups["outside_" + ("changed" if r["different"] else "same")].append(r)
        if r["primary"]["own"] != r["secondary"]["own"]:
            groups["daily_difference"].append(r)
    summary = {key: profile(rows) for key, rows in groups.items()}
    packet = dict(source=SOURCE, records=cases, groups=summary, **SAFETY)
    if save:
        require(persist(base / STORE / "precision", packet) == pin(packet), "Different precision evidence")
    return dict(proof=pin(packet), groups=summary, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
