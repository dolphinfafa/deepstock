"""Separate direct, paired and immediately prior price references. A fit is arithmetic evidence only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from fractions import Fraction
import gzip
import json
import math
from pathlib import Path

from deepstock.data.cn_panel import DAILY
from deepstock.research.portfolio.adapters.cn import _join, exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_band_pairs import (
    API, AREA, DEFAULT, FIXED, ISSUES, PROBE, SCOPE, DataStore, checked, pin, pinned_sessions, plan, request, require,
)
from scripts.report_cn_band_precision import ORDINARY, as_fen, calendar_slots, compare, examination, rounded
from scripts.report_cn_band_references import TAGS

PREVIOUS = "ff75518e5b806cd9c1e66bf50f4473dd13af003c7ed6623e793e21ad65f1b2e5"
RECEIPTS = "75c7d01d0ace82a7493338083b842cd695cbb8cc474fa00590159c8066a65161"
RESULT = "d933fa2fa37e402512285d2a0a9c80cce547a0e1872399d2b92c99ca3f91fe8d"


def price(raw):
    if raw is None:
        return "missing", None
    require(type(raw) in (Decimal, int) and Decimal(raw).is_finite(), "Expected a native decimal")
    if raw <= 0:
        return "nonpositive", None
    value = raw * 100
    if value != int(value):
        return "fractional", None
    return "integer", int(value)


def fits(up, low, reference, width):
    """Intersect half-open input intervals. Never use their midpoint as a reference."""
    require(all(type(v) is int for v in (up, low, reference)) and up > low > 0 and reference > 0
            and width in (5, 10), "Whole-fen prices and an ordinary width required")
    first = Fraction(100 * up - 50, 100 + width), Fraction(100 * up + 50, 100 + width)
    last = Fraction(100 * low - 50, 100 - width), Fraction(100 * low + 50, 100 - width)
    a, b = max(first[0], last[0]), min(first[1], last[1])
    possible = a < b
    whole = math.ceil(a) < b
    nearby = max(a, Fraction(2 * reference - 1, 2)) < min(b, Fraction(2 * reference + 1, 2))
    actual = a <= reference < b
    upper, lower = rounded(reference, 100 + width), rounded(reference, 100 - width)
    require(actual == ((up, low) == (upper, lower)), "Endpoint arithmetic disagrees")
    return dict(feasible=possible, integer=whole, rounds_to_daily=nearby, exact=actual,
                upper=up == upper, lower=low == lower, gap_up=up - upper, gap_low=low - lower)


def limits(bar, pair):
    """Compare the original categories before examining any alternative."""
    state, paired = price(pair["pre_close"])
    u, l = price(pair["up_limit"])[1], price(pair["down_limit"])[1]
    require(as_fen(bar["pre_close"]) > 0, "Invalid historical daily reference")
    reference = as_fen(bar["pre_close"])
    same = Decimal(str(bar["pre_close"])) == pair["pre_close"]
    if state != "integer":
        result = "reference_" + state
    elif not u or not l:
        result = "sub_fen_observation"
    else:
        result = compare(paired, u, l)[0]
    return dict(same=same, reference=reference, upper=u, lower=l, method=result, state=state)


def nearby(previous, old, pair, day, earlier):
    if previous["reference"] in ("unavailable", "listing"):
        return previous["reference"]
    require(earlier and previous["prior_day"] == earlier < day and previous["symbol"] == pair["ts_code"],
            "Missing prior date or symbol")
    if old is None:
        return "missing"
    require(old["trade_date"] == earlier and old["ts_code"] == pair["ts_code"], "Date or security changed")
    ends = [old[k] is not None and Decimal(str(old[k])) == pair[k] for k in ("up_limit", "down_limit")]
    return "both" if all(ends) else "upper" if ends[0] else "lower" if ends[1] else "neither"


def prior_rows(base):
    data = json.loads(gzip.decompress((base / ISSUES / "previous" / (PREVIOUS + ".json.gz")).read_bytes()))
    require(pin(data) == PREVIOUS and data["checks"] == FIXED and data["holdout_locked"]
            and not data["strategy_input_approved"] and not data["outcomes_examined"], "Changed earlier study")
    notes = {(r["day"], r["symbol"]): r for r in data["records"]}
    require(len(notes) == len(data["records"]) == 349, "Changed reference population")
    return notes


def group(tiers, label, same, original, new):
    target = tiers[label]
    target["observations"] += 1
    target["same"] += int(same)
    target["changed_categories"] += int(original != new)
    target["ordinary"] += int(new in ORDINARY)
    target["unexplained"] += int(new == "unexplained")


def session(day, quotes, raw_limits, known, starts, expected, older, recent, earlier, slot, stats, records):
    data = {key: [] for key in DAILY}
    data.update(daily=quotes, stk_limit=raw_limits)
    audit = Counter()
    joined = _join(day, data, known, audit)[0]
    require(not audit["obsolete_code"], "Unexpected code history")
    counts = Counter()
    for key, bar in sorted(joined["daily"].items()):
        if key not in known:
            continue
        require(key in joined[API], "Missing original limit observation")
        src = joined[API][key]
        symbol = exchange_symbol(key, day)
        limits_legacy = {k: float(src[k]) for k in ("up_limit", "down_limit")}
        was, observed, checked_again = examination(bar, limits_legacy)
        details = limits(bar, src)
        same, method = details["same"], details["method"]
        require(not same or was == method, "Same reference but different calculation")
        listing = starts[key][0] == day
        mature = day >= starts[key][1]
        outside = observed in ("above", "below")
        found = expected.pop((day, symbol), None)
        require((found is not None) == (was not in ORDINARY or outside), "Changed observation set")
        if found is not None:
            require(found[:8] == [day, symbol, was, observed, checked_again, slot, listing, mature],
                    "Changed original price category or slot")
        tiers = ["quoted", "original_" + was]
        if listing:
            tiers.append("listing")
        if outside:
            tiers.append("outside")
        if slot == "month_end":
            tiers.append("month_end")
        if was in TAGS:
            tiers.append("special")
        if mature and slot and was in TAGS:
            tiers.append("special_" + slot)
        for label in tiers:
            group(stats, label, same, was, method)
        counts["all"] += 1
        counts["changed"] += int(not same)
        counts["state_" + details["state"]] += 1
        if was in TAGS:
            prior = older.pop((day, symbol))
            require(prior["method"] == was and prior["observed"] == observed and prior["slot"] == slot
                    and mature == prior["mature"], "Earlier reference record changed")
            repeated = nearby(prior, recent.get(symbol), src, day, earlier)
            interval = {}
            if was == "unexplained":
                interval = {str(p): fits(details["upper"], details["lower"], details["reference"], p) for p in (5, 10)}
                require(not any(v["exact"] for v in interval.values()), "Ordinary observation in residuals")
            records.append(dict(day=day, symbol=symbol, method=was, earlier=prior["reference"],
                                factor=prior["factor"], held=prior["held"], repeated=repeated, slot=slot,
                                mature=mature, intervals=interval, paired=method, same=same))
    return dict(date=day, counts=dict(counts), aliases=dict(audit))


def inspect(base, progress=False):
    (probe, rest), inputs, original = plan(base)
    _, days, names, read = pinned_sessions(inputs[0])
    all_days = sorted(probe + rest)
    slots = calendar_slots(days)
    starts = {n["ts_code"]: (n["list_date"], (date.fromisoformat(n["list_date"]) + timedelta(days=365))
              .strftime("%Y%m%d")) for n in names}
    root = base / AREA
    receipts = json.loads((root / "all.json").read_bytes())
    require(receipts["receipts"] == pin(receipts["records"]) == RECEIPTS and receipts["documents"] == 1045
            and receipts["original"] == FIXED and receipts["scope"] == SCOPE and not receipts["outcomes_examined"]
            and receipts["holdout_locked"] and not receipts["strategy_input_approved"], "Changed archive")
    store = DataStore(root)
    older = prior_rows(base)
    expected = {(r[0], r[1]): r for r in original}
    require(len(original) == len(expected), "Repeated exception")
    prior_dates = {d for d, _ in older}
    receipts_seen, trend, refs = {}, [], []
    stats = defaultdict(Counter)
    for i, day in enumerate(all_days, 1):
        raw_limits, key = checked(root, store, inputs, day)
        rid = request(day).key
        require(receipts["records"][rid] == key, "Changed receipt identity")
        receipts_seen[rid] = key
        idx = days.index(day)
        earlier = days[idx - 1] if idx else None
        recent = {}
        if earlier and day in prior_dates:
            seq = read(earlier, API)
            recent = {r["ts_code"]: r for r in seq}
            require(len(recent) == len(seq), "Repeated earlier limit row")
        trend.append(session(day, read(day, "daily"), raw_limits, set(starts), starts, expected, older,
                             recent, earlier, slots.get(idx), stats, refs))
        if progress and i % 100 == 0:
            print(json.dumps(dict(dates=i, rows=stats["quoted"]["observations"])), flush=True)
    require(not expected and not older and receipts_seen == receipts["records"]
            and pin({request(day).key: receipts_seen[request(day).key] for day in probe}) == PROBE
            and [stats[k]["observations"] for k in ("listing", "outside", "special", "month_end")]
            == [1426, 395, 349, 251801], "Incomplete comparison")
    return dict(source=RECEIPTS, previous=PREVIOUS, scope=SCOPE, classes=dict(stats), dates=trend, records=refs,
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


def profile(cases):
    def some(r, key):
        return any(v[key] for v in r["intervals"].values())

    return dict(rows=len(cases), dates=len({x["day"] for x in cases}), names=len({x["symbol"] for x in cases}),
                repeated=Counter(x["repeated"] for x in cases), prior=Counter(x["earlier"] for x in cases),
                feasible=Counter("whole" if some(x, "integer") else "fractional" if some(x, "feasible") else "none"
                                 for x in cases), paired=Counter(x["paired"] for x in cases),
                rounds=sum(some(r, "rounds_to_daily") for r in cases),
                matched=Counter("both_widths" if some(r, "upper") and some(r, "lower") else
                                "upper" if some(r, "upper") else "lower" if some(r, "lower") else "neither"
                                for r in cases),
                fit={p: Counter("whole" if r["intervals"][p]["integer"] else
                                "fractional" if r["intervals"][p]["feasible"] else "none" for r in cases)
                     for p in ("5", "10")})


def summary(packet):
    rows = packet["records"]
    cases = [r for r in rows if r["method"] == "unexplained"]
    require(len(cases) == 193, "Changed unexplained set")
    samples = {k: [x for x in cases if (x["factor"] or "absent") == k] for k in ("same", "changed", "absent")}
    samples.update(all=cases, later=[x for x in cases if x["mature"] and x["slot"]])
    top = sorted(Counter(x["day"] for x in cases).items(), key=lambda x: (-x[1], x[0]))[:10]
    return dict(proof=pin(packet), groups=packet["classes"], dates=len(packet["dates"]),
                clusters=top, cases={k: profile(v) for k, v in samples.items()},
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False, input_changes=0)


def report(base, *, save=False, progress=False):
    data = inspect(base, progress)
    result = summary(data)
    require(result["proof"] == RESULT, "Changed paired evidence")
    if save:
        persist(base / AREA / "review", data)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
