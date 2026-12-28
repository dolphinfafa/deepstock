"""Check whether the whole-lot and percent displays separate either existing daily source."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_monthly_third_feed import GROUPS, PROOFS, QUEUES, ROOT, mark
from scripts.report_cn_control_pre_release import PROOF as MARCH, ROOT as REGISTER
from scripts.report_cn_control_release_bases import (
    DATES, DEFAULT, PRIOR, SAFETY, WINDOWS, inputs, load, observations, persist, pin, pinned_sessions, rates, require,
)
from scripts.report_cn_monthly_volume_unit import (
    PAIRED, PREVIOUS, TARGET, batches, pair_check, pairing, primary, sample, units,
)


PROOF = "7b5d3e4ce7ee6c3b19a08ece1f6922675e32a818807c1c6f330c2cddbf016221"
SYMBOL = "002564.SZ"
PAPER = PROOFS[3]


def rounded(qty, divisor):
    require(type(qty) is int and qty >= 0 and type(divisor) is int and divisor > 0, "Changed integer precision")
    return (2*qty+divisor)//(2*divisor)


def potential(rate, factor):
    """Intersect closed half-unit intervals, using the finer reported percentage as the observation."""
    require(type(rate) is int and rate >= 0 and factor in (100, 10000), "Changed comparison scale")
    n = rate//factor
    return {v for v in (n, n+1) if 2*abs(rate-v*factor) <= factor+1}


def outcome(a, b):
    return "both" if a and b else "first" if a else "second" if b else "neither"


def check(code, day, row, price, a, b):
    scale = 10000
    require(a[0] == b[0] > 0 and price > 0 and a[1] >= 0 and b[1] >= 0,
            "Wrong daily coverage or precision")
    quantity = a[0]
    n = rounded(quantity, 100)
    volume = "nearest" if mark(code, day, "lots", n) == row["lots"] else "other"
    if volume == "nearest" and quantity == 100*n:
        volume = "exact"
    label = dict(close=mark(code, day, "close", price) == row["close"], lots=volume,
                 half=quantity%100 == 50, lower=mark(code, day, "lots", quantity//100) == row["lots"],
                 upper=mark(code, day, "lots", (quantity+99)//100) == row["lots"], observed_zero=row["printed_zero"],
                 use=pin(row), measured=row["rate"] is not None)
    if row["rate"] is None:
        return label
    require(row["printed_zero"] == (row["rate"] == mark(code, day, "turnover", 0)), "Conflicting reported zero")
    first, second = a[1], b[1]

    def fits(v):
        return mark(code, day, "turnover", v) == row["rate"]

    x, y = rounded(first, 100), rounded(second, scale)
    s, t = potential(first, 100), potential(second, scale)
    return dict(label, rounding=outcome(fits(x), fits(y)), different=x != y,
                inclusive=outcome(any(fits(v) for v in s), any(fits(v) for v in t)),
                separated=s.isdisjoint(t), first_tie=first%100 == 50, second_tie=second%scale == scale//2)


def sample_group(base, public):
    pairs, days = pairing(base)
    rows, sessions = primary(base, pairs)
    other, stamp = batches(base, pairs, days)
    legacy = load(base / TARGET / "review", PREVIOUS)
    earlier, _ = sample(pairs)
    require(days == sessions and pin(pair_check(rows, other, days, stamp)) == PAIRED, "Different paired observations")
    evidence = {(r["day"], r["symbol"]): r for r in legacy["records"]}
    order = [(day, c[:6], p[:6]) for day, _, c, p in earlier if day > "20140101"]
    require(order == [(d, *codes) for d, _, codes in GROUPS[:-1]], "Wrong dated sample")
    output = []
    for row in rows:
        d, _, symbol, side, _, qty, _, _, price, rate, *_ = row
        code = symbol[:6]
        if code == SYMBOL[:6] or code not in public or d not in public[code]:
            continue
        orig = evidence[d, symbol]
        bar = other[d, symbol]
        require(orig["volume_equal"] and orig["other_fits6"] and orig["side"] == side
                and price*100 == units(bar[0], 10000), "Different earlier case or control")
        test = check(code, d, public[code][d], price, (qty, rate), (units(bar[1], 1), units(bar[2], 10**6)))
        output.append(dict(code=symbol, day=d, source=pin([row, bar, orig]), group=side, **test))
    require(len(output) == 8 and len({r["code"] for r in output}) == 8, "Unmatched public target")
    return output


def timeline(base, public):
    held, extra = observations(base)
    secondary = held | extra
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    series = load(base / PRIOR / "full-comparison", DATES)["records"][SYMBOL]
    windows = load(base / PRIOR / "disputed-months", WINDOWS)["records"]
    record = load(base / REGISTER / "pre-release", MARCH)
    labels = {r["day"]: v for r, v in zip(windows, record["chronology"], strict=True) if r["code"] == SYMBOL}
    selected = dict(public)
    output = []
    for r in series:
        d = r["day"]
        if not GROUPS[-1][0] <= d <= GROUPS[-1][1]:
            continue
        item = selected.pop(d, None)
        meta = dict(code=SYMBOL, day=d, source=pin(r))
        if "different" not in r:
            output.append(dict(meta, group="other_day", supplied=bool(item), state=r["status"]))
            continue
        a, b, current = inputs(d, read, secondary, symbol=SYMBOL)
        require(rates(a, b, current) == r["readings"]["current"] and (d in labels) == r["different"],
                "Changed first or second observation")
        group = labels.get(d, "same")
        if item is None:
            output.append(dict(meta, group=group, missing=True))
            continue
        price = units(secondary[d, SYMBOL][0], 10000)//100
        result = check(SYMBOL[:6], d, item, price, a, b)
        output.append(dict(meta, group=group, missing=False, **result))
    require(not selected and sum(r["group"] == "unresolved" for r in output) == 44, "Unknown trading date")
    return output


def inspect(base):
    data = load(base / ROOT / "checks", PAPER)
    require(data["host"] == "quantitative" and data["stage"] == 3 and data["queue"] == QUEUES[3]
            and len(data["sources"]) == 18 and len(data["records"]) == 9, "Wrong public evidence")
    records = data["records"]
    earlier = sample_group(base, records)
    series = timeline(base, records[SYMBOL[:6]])
    return dict(host="server", inputs=[PAPER, DATES, WINDOWS, MARCH, PREVIOUS, PAIRED],
                records=earlier+series, **SAFETY)


def counts(data):
    rows = data["records"]
    outcomes = {}
    for group in sorted({r["group"] for r in rows}):
        chosen = [r for r in rows if r["group"] == group]
        use = [r for r in chosen if r.get("measured")]
        outcomes[group] = dict(total=len(chosen), reported=len(use), extra=sum(r.get("supplied", False) for r in chosen),
                absent=sum(r.get("missing", False) for r in chosen), volume=Counter(r["lots"] for r in use),
                rounded=Counter(r["rounding"] for r in use), inclusive=Counter(r["inclusive"] for r in use),
                exclusive=Counter(r["inclusive"] for r in use if r["separated"]),
                **{k: sum(r[k] for r in use) for k in ("close", "lower", "upper", "half", "different",
                                                    "first_tie", "second_tie", "separated", "observed_zero")})
    return outcomes


def report(base=DEFAULT.parent, *, save=False):
    result = inspect(base)
    require(pin(result) == PROOF, "Different third-party observations")
    if save:
        persist(base / ROOT / "comparisons", result)
    return dict(proof=PROOF, counts=counts(result), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
