"""Evaluate integer turnover rounding against the complete fixed set of printed 002564 balances."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_fixed_balances import BITS, CODE, INDEX, PROOF as FIXED, TABLES, intervals, label
from scripts.report_cn_control_issuer_balances import (
    DATES, DEFAULT, PROOF as PREVIOUS, ROOT, SAFETY, SYMBOL, hits, load, observations, persist, pin,
    pinned_sessions, rates, require, units,
)


PROOF = "f89151efd28561ece03eb10d6a5dba12b5e4e77301ef8c2ca77136e7e3154390"


def bands(volume, rate, precision, tolerance, *, code=CODE):
    """Return only blocks contained in the tests, splitting straddling blocks to integer leaves."""
    require(all(type(n) is int for n in (volume, rate, precision, tolerance))
            and volume > 0 and rate >= 0 and (precision, tolerance) in {(4, 4), (6, 4), (6, 6)},
            "Unsupported printed comparison")
    amount = 2 * volume * 100 * 10**precision
    width = 10**(precision - tolerance)
    high, low = 2*rate + width, 2*rate - width
    pending, result = [(BITS, 0)], {}
    while pending:
        level, block = pending.pop()
        first = block << level
        last = ((block+1) << level)-1
        if amount > last*high or amount < first*low:
            continue
        if first*high > amount and last*low < amount:
            result[label(level, block, code=code)] = "in"
        elif level:
            pending.extend([(level-1, 2*block), (level-1, 2*block+1)])
        else:
            require(first == last and amount in (first*low, first*high), "Non-boundary singleton")
            result[label(0, block, code=code)] = "edge"
    return result


def membership(markers, allowed, *, code=CODE):
    require(len(markers) == BITS+1 and len(set(markers)) == BITS+1 and markers[-1] == label(BITS, 0, code=code),
            "Incomplete printed reading")
    selected = [allowed[v] for v in markers if v in allowed]
    require(len(selected) <= 1, "Overlapping ranges")
    return selected[0] if selected else "out"


def comparisons(first, second, fixed, *, code=CODE):
    rules = dict(first=bands(*first, 4, 4, code=code), wide=bands(*second, 6, 4, code=code),
                 second=bands(*second, 6, 6, code=code))
    return {key: {k: membership(digests, allowed, code=code) for k, allowed in rules.items()}
            for key, digests in sorted(fixed.items())}


def inputs(day, read, secondary, *, symbol=SYMBOL):
    prices, basics = [[r for r in read(day, table) if r["ts_code"] == symbol]
                      for table in ("daily", "daily_basic")]
    require(len(prices) == len(basics) == 1 and prices[0]["trade_date"] == basics[0]["trade_date"] == day,
            "Nonunique daily evidence")
    bar, basic = prices[0], basics[0]
    alternative = secondary[day, symbol]
    first = units(bar["vol"], 100), units(basic["turnover_rate"], 10000)
    second = units(alternative[1], 1), units(alternative[2], 10**6)
    current = units(basic["float_share"], 10000)
    require(first[0] == second[0] and units(bar["close"], 100)*100 == units(alternative[0], 10000),
            "Changed volume or quote")
    return first, second, current


def inspect(base):
    packet = load(base / ROOT / "fixed-amounts", FIXED)
    dates = load(base / ROOT / "full-comparison", DATES)["records"][SYMBOL]
    earlier = load(base / ROOT / "issuer-comparison", PREVIOUS)
    fixed = packet["intervals"]
    require(packet["inputs"] == [TABLES, INDEX["complete"]] and packet["host"] == "quantitative"
            and fixed.keys() == earlier["known"].keys() and len(fixed) == 14, "Changed original comparison")
    a, b = observations(base)
    secondary = a | b
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    results = []
    for row, prior in zip(dates, earlier["dates"], strict=True):
        day = row["day"]
        require(day == prior["day"], "Wrong comparison day")
        if "different" not in row:
            require(prior == dict(day=day, status=row["status"]), "Changed missing observation")
            results.append(prior)
            continue
        require(prior["original"] == pin(row) and row["quantity"] and row["close"], "Unverified public comparison")
        first, second, current = inputs(day, read, secondary)
        check = comparisons(first, second, dict(fixed, current=intervals(current)))
        require(first[0] == second[0] and check.pop("current") == rates(first, second, current)
                == row["readings"]["current"], "Rounding interval disagreement")
        all_rates = {}
        for key, record in prior["observations"].items():
            if "rates" in record:
                require(record["rates"] == check[key], "Different match on observed class")
            all_rates[key] = dict(timing=record["timing"], original="rates" in record, rates=check[key])
        results.append(dict(day=day, different=row["different"], observations=all_rates))
    require(len(results) == 489 and sum(v.get("different", False) for v in results) == 153, "Missing result")
    return dict(host="server", inputs=[DATES, PREVIOUS, FIXED], records=results, **SAFETY)


def counts(data):
    totals = {}
    for name, disputed in (("all", False), ("different", True)):
        detail, summary = {}, Counter()
        for row in data["records"]:
            if "different" not in row or disputed and not row["different"]:
                continue
            summary["dates"] += 1
            for family in ("first", "wide", "second"):
                labels = hits(row, family)
                summary[family] += bool(labels)
                summary[family+"_multiple"] += len(labels) > 1
                group = row["observations"]
                summary[family+"_earlier"] += any(group[k]["timing"] == "published_before" for k in labels)
                summary[family+"_added"] += bool(labels) and all(not group[k]["original"] for k in labels)
                for key in labels:
                    evidence = detail.setdefault(key, Counter())
                    evidence.update([family, family+"_"+group[key]["timing"]])
                    evidence["edges"] += group[key]["rates"][family] == "edge"
        totals[name] = dict(coverage=summary, claims=detail)
    return totals


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed comparison against printed amounts")
    if save:
        persist(base / ROOT / "fixed-checks", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
