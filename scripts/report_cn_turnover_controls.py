"""Compare original daily precision and missing cases. Produce only evidence, no substituted observations."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_turnover_controls import (
    AREA, DEFAULT, SCOPE, batches, pairing, pin, pinned_sessions, require,
)
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_turnover_windows import compare, units

EXTERNAL = "8b28be799c7943801697c5cad2cdd2a9252f29e5f6de6b42f77b337741c05850"
PRIMARY = "657ef26e409f62cc30b80381eabdf37d65a77900ab689f874d7cffb306ee606c"
REGISTER = "a92e39bdce7f17ac948e57dcf319c64b360a78f201c7fe2fb1e30c4342d35e73"
REPEAT = {"002563.SZ", "002862.SZ", "000901.SZ"}


def primary(base, pairs):
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    byday = defaultdict(list)
    for d, label, case, other in pairs:
        for which, code in (("case", case), ("peer", other)):
            byday[d].append((label, code, which))
    rows = []
    for day in sorted(byday):
        bars, basics = ({r["ts_code"]: r for r in read(day, a)} for a in ("daily", "daily_basic"))
        for label, code, group in byday[day]:
            bar = bars.get(code)
            if bar is None:
                require((label, group, code, day) == ("renumbered", "case", "000022.SZ", "20131114"),
                        "Unexpected master-only bar")
                bar = bars[CODE_CHANGES[code][0]]
                require(exchange_symbol(bar["ts_code"], day) == code, "Unconfirmed historical identity")
            item = basics[code]
            require(item["trade_date"] == bar["trade_date"] == day, "Different session")
            fl, total, rate, cap, full = [units(item[k], 10000) for k in
                                          ("float_share", "total_share", "turnover_rate", "circ_mv", "total_mv")]
            rows.append([day, label, code, group, compare(bar, item), units(bar["vol"], 100), fl, total,
                         units(bar["close"], 100), rate, cap, full])
    require(pin(rows) == PRIMARY, "Different historical fields")
    return rows, days


def band(quantity, rate, precision):
    """Inclusive bounds on integer share counts. Guard against missing or zero rates."""
    require(all(type(v) is int for v in (quantity, rate, precision)) and quantity > 0 and rate > 0
            and precision in (4, 6), "Unusable rate interval")
    twice = 2 * quantity * 100 * 10**precision
    return [(twice + 2 * rate) // (2 * rate + 1), twice // (2 * rate - 1)]


def cap_band(market, fen):
    require(type(market) is int and type(fen) is int and market > 0 and fen > 0, "Unusable value units")
    return [(market * 100 - 50 + fen - 1) // fen, (market * 100 + 50) // fen]


def overlap(intervals):
    """Empty intersection remains empty. Never resolve an empty set to a nearby share count."""
    require(intervals, "No evidence")
    lo, hi = max(v[0] for v in intervals), min(v[1] for v in intervals)
    return None if lo > hi else [lo, hi]


def paired(row, second):
    day, label, code, group, flags, qty, floating, total, price, rate, cap, full = row
    require(second and len(second) == 3 and all(second), "Missing original measurement")
    extra_price, extra_qty, extra_rate = [units(x, factor) for x, factor in zip(second, (10000, 1, 10**6), strict=True)]
    require(None not in (extra_price, extra_qty, extra_rate) and min(extra_price, extra_qty) > 0 and extra_rate >= 0
            and len(second[2].partition(".")[2]) == 6, "Unexpected daily precision")
    difference = abs(extra_rate - rate * 100)
    return dict(day=day, code=code, group=group, label=label, controls=flags, price=extra_price == price * 100,
                shares=extra_qty == qty, within_half_lot=abs(extra_qty - qty) <= 50,
                same_rate=difference == 0, within_rate=difference <= 50, half=difference == 50,
                zero=extra_rate == 0, zero_original=rate == 0,
                second_fits6=abs(extra_rate * floating - extra_qty * 10**8) * 2 <= floating,
                second_fits4=abs(extra_rate * floating - extra_qty * 10**8) * 2 <= floating * 100,
                first_fits4=abs(rate * floating - qty * 10**6) * 2 <= floating,
                quantity_only=abs(rate * floating - extra_qty * 10**6) * 2 <= floating,
                value=abs(price * total - full * 100) <= 50, float_value=abs(price * floating - cap * 100) <= 50,
                close_possible=abs(price * total - full * 100) * 2 <= total + 100,
                same_share_count=total == floating, proof=pin([row, second]))


def repeated(rows, second):
    groups = defaultdict(list)
    for row in rows:
        d, _, code, label, _, q, fl, sh, px, rate, cap, total = row
        if code not in REPEAT or label != "case":
            continue
        _, alt, to = second[d, code]
        groups[code, fl, sh].append([d, band(q, rate, 4), band(units(alt, 1), units(to, 10**6), 6),
                                     cap_band(cap, px), cap_band(total, px)])
    result = []
    for (code, fl, sh), lines in sorted(groups.items()):
        sources = {k: overlap([r[i] for r in lines]) for i, k in
                   enumerate(("original_rate", "other_rate", "circulation", "full"), 1)}
        common = overlap([v for r in lines for v in r[1:3]])
        result.append(dict(code=code, count=len(lines), start=lines[0][0], stop=lines[-1][0], daily=[fl, sh],
                           sources=sources, combined=common, checked=pin(lines)))
    return result


def totals(rows):
    return dict(n=len(rows), **Counter(k for r in rows for k, v in r.items() if v is True))


def measure(rows, second, days, stamp):
    require(stamp["versions"] == EXTERNAL and stamp["observations"] == len(rows) == len(second) == 734
            and stamp["count"] == 144 and not stamp["missing"] and not stamp["blanks"], "Different paired source")
    slots = calendar_slots(days)
    ends = {days[i] for i, item in slots.items() if item == "month_end"}
    checked, groups = [], defaultdict(list)
    for row in rows:
        day, label, code, group = row[:4]
        item = paired(row, second[day, code])
        checked.append(item)
        groups[group].append(item)
        if group == "case":
            groups[label].append(item)
            if day in ends:
                groups["cutoff"].append(item)
            if label in {"both", "rate", "capitalization"}:
                groups["discrepancy"].append(item)
                if day in ends:
                    groups["discrepancy_cutoff"].append(item)
                if code in REPEAT:
                    groups[code].append(item)
                else:
                    groups["single"].append(item)
                if day == "20201023":
                    groups["october23"].append(item)
    return dict(source=EXTERNAL, pairs=SCOPE, primary=PRIMARY, records=checked, repeats=repeated(rows, second),
                groups={k: totals(v) for k, v in groups.items()}, outcomes_examined=False, holdout_locked=True,
                input_changes=0, strategy_input_approved=False)


def report(base, save=False):
    pairs, days = pairing(base)
    other, meta = batches(base, pairs, days)
    rows, matched = primary(base, pairs)
    require(days == matched, "Different development calendar")
    data = measure(rows, other, days, meta)
    require(pin(data) == REGISTER, "Changed daily comparisons")
    if save:
        persist(base / AREA / "pairs", data)
    return dict(proof=REGISTER, groups={k: data["groups"][k] for k in ("case", "peer", "discrepancy")},
                input_changes=0, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
