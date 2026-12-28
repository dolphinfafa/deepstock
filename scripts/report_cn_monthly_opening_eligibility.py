"""Locate C1 opening exceptions relative to frozen cutoffs. Coverage only, no securities selected."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from scripts.report_cn_monthly_halt_overlay import PROOF as HALT_TIMES, ROOT as HALT_ARCHIVE
from scripts.report_cn_monthly_halt_register import axis as calendar, identity, keyed, schedule
from scripts.report_cn_monthly_listing_edges import (
    ABSENT, ACTIVITY, CONTROL, DAILY, DAILY_PIN, DEFAULT, GUARDS, HALTS, LABELS, LISTINGS, OFF, QUOTES,
    ROOT, WIDE, WITHHELD, listing_bounds, load, masks, normalize_session, persist, pin, pinned_sessions,
    read_plan, require,
)
from scripts.report_cn_monthly_opening_classes import PROOF as CLASSES
from scripts.report_cn_opening_checks import POLICY, POLICY_SHA, text_sha256


PROOF = "ff4809544eecdd920f0e77c2e2319cc7d2c6c2d16bab76154d1b21b66c03713d"
SOURCES = [CONTROL, DAILY_PIN, POLICY_SHA, LISTINGS, WIDE, CLASSES, HALT_TIMES]
DISPUTED = ("halt_quote_conflict", "unknown_halt_timing")


def reason(age, status, verified):
    """No rank, eligibility decision or use of a following price."""
    require(age in ("future_listing", "young", "mature") and (age == "future_listing") == (status == OFF)
            and (not verified or status == ABSENT), "Inconsistent lifetime or publication")
    if age != "mature":
        return age
    if status in HALTS:
        return "halted"
    if status == ABSENT:
        return "listing_gap" if verified else "unknown_gap"
    require(status in QUOTES, "Unknown session state")
    return "mature_quoted"


def time_evidence(item, old, basis):
    if item["kind"] not in DISPUTED:
        require(old is None, "Extraneous timing evidence")
        return None
    require(old and old["opening_withheld"] and old["kind"] == item["kind"] and old["slot"] == item["slot"]
            and not old["historical_delivery_verified"], "Missing or reclassified timing block")
    summary = old["observations"]
    require(bool(summary) == bool(basis), "Different calendar window")
    if not basis:
        return dict(source=pin(old))
    require(all(summary[k] == value for k, value in basis.items()) and summary["band"] == item["band"],
            "Changed disputed observation")
    return dict(source=pin(old), bounded=bool(old["periods"]), grid=summary["grid"],
                daily_agree=summary["daily_equal"], minute_daily=summary["minute_daily"],
                robust=bool(summary["primary"]["robust"]), alternatives=len(old["alternative"]))


def source_day(status, flags, raw):
    quoted = status in QUOTES
    require(raw["quote"] == quoted and raw["open"] == (quoted and not bool(flags & WITHHELD))
            and raw["volume"] == quoted and raw["halt"] == (status in HALTS),
            "Different use of a missing or delayed session")
    return dict(state=LABELS[status], **raw)


def liquidity(fields, j):
    def available(k):
        return bool(np.isfinite(fields[k][j]) and fields[k][j] > 0)
    return dict(quote=available("close"), open=available("open"), volume=available("volume"),
                limit=bool(fields["limit_known"][j]), halt=bool(fields["suspended"][j]))

def track(base, days, names, states, flags, requests, totals, *, progress=False):
    _, stamps, source, read = pinned_sessions(base / DEFAULT.name)
    require(days == stamps and names == [r["ts_code"] for r in source], "Changed historical membership")
    starts, stops = listing_bounds(source, days)
    collected = {}
    for count, (i, columns) in enumerate(sorted(requests.items()), 1):
        day = days[i]
        fields, stats = normalize_session(day, names, (starts <= i) & (i < stops), {k: read(day, k) for k in DAILY})
        require(totals[i]["day"] == day and totals[i]["old"] == stats, "Changed development day")
        for j in columns:
            collected[i, j] = source_day(int(states[i, j]), int(flags[i, j]), liquidity(fields, j))
        if progress and count % 200 == 0:
            print("Source days", count, flush=True)
    return collected


def uses(days, states, j, views, calendar_row, row, evidence):
    i, offset = row["session"], calendar_row["offset"]
    cut = i-offset
    status = int(states[cut, j])
    stamp = evidence[cut]["dated"].get(calendar_row["issuer"])
    require((status == ABSENT) == (calendar_row["issuer"] in evidence[cut]["dated"])
            and (not stamp or stamp["published"] < days[cut] and stamp["effective"] <= days[cut]),
            "Changed cutoff disclosure")
    role = reason(calendar_row["age"], status, bool(stamp))
    current, previous, at_cutoff = views[i, j], views[i-1, j], views[cut, j]
    require(days[cut] == evidence[cut]["day"] == calendar_row["cutoff"] and current["quote"]
            and current["limit"] != row["band"] and current["open"] == (row["kind"] == "quoted_regular")
            and (not offset or days[cut] < days[i]), "Wrong cutoff or opening condition")
    return dict(reason=role, at_cutoff=at_cutoff, prior=previous, date=current,
                publication=stamp["published"] if stamp else None, cutoff=days[cut], offset=offset,
                cutoff_age=calendar_row["age"], previous_session=days[i-1])


def pending(doc, fixed, states, days, index):
    rows = []
    for d, sym in doc["unresolved"]:
        i, j = days.index(d), index[sym]
        entry = fixed.get(d)
        known = doc["records"][i+1]["dated"][sym]
        require(states[i, j] == ABSENT and doc["records"][i]["dated"][sym] is None
                and known["published"] == known["effective"] == d, "Same-day case changed")
        before = None
        if entry:
            cut, offset, n = entry
            require(i == n and offset == 4 and states[i-1, j] in HALTS, "Different fourth session")
            before = dict(cutoff=cut, offset=offset, original=LABELS[states[i-offset, j]],
                          previous=LABELS[states[i-1, j]])
        rows.append(dict(symbol=sym, day=d, earlier=before))
    require(len(rows) == 5 and sum(bool(r["earlier"]) for r in rows) == 2, "Changed pending cohort")
    return rows


def inspect(base, *, bands=None, progress=False):
    require(text_sha256(POLICY) == POLICY_SHA and json.loads(POLICY.read_bytes())["universe"]["listed_calendar_days"]
            == 365, "Different minimum age")
    dates = load(base / ROOT / "listing-events", LISTINGS)
    totals = load(base / ROOT / "indicator-all", WIDE)
    limits = load(base / ROOT / "opening-classes", CLASSES) if bands is None else bands
    require(pin(limits) == CLASSES, "Different band review")
    classes = keyed(limits["records"])
    timing = keyed(load(base / HALT_ARCHIVE / "overlay", HALT_TIMES)["records"])
    original = read_plan(base / ACTIVITY.name)
    days, symbols, states, flags, _ = masks(base)
    fixed = calendar(days)
    names = [s[0] for s in symbols]
    idx = {s: j for j, s in enumerate(names)}
    _, days2, master, _ = pinned_sessions(base / DEFAULT.name)
    require(days == days2 and len(days) == len(dates["records"]) == len(totals["records"]), "Changed calendar")
    starts, stops = listing_bounds(master, days)
    bounds = {s: (int(starts[j]), int(stops[j]), symbols[j][1]) for s, j in idx.items()}
    planned = keyed([r for r in original["rows"] if r["kind"] != "control"])
    blocked = {(int(i), int(j)) for i, j in zip(*np.where((flags & WITHHELD) != 0), strict=True)}
    require(len(planned) == 3290 and len(blocked) == 2990 and len(timing) == 2112 and len(classes) == 395,
            "Different opening totals")
    requests, values = defaultdict(set), []
    for key, item in planned.items():
        sym, day = key
        i, j = item["session"], idx[identity(sym, day)]
        quote = classes.pop(key, None)
        clock = timing.pop(key, None)
        require(days[i] == day and item["first"] == (day == symbols[j][1])
                and item["band"] == bool(quote) and (not quote or quote["source"] == pin(item))
                and ((i, j) in blocked or quote)
                and ((i, j) in blocked) == (item["kind"] != "quoted_regular"), "Unmatched exception")
        blocked.discard((i, j))
        context = schedule(item, fixed, bounds) if day in fixed else None
        observation = time_evidence(item, clock, context)
        if context:
            for k in (i, i-1, i-context["offset"]):
                requests[k].add(j)
        values.append((item, j, context, observation, quote))
    require(not blocked and not classes and not timing, "Some reference rows were lost")
    observed = track(base, days, names, states, flags, requests, totals["records"], progress=progress)
    data = []
    for item, j, context, observation, quote in values:
        use = uses(days, states, j, observed, context, item, dates["records"]) if context else None
        data.append(dict(symbol=item["symbol"], day=item["day"], slot=item["slot"], kind=item["kind"],
                         timing=item["kind"] != "quoted_regular", band=bool(quote), first=item["first"],
                         original=pin(item), price=pin(quote) if quote else None,
                         time=observation, window=use))
    return dict(host="server", inputs=SOURCES, sessions=len(requests), points=len(observed), records=data,
                pending=pending(dates, fixed, states, days, idx), **GUARDS)


def counts(data):
    def profile(rows):
        return dict(total=len(rows), timing=sum(r["timing"] for r in rows),
                    band=sum(r["band"] for r in rows), both=sum(r["band"] and r["timing"] for r in rows),
                    reasons=Counter(r["window"]["reason"] for r in rows if r["window"]))
    return {slot: profile([r for r in data["records"] if r["slot"] == slot])
            for slot in ("month_end", "first_session", "sessions_2_to_5", "other")}


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Different original restrictions")
    if save:
        require(persist(base / ROOT / "opening-uses", data) == PROOF, "Unverified opening comparison")
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
