"""Available seconds at the original SEC cutoff. Public bounds cannot establish subscription or receipt time."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events import sessions
from scripts.report_sec_information_timing import lower_bound
from scripts.report_sec_periodic_coverage import timing
from scripts.report_sec_release_window import (
    LAG, OUTPUT, REGISTER, comparison, observations, pin, read_tables, require,
)

EPS = {120, 129, 186, 188}
RESULT = "5ded15cebece90d0919b23758e1330e5c787d35483f6067e4c3fcf9dec953adf"


def seconds(value):
    require(value.microseconds == 0, "Unexpected fractional-second clock")
    return int(value.total_seconds())


def span(deadline, start, end=None, fixed=None):
    """Return [x,x] or (low,high] in seconds. The last source instant is excluded."""
    require(start.tzinfo and deadline.tzinfo and start < deadline and (fixed is None or fixed < deadline),
            "Missed the strict cutoff")
    if end is None:
        bound = seconds(deadline - start)
        return [bound, bound]
    require(end == start + timedelta(minutes=1) and end <= deadline, "Unresolved publication minute")
    earlier = start if fixed is None else max(fixed, start)
    later = end if fixed is None else max(fixed, end)
    return [seconds(deadline - later), seconds(deadline - earlier)]


def source_order(sec, report, first, stop):
    latest = max(sec, report)
    if stop <= latest:
        return "sec_equal_periodic" if sec == report else "sec" if sec > report else "periodic"
    return "distribution" if first > latest else "overlap"


def assessment(row, event):
    i = int(row["index"])
    require(row["accession"] == event["accession"] and str(i) == event["index"]
            and LAG == timedelta(minutes=30), "Changed accession or allowance")
    day = date.fromisoformat(event["session"])
    cutoff = sessions.decision_cutoff(day)
    accepted = datetime.fromisoformat(event["results_accepted_utc"])
    public = sessions.sec_public_at(accepted, "8-K")
    original = max(public, accepted + LAG)
    clocks = comparison(row, accepted, day)
    require(sessions.assign_session(original)[0] == day and accepted.utcoffset() == timedelta(0)
            and sessions.is_xnys_session(day), "Different original decision")
    checked = dict(i=i, accession=event["accession"], source=pin(row), day=day.isoformat(),
                   screen="no_match", filed=None, possible=False, eps=i in EPS, timed=bool(clocks["bounds"]),
                   sec=span(cutoff, original), deferred=public > accepted + LAG, periodic=None,
                   release=None, own=None, joint=None, latest=None, decision=clocks["decision"])
    if event["form"]:
        current = datetime.fromisoformat(event["accepted_utc"])
        filed = date.fromisoformat(event["filed"])
        category = timing(current, filed, day, accepted)[0]
        possible = lower_bound(current, filed) <= day
        require(possible == category.endswith("_possible"), "Inconsistent filing screen")
        checked.update(screen=category, possible=possible, filed=event["filed"])
        if possible:
            periodic = current + LAG
            checked["periodic"] = span(cutoff, periodic)
    if not checked["timed"]:
        return checked
    first = datetime.fromisoformat(clocks["begin"]) + LAG
    stop = datetime.fromisoformat(clocks["stop_exclusive"]) + LAG
    effective = date.fromisoformat(clocks["bounds"][0])
    require(clocks["bounds"] == [effective.isoformat()] * 2 and effective <= day
            and sessions.assign_session(first)[0] == sessions.assign_session(stop - timedelta(microseconds=1))[0]
            == effective, "Unverified minute or later source day")
    checked["release"] = span(cutoff, first, stop)
    checked["own"] = span(sessions.decision_cutoff(effective), first, stop)
    if checked["possible"]:
        checked["joint"] = span(cutoff, first, stop, max(original, periodic))
        checked["latest"] = source_order(original, periodic, first, stop)
        require(checked["joint"] == [min(checked[k][j] for k in ("sec", "periodic", "release")) for j in (0, 1)],
                "Joint window violates a source bound")
    return checked


def packet():
    _, records = read_tables()
    public, _ = observations()
    rows = [assessment(public[i], event) for i, event in enumerate(records)]
    require([r["i"] for r in rows] == list(range(200))
            and sum(r["timed"] for r in rows) == 190 and sum(r["possible"] for r in rows) == 40
            and sum(r["filed"] is not None for r in rows) == 183
            and [r["i"] for r in rows if r["possible"] and not r["timed"]] == [30, 85]
            and all(r["possible"] and r["timed"] for r in rows if r["eps"]), "Changed clock population")
    return dict(records=rows, source=REGISTER, holdout_locked=True, strategy_input_approved=False,
                historical_delivery_verified=False, timing_adjustments=0, trials_run=0)


def check_existing(output, rows):
    original = json.loads((output / "release-window" / (REGISTER + ".json")).read_bytes())
    require(pin(original) == REGISTER and original["holdout_locked"] and not original["strategy_input_approved"]
            and not original["trials_run"] and not original["historical_delivery_verified"], "Changed original archive")
    for a, b in zip(original["records"], rows, strict=True):
        label = "no_match" if not b["filed"] else "possible" if b["possible"] else "late"
        require((a["index"], a["accession"], a["source"], a["date"], a["decision"], a["timed"], a["candidate"]) ==
                (b["i"], b["accession"], b["source"], b["day"], b["decision"], b["timed"], label),
                "Different public comparison")


def middle(x):
    ordered = sorted(x)
    return [ordered[(len(x) - 1) // 2], ordered[len(x) // 2]]


def measure(rows, key):
    values = {r["i"]: r[key] for r in rows if r[key] is not None}
    if not values:
        return None
    low, high = zip(*values.values())
    return dict(count=len(values), smallest=[min(low), min(high)], central=[middle(low), middle(high)],
                guaranteed_within=sum(b <= 1800 for a, b in values.values()),
                straddle=sum(a < 1800 < b for a, b in values.values()),
                shortest_upper=[i for i, v in values.items() if v[1] == min(high)])


def summary(data):
    rows = data["records"]
    groups = dict(all=rows, possible=[r for r in rows if r["possible"]], eps=[r for r in rows if r["eps"]])
    stats = {}
    for label, selected in groups.items():
        stats[label] = {k: measure(selected, k) for k in ("sec", "periodic", "release", "own", "joint")}
        stats[label].update(screen=Counter(r["screen"] for r in selected),
                            latest=Counter(r["latest"] or "unmeasured" for r in selected),
                            deferred=sum(r["deferred"] for r in selected))
    return dict(proof=pin(data), groups=stats, short=[[r["i"], r["joint"], r["latest"]] for r in rows
                if r["joint"] and (r["eps"] or r["joint"][0] <= 1800)],
                changed=[[r["i"], r["release"], r["own"]] for r in rows if r["decision"] == "earlier"],
                historical_delivery_verified=False, strategy_input_approved=False,
                holdout_locked=True, trials_run=0, timing_adjustments=0)


def report(output=None, *, save=False):
    data = packet()
    result = summary(data)
    require(result["proof"] == RESULT, "Different cutoff review")
    if output is not None:
        check_existing(output, data["records"])
    if save:
        require(output is not None, "Require retained original files before saving")
        dest = output / "cutoff-margins" / (RESULT + ".json")
        if not dest.exists():
            write_json(dest, data)
        require(json.loads(dest.read_bytes()) == data, "Changed saved timing review")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archived", action="store_true")
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(OUTPUT if args.archived else None, save=args.save), sort_keys=True))
