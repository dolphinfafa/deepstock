"""Reopen both dated tables before attributing a difference to price, units or share definition."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import gzip
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_indicator_controls import FULL, NOW, PREVIOUS, collect
from scripts.report_cn_turnover_controls import (
    AREA, DEFAULT, PRIMARY, REPEAT, SCOPE, calendar_slots, pairing, pin, primary, require, totals,
)
from scripts.report_cn_turnover_windows import FLOAT, RATE, REGISTER as WINDOWS, TOTAL, units

REGISTER = "ac8953b4ff9e342d962ae1ea10e40c5a1fabe921a8080292e5ab8f24ff96d62f"


def rate_match(quantity, rate, shares, factor=1):
    """Require the measured volume to fall within half the printed percentage unit."""
    return abs(quantity * 1000000 * factor - rate * shares) * 2 <= shares


def market_match(price, shares, amount, factor=1):
    return abs(price * shares - amount * 1000000 * factor) * 2 <= 1000000 * factor


def inspect(row, item):
    day, kind, code, group, flags, qty, floating, total, price, rate, cap, whole = row
    require(item and item.keys() == set(NOW) and item["trade_date"] == day and item["ts_code"] == code,
            "Missing or incorrect historical identity")
    previous = [units(item[key], 10000) for key in PREVIOUS[2:]]
    require(previous == [rate, total, floating, whole, cap], "Original indicator changed")
    fine = units(item["close"], 1000000)
    free, other = [units(item[k], 10000) for k in ("free_share", "turnover_rate_f")]
    require(None not in (fine, free, other) and min(fine, free) > 0 and other >= 0, "Missing or changed precision")
    basic = rate_match(qty, rate, floating)
    market = market_match(fine, floating, cap) and market_match(fine, total, whole)
    daily = market_match(price * 10000, floating, cap) and market_match(price * 10000, total, whole)
    require(basic == (not flags & RATE) and daily == (not flags & (FLOAT | TOTAL)), "Changed daily arithmetic")
    distance = abs(fine - price * 10000)
    scaled = (not market and not basic and all(x % 10 == 0 for x in (floating, total, free))
              and market_match(fine, floating, cap, 10) and market_match(fine, total, whole, 10)
              and rate_match(qty, rate, floating, 10) and rate_match(qty, other, free, 10))
    return dict(day=day, code=code, kind=kind, group=group, price_same=distance == 0, within_fen=distance <= 5000,
                half_fen=distance == 5000, different_price=distance > 5000, daily_market=daily,
                own_float=market_match(fine, floating, cap), own_total=market_match(fine, total, whole),
                explained_by_close=not daily and market, rate=basic, free_rate=rate_match(qty, other, free),
                shares_equal=free == floating, free_above=free > floating, rates_equal=rate == other,
                both_rates_fail=not basic and not rate_match(qty, other, free), factor_ten=scaled,
                matches_notice=code == "002563.SZ" and group == "case" and free == 70000000,
                proof=pin([row, [str(Decimal(item[k])) for k in NOW[2:]]]))


def category(item):
    if item["code"] in REPEAT:
        return item["code"]
    if item["day"] == "20201023":
        return "october23"
    return "other"


def affected(days, results, records):
    """Trace only original rate discrepancies into the existing mature history exception register."""
    pos = {d: i for i, d in enumerate(days)}
    issues = defaultdict(list)
    for item in results:
        if item["group"] == "case" and not item["rate"]:
            issues[item["code"]].append((pos[item["day"]], category(item)))
    require(sum(map(len, issues.values())) == 284, "Different rate cases")
    windows = []
    for width, day, master, _, counts, flags in records:
        if not flags.get("rate"):
            continue
        stop = pos[day]
        labels = Counter(label for code, dates in issues.items() for i, label in dates
                         if stop - width < i <= stop and exchange_symbol(master, days[i]) == code)
        require(sum(labels.values()) == flags["rate"], "Different rolling count")
        missing = any(counts.get(k) for k in ("outside", "listing_gap", "invalid_basic",
                                              "unsupported_halt", "disputed_quote"))
        windows.append([width, day, master, missing, dict(sorted(labels.items()))])
    return windows


def measure(rows, data, days, records):
    require(pin(rows) == PRIMARY and len(data) == len(rows) == 734, "Changed comparison population")
    groups, results = defaultdict(list), []
    ends = {days[i] for i, slot in calendar_slots(days).items() if slot == "month_end"}
    for row in rows:
        day, kind, code, group = row[:4]
        item = inspect(row, data.get((day, code)))
        results.append(item)
        groups[group].append(item)
        if group == "case":
            groups[kind].append(item)
            if kind in ("both", "rate", "capitalization"):
                groups["discrepancy"].append(item)
                groups[category(item)].append(item)
                if day in ends:
                    groups["discrepancy_cutoff"].append(item)
    windows = affected(days, results, records)
    return dict(sources=[PRIMARY, SCOPE, FULL, WINDOWS], groups={k: totals(v) for k, v in groups.items()},
                records=results, windows=windows, input_changes=0, holdout_locked=True,
                outcomes_examined=False, strategy_input_approved=False)


def report(base, save=False):
    pairs, days = pairing(base)
    rows, checked = primary(base, pairs)
    data, stamp = collect(base)
    prior = json.loads(gzip.decompress((base / AREA / "review" / (WINDOWS + ".json.gz")).read_bytes()))
    require(pin(prior) == WINDOWS and stamp["proof"] == FULL and not stamp["absent"] and days == checked,
            "Different dates or indicator evidence")
    packet = measure(rows, data, days, prior["records"])
    require(pin(packet) == REGISTER, "Changed activity diagnostic")
    if save:
        persist(base / AREA / "indicators", packet)
    return dict(proof=REGISTER, groups={k: packet["groups"][k] for k in ("case", "peer", "discrepancy_cutoff")},
                windows=len(packet["windows"]), input_changes=0, strategy_input_approved=False,
                outcomes_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
