"""Trace immature histories, invalid basic records and daily rate objections. No panel writes."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

import numpy as np

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_share_exercise import ADDITIONS, CODE, LISTING, REFRESH, report as exercise
from scripts.report_cn_turnover_alignment import REGISTER as VOLUME
from scripts.report_cn_turnover_controls import REGISTER as PAIRS
from scripts.report_cn_turnover_notices import REGISTER as NOTICES
from scripts.report_cn_turnover_precision import STORE
from scripts.report_cn_turnover_suspensions import SAFETY
from scripts.report_cn_turnover_windows import (
    AREA, BASIC, DEFAULT, LABELS, OFF, POSITIVE, RATE, REGISTER, ZERO, calendar, pin, require,
)

CLOSING = "759913164b4fc8e9db6b2b09953f73fb66fc623e8dfb03ea26e792045bd27b0c"
EXERCISE = "96f3345a47c63816c6fc6850533b44d6ca22c0c58ed706051297e1e43958231d"
ANNOUNCEMENTS = "dca52a1d0ab83927ef1ef75b3670bc5a3707479372e53475d35a5c3d7b3e8aa3"
REPEATS = {"002563.SZ": "restriction", "002862.SZ": "decimal"}
RATE_ONLY = {("20140529", "600109.SH"), ("20141027", "600023.SH"),
             ("20141225", "002241.SZ"), ("20190520", "601828.SH")}


def quoted(state):
    return state in (POSITIVE, ZERO, BASIC)


def immature(days, cuts, states, master, listing, end, missing):
    """Count listed sessions irrespective of trading. Right-censor at the last registered cutoff."""
    require(listing in days and end in days and len(days) == len(states), "Invalid listing date")
    left, stop = days.index(listing), days.index(end)
    age = (date.fromisoformat(end) - date.fromisoformat(listing)).days
    start = stop - 249
    count = stop - left + 1
    require(stop in cuts and 0 <= start < left <= stop and age >= 365 and missing == 250 - count
            and states[left] == POSITIVE and all(v == OFF for v in states[start:left])
            and all(v > OFF for v in states[left:stop + 1]), "Wrong listing or insufficient session count")
    later = next((t for t in cuts if t > stop and t >= left + 249 and states[t] != OFF), None)
    if later is not None:
        require(all(v > OFF for v in states[left:later + 1]), "Discontinuous new listing")
    threshold = days[left + 249] if left + 249 < len(days) else None
    return dict(issuer=master, day=end, listed=listing, calendar_days=age, sessions=count, pre_listing=missing,
                quoted=quoted(int(states[stop])), earliest_session=threshold,
                next_cutoff=days[later] if later is not None else None,
                next_state=LABELS[states[later]] if later is not None else None,
                days_to_session=left + 249 - stop)


def listing_review(days, axis, states, selected, cuts):
    index = {r[0]: (j, r[1]) for j, r in enumerate(axis)}
    out = []
    for width, end, code, state, counts, _ in selected:
        if not counts.get("outside"):
            continue
        j, start = index[code]
        require(width == 250 and state == states[days.index(end), j], "Wrong history or anchor")
        out.append(immature(days, cuts, states[:, j], code, start, end, counts["outside"]))
    require(len(out) == len({v["issuer"] for v in out}) == 299 and sum(v["pre_listing"] for v in out) == 1034,
            "Different number of initial dates")
    return out, dict(n=len(out), slots=sum(r["pre_listing"] for r in out), quoted=sum(r["quoted"] for r in out),
                     gap=Counter(str(r["pre_listing"]) for r in out),
                     ages=[f(r["calendar_days"] for r in out) for f in (min, max)],
                     pending=sum(r["next_cutoff"] is None for r in out),
                     session_outside=sum(r["earliest_session"] is None for r in out),
                     later=Counter(r["next_state"] or "censored" for r in out),
                     immediate=sum(r["next_cutoff"] is not None and
                                   cuts.index(days.index(r["next_cutoff"])) == cuts.index(days.index(r["day"])) + 1
                                   for r in out))


def check_exercise(record, comparison):
    d, c, status, flags = record
    require(c == CODE and LISTING <= d < REFRESH and status == BASIC and flags == 0
            and (comparison["day"], comparison["code"], comparison["group"], comparison["label"]) ==
            (d, c, "case", "invalid") and all(comparison[k] for k in (
                "price", "shares", "first_fits4", "same_rate", "quantity_only", "value", "float_value")),
            "Different share exercise controls")
    return d


def share_review(days, packet, paired, verification):
    require(verification["inputs_sha256"] == EXERCISE and verification["document_set"] == ANNOUNCEMENTS
            and verification["turnover_matches"] == {"reported_float": 15, "old_denominator": 0,
                                                     "subtract_lock": 0}, "Changed share clocks")
    sessions = [check_exercise(r, paired[r[0], r[1]]) for r in packet["exceptions"] if r[2] == BASIC]
    require(sessions == [d for d in days if LISTING <= d < REFRESH] and len(sessions) == 15,
            "Incomplete issuer interval")
    samples = []
    for width, end, code, state, counts, _ in packet["records"]:
        if not counts.get("invalid_basic"):
            continue
        span = [d for d in sessions if 0 <= days.index(end) - days.index(d) < width]
        require(code == CODE and counts["invalid_basic"] == len(span) and (end in span) == (state == BASIC),
                "Wrong exercise exposure")
        samples.append(dict(width=width, day=end, on_cutoff=end in span, dates=span, issuer=code))
    return samples, [dict(width=r["width"], day=r["day"], coincident=r["on_cutoff"], slots=len(r["dates"]))
                     for r in samples]


def classify_rate(day, code, notices, closing):
    """Membership is fixed from the earlier notices, volume and closing controls."""
    key = (day, code)
    ballots = [code in REPEATS, key in closing, key in RATE_ONLY]
    require(sum(ballots) == 1, "Missing or overlapping daily rate evidence")
    if code in REPEATS:
        require(key in notices, "Missing publication date")
        return REPEATS[code], notices[key]
    if key in closing:
        row = closing[key]
        require(row["side"] == "case" and row["day"] == day and row["code"] == code, "Wrong closing evidence")
        other = row["secondary"]
        return "closing", ("unique" if other["unique"] else "shared") if other["own"] else "outside"
    return "earlier", "unresolved"


def occurrences(row, dates, positions):
    code, end, width = row["issuer"], row["stop"], row["width"]
    require(width in (20, 250), "Unknown history length")
    items = []
    for event in row["events"]:
        d, c = event["day"], event["code"]
        age = positions[end] - positions[d]
        require(exchange_symbol(code, d) == c and 0 <= age < width and age == event["age"]
                and event["remaining"] == width - age and (d, c) in dates, "Wrong dated activity")
        entry = dates[d, c]
        items.append([d, c, entry["kind"], entry["basis"]])
    require(items and len(items) == len({v[0] for v in items}), "Duplicate daily use")
    return dict(issuer=code, day=end, width=width, items=items, at_cutoff=any(r[0] == end for r in items))


def exposure(rows, dates, width):
    own = [r for r in rows if r["width"] == width]
    covered = Counter((d, c) for r in own for d, c, *_ in r["items"])
    result = {}
    for name in sorted({entry["kind"] for entry in dates.values()}):
        sample = [v for v in dates.values() if v["kind"] == name]
        group = [r for r in own if any(e[2] == name for e in r["items"])]
        items = [e for r in group for e in r["items"] if e[2] == name]
        result[name] = dict(events=len(sample), basis=Counter(v["basis"] for v in sample),
                            used=len({(r[0], r[1]) for r in items}), exposures=len(items),
                            windows=len(group), multiple=sum(sum(e[2] == name for e in r["items"]) > 1 for r in group),
                            at_cutoff=sum(any(e[2] == name and e[0] == r["day"] for e in r["items"]) for r in group),
                            usage=Counter(e[3] for e in items))
    return dict(windows=len(own), occasions=sum(covered.values()), distinct=len(covered), max_reuse=max(covered.values()),
                not_used=len(dates) - len(covered), at_cutoff=sum(r["at_cutoff"] for r in own),
                multiple=sum(len(r["items"]) > 1 for r in own), types=result)


def rate_review(days, packet, paired, notices, volume, precision):
    terms = {(d, c): kind for d, c, _, kind in notices["dates"]}
    closing = {(v["day"], v["code"]): v for v in precision["records"] if v["side"] == "case"}
    events = {}
    for day, code, status, flags in packet["exceptions"]:
        if not flags & RATE:
            continue
        current = exchange_symbol(code, day)
        pair = paired[day, current]
        require(status == POSITIVE and not pair["first_fits4"] and pair["label"] in {"rate", "both"}
                and pair["group"] == "case", "Wrong daily control")
        kind, basis = classify_rate(day, current, terms, closing)
        events[day, current] = dict(day=day, code=current, kind=kind, basis=basis)
    require(Counter(v["kind"] for v in events.values()) == {"restriction": 219, "decimal": 38, "closing": 23,
                                                            "earlier": 4} and len(closing) == 23, "Rate sample changed")
    reference = {(width, end, issuer): flags["rate"] for width, end, issuer, _, _, flags in packet["records"]
                 if flags.get("rate")}
    positions = {d: i for i, d in enumerate(days)}
    uses = [occurrences(r, events, positions) for r in volume["windows"]]
    require(len(reference) == len(uses) == 185 and
            {(r["width"], r["day"], r["issuer"]): len(r["items"]) for r in uses} == reference,
            "Different monthly failures")
    return list(events.values()), uses, {str(width): exposure(uses, events, width) for width in (20, 250)}


def inspect(base):
    days, axis, states, _, packet = masks(base)
    cuts = calendar(days, axis, states)[0].tolist()
    dates, initial = listing_review(days, axis, states, packet["records"], cuts)
    root = base / AREA
    paired = {(r["day"], r["code"]): r for r in load(root / "pairs", PAIRS)["records"] if r["group"] == "case"}
    require(len(paired) == 367, "Conflicting comparisons")
    verification = exercise(base / DEFAULT.name, base / ADDITIONS.name)
    share, conflict = share_review(days, packet, paired, verification)
    events, uses, rates = rate_review(days, packet, paired, load(root / "notices", NOTICES),
                                    load(root / "neighbors", VOLUME), load(base / STORE / "precision", CLOSING))
    return dict(sources=[REGISTER, PAIRS, NOTICES, VOLUME, CLOSING, EXERCISE, ANNOUNCEMENTS],
                listing=dates, exercise=share, events=events, uses=uses,
                summary=dict(listing=initial, invalid=conflict, rates=rates), **SAFETY)


def report(base, *, save=False):
    result = inspect(base)
    if save:
        require(persist(base / AREA / "remaining", result) == pin(result), "Different historical windows")
    return dict(proof=pin(result), **result["summary"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
