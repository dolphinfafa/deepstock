"""Full development verification of the detached C1 indicators. No prices or results in the output."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_monthly_indicator_replay import (
    CALENDAR, COPIES, DAILY, DEFAULT, FLAGS, FLOATS, GUARDS, PROOF as LOCAL, ROOT, WINDOWS, compare,
    listing_bounds, load, normalize_session, persist, pin, pinned_sessions, replay, require, select, source_for,
)
from scripts.report_cn_opening_checks import calendar_slots


PROOF = "bc95b3123ae2ff2209b34f7d043c06630dd247b4e99ab94d83b29fef48fa2c5e"
PREVIOUS = dict(expected=6313226, quoted=5977679, confirmed_halt=306632, unexplained_absence=28915,
                withheld_opens=2990, halt_quote_conflict=2011, unknown_halt_timing=101, delayed_open=878,
                outside_limits=395, invalid_basic=15)
SOURCES = [CALENDAR, COPIES, LOCAL]


def check_totals(old, revised, changed):
    require(all(old[k] == n for k, n in PREVIOUS.items()), "Different original coverage")
    require(old["withheld_opens"] == old["halt_quote_conflict"]+old["unknown_halt_timing"]+old["delayed_open"],
            "Inconsistent opening blocks")
    reference = old.copy()
    reference["invalid_basic"] = 0
    require(reference == revised and changed == {"float_mcap": 233, "total_mcap": 15, "turnover": 15},
            "Another coverage count or normalized field changed")


def untouched(day, data, symbols, active):
    """Outside all windows, the second normalization consumes reversed rows and a separate collection."""
    original, first = normalize_session(day, symbols, active, data)
    revised, second = normalize_session(day, symbols, active, {k: data[k][::-1] for k in DAILY})
    require(first == second and not first["invalid_basic"], "Unplanned change or indicator")
    compare(original, revised, 0, ())
    return first


def verify_clock(symbols, day, scheduled):
    hits = [(sym, w.issue) for sym in symbols if (w := source_for(sym, day)) is not None]
    require(len(hits) <= 1 and hits == scheduled, "Extra or omitted application")


def summary(values):
    old, revised, changed, actions = Counter(), Counter(), Counter(), Counter()
    for item in values:
        old.update(item["old"])
        revised.update(item["new"])
        changed.update(item["fields"])
        actions[item["role"]] += 1
    check_totals(old, revised, changed)
    return dict(sessions=len(values), original=old, proposed=revised, fields=changed, cases=actions)


def inspect(base, *, copies=None, progress=False):
    docs = load(base / ROOT / "indicator-copies", COPIES) if copies is None else copies
    require(pin(docs) == COPIES and all(docs[k] == v for k, v in GUARDS.items()), "Changed source hypotheses")
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    slots = calendar_slots(days)
    symbols = [r["ts_code"] for r in names]
    starts, stops = listing_bounds(names, days)
    require(len(days) == 2674 and len(symbols) == len(set(symbols)) == 3086
            and {w.symbol for w in WINDOWS} <= set(symbols), "Different development history")
    jobs = select(docs["records"], days)
    queue = {d: (s, r) for (s, d), r in jobs.items()}
    require(len(queue) == len(jobs) == 285, "Duplicate validation day")
    results, local = [], []
    for i, day in enumerate(days):
        sym, row = queue.get(day, (None, None))
        verify_clock(symbols, day, [(sym, row["issue"])] if row else [])
        data = {k: read(day, k) for k in DAILY}
        active = (starts <= i) & (i < stops)
        if sym is not None:
            record = replay(sym, day, data, symbols, active, row)
            local.append(record)
            old, new = record["old"], record["new"]
            role, fields = record["status"], record["fields"]
        else:
            old = new = dict(untouched(day, data, symbols, active))
            role, fields = "outside", []
        results.append(dict(day=day, slot=slots.get(i), role=role, old=old, new=new, fields=fields))
        if progress and (i < 2 or (i+1) % 250 == 0):
            print("Days", i+1, flush=True)
    previous = dict(host="server", inputs=[COPIES, CALENDAR],
                    records=sorted(local, key=lambda v: (v["symbol"], v["day"])), **GUARDS)
    require(pin(previous) == LOCAL, "Original 285-day replay changed")
    summary(results)
    return dict(host="server", inputs=SOURCES, fields=list(FLOATS+FLAGS), records=results, **GUARDS)


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed development-wide verification")
    if save:
        require(persist(base / ROOT / "indicator-all", doc) == PROOF, "Incomplete full review")
    return dict(proof=PROOF, counts=summary(doc["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
