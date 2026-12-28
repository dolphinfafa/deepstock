"""Check observable session states on both sides of each development listing interruption."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.report_cn_activity_plan import ACTIVITY, CONTROL, read_plan
from scripts.report_cn_monthly_indicator_development import DAILY, listing_bounds, normalize_session, pinned_sessions
from scripts.report_cn_monthly_listing_events import (
    CALENDAR, DAILY_PIN, DEFAULT, FOLDER, GUARDS, PROOF as LISTINGS, PUBLIC, ROOT, WIDE, calendar_slots,
    load, masks, open_register, persist, pin, require, verified_absences,
)
from scripts.report_cn_turnover_windows import (
    ABSENT, BASIC, HALT, HALT_CONFLICT, LABELS, OFF, POSITIVE, QUOTE_CONFLICT, WITHHELD, ZERO,
)


PROOF = "442983df8f4c923de3bf4ab404dc1452759479d47ae2b3bae48983fe31dd9274"
SOURCES = [LISTINGS, WIDE, CALENDAR, PUBLIC, DAILY_PIN, CONTROL]
QUOTES = (POSITIVE, ZERO, BASIC, QUOTE_CONFLICT)
HALTS = (HALT, HALT_CONFLICT)


def positions(days, states, start, stop, kind):
    begin, end = bisect_left(days, start), bisect_left(days, stop)
    size = len(days)
    require(size == len(states) and begin+1 < end and (begin == 0 or days[begin] == start)
            and np.all(states[begin:end] == ABSENT), "Broken listing interval")
    if begin:
        require(states[begin-1] == HALT, "Unexpected pre-suspension state")
    marks = dict(before=begin-1 if begin else None, first=begin, second=begin+1, final=end-1,
                 ending=None, next=None, quoted=None)
    if kind == "coverage_limit":
        require(end == size and stop > days[-1], "Truncated listing interval")
        return marks
    require(end < size and days[end] == stop, "Non-session ending")
    marks.update(ending=end, next=end+1 if end+1 < size else None)
    if kind == "delisting":
        require(np.all(states[end:] == OFF), "Activity following direct delisting")
        return marks
    require(kind in ("resumption", "delisting_trading"), "Unexpected ending")
    for i in range(end, size):
        if states[i] in QUOTES:
            marks["quoted"] = i
            break
        require(states[i] in HALTS, "First quote crosses a listing boundary")
    require(marks["quoted"] is not None, "Unresolved first quote")
    return marks


def compare_state(status, flags, original, obs, notice):
    quoted, halted = status in QUOTES, status in HALTS
    timing = bool(flags & WITHHELD)
    band = bool(original and original.get("band"))
    require(status in range(len(LABELS)) and (quoted or not (timing or band)) and
            obs["quote"] == quoted and obs["open"] == (quoted and not timing)
            and obs["limit"] == (quoted and not band) and obs["halt"] == halted
            and obs["rate"] == (quoted and status != BASIC or halted)
            and obs["zero"] == (halted or status == ZERO), "Different quote, limit, halt or activity")
    require((notice is None or status == ABSENT) and
            (timing or band) == bool(original and original["kind"] != "control")
            and (not original or timing == (original["kind"] not in ("quoted_regular", "control"))),
            "Opening or listing status changed")
    return dict(state=LABELS[status], withheld=timing, band=band, notice=notice, **obs)


def observation(fields, j):
    def finite(k):
        return bool(np.isfinite(fields[k][j]))
    return dict(quote=finite("close"), open=finite("open"), limit=bool(fields["limit_known"][j]),
                halt=bool(fields["suspended"][j]), rate=finite("turnover"), zero=bool(fields["turnover"][j] == 0))


def verify_publication(first, second, prior, support):
    require(first["state"] == second["state"] == LABELS[ABSENT] and second["notice"]
            and second["notice"] < second["day"] and first["day"] < second["day"],
            "Missing second-session evidence")
    if first["notice"] is None:
        require(prior == first["day"] == second["notice"] and support, "Different same-day publication")
        return "same_day"
    require(first["notice"] < first["day"], "Premature publication")
    return "earlier"


def check(base, *, progress=False):
    days, axis, states, flags, _ = masks(base)
    slots = calendar_slots(days)
    calendar = open_register(base / FOLDER / "review", CALENDAR)
    press = open_register(base / FOLDER / "review", PUBLIC)
    checked = verified_absences(days, axis, states, calendar, press)
    events = load(base / ROOT / "listing-events", LISTINGS)
    indicators = load(base / ROOT / "indicator-all", WIDE)
    disclosure, totals = events["records"], indicators["records"]
    require(len(disclosure) == len(totals) == len(days), "Missing session evidence")
    controls = read_plan(base / ACTIVITY.name)["rows"]
    control = {(r["symbol"], r["day"]): r for r in controls}
    _, dates, names, read = pinned_sessions(base / DEFAULT.name)
    symbols = [r["ts_code"] for r in names]
    index = {s: i for i, s in enumerate(symbols)}
    require(dates == days and symbols == [r[0] for r in axis] and len(control) == len(controls),
            "Different calendar or ambiguous control")
    starts, stops = listing_bounds(names, days)
    requests, records = defaultdict(set), []
    for row in calendar["coverage"]["intervals"]:
        n, sym, start, end, kind, size = row[:6]
        j = index[sym]
        marks = positions(days, states[:, j], start, end, kind)
        require(n == len(records) and size == marks["final"]-marks["first"]+1, "Unexpected spell")
        for i in marks.values():
            if i is not None:
                requests[i].add(j)
        records.append(dict(n=n, symbol=sym, start=start, end=end, kind=kind, marks=marks))

    collected = {}
    for m, (i, columns) in enumerate(sorted(requests.items()), 1):
        day = days[i]
        raw = {k: read(day, k) for k in DAILY}
        fields, counts = normalize_session(day, symbols, (starts <= i) & (i < stops), raw)
        cell = disclosure[i]
        require(day == cell["day"] == totals[i]["day"] and cell["coverage"] == pin(totals[i])
                and cell["slot"] == slots.get(i) and counts == totals[i]["old"], "Different daily replay")
        for j in columns:
            sym = symbols[j]
            row = cell["dated"].get(sym)
            require((sym in cell["dated"]) == ((i, j) in checked)
                    and (not row or row["symbol"] == sym and row["published"] < day
                         and row["effective"] <= day and row["kind"] == "start"), "Unverified absence")
            candidate = control.get((exchange_symbol(sym, day), day))
            info = compare_state(int(states[i, j]), int(flags[i, j]), candidate, observation(fields, j),
                                 row["published"] if row else None)
            collected[i, j] = dict(day=day, slot=slots.get(i, "other"), **info)
        if progress and (m < 3 or m % 100 == 0):
            print("Checked", m, flush=True)
    missing = []
    for row in records:
        j = index[row["symbol"]]
        marks = row.pop("marks")
        views = {k: collected[i, j] if i is not None else None for k, i in marks.items()}
        prior = checked[marks["first"], j]
        require(prior[0] == row["n"] and views["final"]["notice"], "Different sequence or last absence")
        row["known"] = verify_publication(views["first"], views["second"], prior[1], prior[3])
        if row["known"] == "same_day":
            missing.append([views["first"]["day"], row["symbol"]])
        row["observations"] = views
        row["delay"] = marks["quoted"]-marks["ending"] if marks["quoted"] is not None else None
    require(sorted(missing) == events["unresolved"] and len(records) == 74, "Changed unresolved starts")
    return dict(host="server", inputs=SOURCES, sessions=len(requests), edges=len(collected), records=records,
                pending=sorted(missing), **GUARDS)


def counts(data):
    out = {}
    for kind in ("resumption", "delisting_trading", "delisting", "coverage_limit"):
        group = [r for r in data["records"] if r["kind"] == kind]
        ends = [r["observations"]["ending"] for r in group if r["observations"]["ending"]]
        prices = [r["observations"]["quoted"] for r in group if r["observations"]["quoted"]]
        out[kind] = dict(count=len(group), current=Counter(r["state"] for r in ends),
                         first=len(prices), withheld=sum(r["withheld"] for r in prices),
                         outside=sum(r["band"] for r in prices), both=sum(r["band"] and r["withheld"] for r in prices),
                         delayed=sum(bool(r["delay"]) for r in group))
    return dict(groups=out, sessions=data["sessions"], edges=data["edges"],
                prior=Counter(r["known"] for r in data["records"]),
                before=sum(bool(r["observations"]["before"]) for r in data["records"]))


def report(base=DEFAULT.parent, *, save=False):
    doc = check(base)
    require(pin(doc) == PROOF, "Listing transition changed")
    if save:
        require(persist(base / ROOT / "listing-edges", doc) == PROOF, "Unverified listing transition")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
