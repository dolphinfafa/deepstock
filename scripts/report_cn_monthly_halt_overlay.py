"""Join development interruption timing observations in a retrospective support table."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_monthly_halt_candidates import DISAGREE, rounded
from scripts.report_cn_monthly_halt_edge_times import (
    ALT, BASE, BOOK, OTHER, PRIOR, PROOF as EXTRA, REGISTER, ROOT, SAFETY, WIDTHS, clock, keyed, load,
    observations, persist, pin, received, require,
)


PROOF = "96f9194bcbd3b88a30c64a04612905e9a1e3cb1a0a25cc1711e3826848dcdd31"
FIELDS = ("verified", "issuer", "band", "age", "offset", "cutoff", "grid", "first_listing", "daily_equal",
          "minute_daily", "second_daily", "alternate_primary", "alternate_secondary", "missing")


def minutes(values):
    return [dict(start=a, end=b, start_seconds=False, end_seconds=False) for a, b in values]


def validate(periods):
    require(rounded(periods) and all(a["end"] <= b["start"] for a, b in zip(periods, periods[1:])),
            "Empty or overlapping periods")
    require(all(type(v["start_seconds"]) is type(v["end_seconds"]) is bool for v in periods),
            "Missing clock precision")
    return periods


def overlay(row, extra):
    k = row["symbol"], row["day"]
    monthly = row["slot"] in WIDTHS
    before = row["candidate_seconds"]
    kind = row["category"]
    require(row["opening_withheld"] and row["historical_delivery_verified"] is False and
            bool(extra) == (monthly and not before), "Wrong original or repeated correction")
    if before:
        dated = row["evidence"]["notice"]
        selected = validate(dated or minutes(before))
        require(rounded(selected) == before, "Changed prior clock")
        return kind, selected
    if not extra:
        return kind, []
    require(extra["prior"] == pin(row) and k == (extra["symbol"], extra["day"]) and
            row["slot"] == extra["slot"] and extra["opening_withheld"], "Different supplemental record")
    candidate = extra["periods"]
    if candidate:
        require(k not in DISAGREE and kind not in ("period_conflict", "memo_conflict", "open_end") and
                extra["assessment"] in ("signed_copy", "dated_body", "public_review"), "Cannot replace disputed time")
        return extra["assessment"], validate(candidate)
    return extra["assessment"], []


def location(periods):
    if not periods:
        return "unknown"
    v = periods[0]
    if v["start"] == 34200:
        return "exact_open" if v["start_seconds"] else "opening_minute"
    return "opening_seconds" if v["start"] < 34260 else "later"


def detail(periods, old, primary, secondary, extra):
    a = clock(periods, primary, old["first"])
    b = clock(periods, secondary, old["second"])
    require(a is not None and (a["positive"] or (b and b["positive"])) and
            old["verified"] == (old["grid"] == "exact"), "No usable activity or wrong grid")
    if extra:
        require(extra["old"] == pin(old) and extra["primary"] == a and extra["alternate"] == b,
                "Inconsistent supplemental comparison")
    return dict({k: old[k] for k in FIELDS}, primary=a, alternate=b, register=pin(old))


def alternatives(r, old, a, b):
    """Retain every conflicting observation without choosing a preferred schedule."""
    if (r["symbol"], r["day"]) not in DISAGREE:
        return {}
    result = {}
    for name in ("parsed", "calendar", "notice"):
        values = r["evidence"][name]
        if values:
            intervals = validate(values if name == "notice" else minutes(values))
            result[name] = dict(periods=intervals, primary=clock(intervals, a, old["first"]),
                                alternate=clock(intervals, b, old["second"]))
    require(len(result) >= 2, "Lost disputed times")
    return result


def inspect(base, addon=None):
    prior = load(base / ROOT / "candidates", PRIOR)
    plus = addon if addon is not None else load(base / ROOT / "edge-times", EXTRA)
    require(pin(plus) == EXTRA and prior["scope"] == "retrospective", "Changed sources or intended use")
    src = keyed(prior["records"])
    more = keyed(plus["records"])
    book = keyed(load(base / BOOK / "dates", REGISTER)["records"])
    initial = received(base)
    first = observations(initial)
    second = observations(load(base / ALT.name / "checks", OTHER[3]))
    require(len(src) == 2112 and len(more) == 65 and len(book) == 307 and
            more.keys() < book.keys() < src.keys() and book.keys() <= first.keys(), "Wrong development table")
    rows = []
    for k, row in src.items():
        linked = book.get(k)
        addition = more.get(k)
        state, periods = overlay(row, addition)
        require(bool(linked) == (row["slot"] in WIDTHS), "Missing monthly check")
        measure, options = None, {}
        if linked:
            require(all(linked[f] == row[f] for f in ("slot", "issuer", "age", "band", "grid", "kind")) and
                    linked["main"], "Wrong calendar role")
            measure = detail(periods, linked, first[k], second.get(k), addition)
            options = alternatives(row, linked, first[k], second.get(k))
        rows.append(dict(symbol=k[0], day=k[1], issuer=row["issuer"], slot=row["slot"], kind=row["kind"],
                         original=pin(row), evidence=row["evidence"], prior=row["category"],
                         supplement=pin(addition) if addition else None, basis=state, periods=periods,
                         alternative=options, location=location(periods), observations=measure,
                         opening_withheld=True, historical_delivery_verified=False))
    return dict(host="server", scope="retrospective", unit=prior["unit"], records=rows,
                inputs=[PRIOR, EXTRA, REGISTER, pin(initial), OTHER[3]], **SAFETY)


def stats(rows, key):
    sources = [r["observations"][key] for r in rows if r["observations"][key] is not None]
    recorded = [v for v in sources if v["positive"]]
    marks = [t for v in recorded for t in v["interior"]]
    return dict(sources=len(sources), active=len(recorded), interior=sum(bool(v["interior"]) for v in recorded),
                robust=sum(v["robust"] for v in recorded), labels=len(marks),
                start=sum(v["after_full"] for v in marks), end=sum(v["before_full"] for v in marks),
                positive_seconds=sum(t["seconds_supported"] and t["end_free"] > 0 for t in marks),
                exact_start=sum(any(p["literal_start"] for p in v["points"]) for v in recorded),
                exact_end=sum(any(p["literal_end"] for p in v["points"]) for v in recorded),
                kinds=Counter(v["kind"] for v in marks))


def profile(rows):
    eligible = [r for r in rows if r["periods"]]
    data = [r["observations"] for r in eligible]
    return dict(total=len(rows), bounded=len(eligible), spans=sum(len(v["periods"]) for v in eligible),
                positions=Counter(v["location"] for v in rows), sources=Counter(v["basis"] for v in eligible),
                verified=sum(v["verified"] for v in data), daily=sum(v["daily_equal"] for v in data),
                grids=Counter(v["grid"] for v in data), alt_daily=sum(v["alternate_primary"] is True and
                v["alternate_secondary"] is True for v in data), primary=stats(eligible, "primary"),
                alternate=stats(eligible, "alternate"))


def counts(rows):
    monthly = [v for v in rows if v["observations"]]
    bounded = [v for v in rows if v["periods"]]
    return dict(all=dict(total=len(rows), bounded=len(bounded), positions=Counter(v["location"] for v in rows),
                         sources=Counter(v["basis"] for v in rows), withheld=sum(v["opening_withheld"] for v in rows)),
                monthly=profile(monthly), edges=profile([v for v in monthly if v["slot"] in WIDTHS[:2]]),
                mature=profile([v for v in monthly if v["observations"]["age"] == "mature"]),
                exact=profile([v for v in monthly if v["observations"]["verified"]]),
                **{k: profile([v for v in monthly if v["slot"] == k]) for k in WIDTHS})


def lookup(doc, symbol, day):
    require(doc["scope"] == "retrospective" and pin(doc) == PROOF, "Unverified diagnostic table")
    rows = [r for r in doc["records"] if (r["symbol"], r["day"]) == (symbol, day)]
    require(len(rows) <= 1 and all(r["opening_withheld"] for r in rows), "Invalid observation")
    return dict(scope=doc["scope"], unit=doc["unit"],
                record=rows[0] if rows else None, **SAFETY)


def report(base=BASE, *, save=False, symbol=None, day=None):
    if symbol is not None or day is not None:
        require(symbol and day and not save, "Use a symbol and day without saving")
        return lookup(load(base / ROOT / "overlay", PROOF), symbol, day)
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed retrospective evidence")
    if save:
        persist(base / ROOT / "overlay", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--symbol")
    cli.add_argument("--day")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
