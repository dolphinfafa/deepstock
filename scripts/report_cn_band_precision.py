"""Independent arithmetic check on both limit endpoints. Original quote and risk flags are immutable."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal
from functools import lru_cache
import json
from pathlib import Path

from deepstock.data.cn_panel import DAILY
from deepstock.research.portfolio.adapters.cn import _join, exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_activity_plan import ACTIVITY, CONTROL, read_plan
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_first_listings import ISSUES
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_opening_checks import calendar_slots, reviewed_notices
from scripts.report_cn_panel_admission import listing_bounds
from scripts.report_cn_statement_evidence import require

PAIRS = (("pct10", 110, 90), ("pct5", 105, 95), ("call", 120, 80), ("day", 144, 64))
ORDINARY = {"pct10", "pct5"}
TIES = {"size10", "size5"}
EDGES = {"lower", "upper"}


@lru_cache(maxsize=50000, typed=True)
def as_fen(raw):
    if raw is None:
        return 0
    require(type(raw) in (int, float), "Unexpected price type")
    d = Decimal(str(raw)) * 100
    require(d.is_finite(), "Non-finite price")
    if d <= 0:
        return 0
    return int(d) if d == int(d) else -1


def rounded(ref, pct):
    return (ref * pct + 50) // 100


@lru_cache(maxsize=60000)
def compare(ref, up, down):
    """Return the direct comparison as high/low. Do not convert a match into a legal classification."""
    if ref <= 0:
        return ("missing_reference" if not ref else "sub_fen_reference"), None
    if (up, down) == (10000000, 1):
        return "wide_pair", None
    matches = [(name, (up, down)) for name, h, l in PAIRS if (up, down) == (rounded(ref, h), rounded(ref, l))]
    for p in (10, 5):
        delta = rounded(ref, p)
        if (ref * p) % 100 == 50 and (up, down) == (ref + delta, ref - delta):
            direct = rounded(ref, 100 + p), rounded(ref, 100 - p)
            require(direct == (up, down + 1), "Unexpected half-fen relationship")
            matches.append(("size" + str(p), direct))
    if len(matches) == 1:
        return matches[0]
    return ("ambiguous" if matches else "unexplained"), None


def location(value, up, down):
    if value > up:
        return "above"
    if value < down:
        return "below"
    if value == up:
        return "upper"
    if value == down:
        return "lower"
    return "inside"


def examination(bar, limits):
    value, ref = as_fen(bar["open"]), as_fen(bar.get("pre_close"))
    up, down = as_fen(limits["up_limit"]), as_fen(limits["down_limit"])
    require(value > 0 and up and down, "Invalid opening or limit endpoints")
    if min(up, down) < 0:
        raw_up = Decimal(str(limits["up_limit"]))
        raw_down = Decimal(str(limits["down_limit"]))
        require(raw_up > raw_down > 0, "Inverted sub-fen endpoints")
        return "sub_fen_observation", location(Decimal(value) / 100, raw_up, raw_down), None
    require(up > down, "Inverted limits")
    method, endpoints = compare(ref, up, down)
    original = location(value, up, down)
    alternate = location(value, *endpoints) if endpoints else None
    return method, original, alternate


def note(summary, method, observed, compared):
    summary["count"] += 1
    summary[method] += 1
    if observed in EDGES:
        summary["on_" + observed] += 1
    if observed in ("above", "below"):
        summary[observed] += 1
    if method in TIES:
        summary["half_fen"] += 1
        summary["edge_agreement" if observed == compared else "edge_changed"] += 1
        if observed != compared:
            require((observed, compared) in {("inside", "lower"), ("lower", "below")}, "Unexpected edge shift")
            summary[observed + "_to_" + compared] += 1


def inspect(source, plan):
    _, days, names, read = pinned_sessions(source)
    starts, ends = listing_bounds(names, days)
    slots = calendar_slots(days)
    mapping = {n["ts_code"]: (n["list_date"], (date.fromisoformat(n["list_date"]) +
               timedelta(days=365)).strftime("%Y%m%d"), int(starts[j]), int(ends[j])) for j, n in enumerate(names)}
    known = set(mapping)
    observations = {(r["day"], r["symbol"]): r for r in plan["rows"] if r["kind"] != "control"}
    summary = defaultdict(Counter)
    evidence = []
    exceptions, notice = set(), reviewed_notices()
    for i, day in enumerate(days):
        slot = slots.get(i)
        data = {key: read(day, key) if key in {"daily", "stk_limit"} else [] for key in DAILY}
        audit = Counter()
        table, _ = _join(day, data, known, audit)
        require(not audit["obsolete_code"], "Unexpected historical code")
        limits = table["stk_limit"]
        for code, bar in sorted(table["daily"].items()):
            if code not in mapping:
                continue
            start, anniversary, first, last = mapping[code]
            require(first <= i < last and code in limits, "Unexpected quote or missing limits")
            symbol = exchange_symbol(code, day)
            method, actual, checked = examination(bar, limits[code])
            out = actual in ("above", "below")
            target = observations.pop((day, symbol), None)
            require(out == bool(target and target["band"]), "Different outside-band keys")
            listing, mature = day == start, day >= anniversary
            if out and not listing:
                exceptions.add((symbol, day))
            labels = ["all", "listing" if listing else "after_listing"]
            if mature:
                labels.append("mature")
            if slot:
                labels.append(slot)
                if mature:
                    labels.append("mature_" + slot)
            if out:
                labels.append("outside")
            if target and target["kind"] != "quoted_regular":
                labels.extend(["withheld", target["kind"]])
            for group in labels:
                note(summary[group], method, actual, checked)
            if method not in ORDINARY or out:
                evidence.append([day, symbol, method, actual, checked, slot, listing, mature,
                                 target["kind"] if target else None])
    require(not observations and exceptions == set(notice), "Unexpected residuals in known exceptions")
    expected = dict(all=5977679, listing=1426, month_end=251801, first_session=251946, sessions_2_to_5=1007961,
                    withheld=2990, outside=395)
    require(all(summary[k]["count"] == v for k, v in expected.items()), "Changed calendar controls")
    return summary, evidence


def report(base, *, save=False):
    summary, evidence = inspect(base / DEFAULT.name, read_plan(base / ACTIVITY.name))
    packet = dict(base=SESSION_SHA, plan=CONTROL, records=evidence,
                  strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)
    if save:
        persist(base / ISSUES / "bands", packet)
    changed = [r for r in evidence if r[2] in TIES and r[3] != r[4]]
    by_year = Counter(r[0][:4] for r in changed)
    by_window = Counter(r[5] or "other" for r in changed)
    return dict(summary=summary, record_count=len(evidence), checks=pin(packet), edge_years=by_year,
                edge_slots=by_window, edge_symbols=len({r[1] for r in changed}),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
