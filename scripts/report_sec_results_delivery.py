"""Separate live results-header availability from the archive allowance and from full filing arrival."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.data.disclosure_store import DEFAULT_ROOT, parse_utc
from deepstock.strategies.us.sec_events import sessions
from deepstock.strategies.us.sec_events.taxonomy import classify_items, trigger_items
from scripts.report_sec_pilot_delivery import FLOOR, describe, first_cut, pin, require, verified

EVIDENCE = "8bb28db30728197782524d8f4ee936849097da59a7a5288104732caaeb448d4f"
RESULTS = "results_of_operations"
LIMITS = (60, 300, 900, 1800)


def margin(seconds):
    if seconds <= 0:
        return "miss"
    for bound in LIMITS:
        if seconds <= bound:
            return "through_" + str(bound)
    return "above_1800"


def clocks(row):
    public, first, details, ready = [parse_utc(row[k]) for k in ("public", "first", "details", "ready")]
    require(row["reason"] == "included" and ready == max(public, first, details)
            and row["lag"] == (max(first, details) - public).total_seconds() / 60,
            "Unexpected timing or deferred filing")
    days = [first_cut(t) for t in (public, ready, public + FLOOR)]
    require([d.isoformat() for d in days] == [row[k] for k in ("public_day", "session", "historical")],
            "Different filing decision days")
    original, actual, policy = map(sessions.decision_cutoff, days)
    elapsed = (ready - public).total_seconds()
    before, remaining, observed = [(target - stamp).total_seconds() for target, stamp in
                                   ((original, public), (original, ready), (actual, ready))]
    require(before > 0 and observed > 0 and (remaining <= 0) == (original < actual)
            and (before <= 1800) == (original < policy) and abs(before - elapsed - remaining) < 1e-6,
            "Unverified cutoff interval")
    miss = "none" if remaining > 0 else "discovery" if first >= original else "header"
    return dict(delay=elapsed, discovery=(first - public).total_seconds(), header=(details - first).total_seconds(),
                public_seconds=before, remaining=remaining, observed=observed,
                missed=miss, earlier=actual < policy, later=actual > policy,
                days_to_cut=(days[0] - ready.astimezone(sessions.NEW_YORK).date()).days,
                same_morning=days[0] == public.astimezone(sessions.NEW_YORK).date())


def classify(row, header, links):
    items = header["items"]
    kind = classify_items(items)
    triggers = ",".join(trigger_items(items))
    require(kind and header["form"] == row["form"] and header["replay_status"] == "complete"
            and (row["source"] == "stored") == bool(links) and row["issuer_links"] == len(links)
            and all(v == (kind, triggers) for v in links), "Stored item list or event priority differs")
    timed = clocks(row) if row["reason"] == "included" else {}
    return dict(kind=kind, mentions="2.02" in items, exhibits="9.01" in items, form=row["form"],
                source=row["source"], session=row["session"], reason=row["reason"], links=len(links), **timed)


def summarize(group, days):
    dates = Counter(r["session"] for r in group)
    require(set(dates) <= set(days) and all(r["reason"] == "included" for r in group), "Outside pilot")
    slowest = max((r["delay"] for r in group), default=None)
    return dict(n=len(group), links=sum(r["links"] for r in group), sessions=len(dates),
                counts=[dates[d] for d in days], forms=Counter(r["form"] for r in group),
                heading=sum(r["exhibits"] for r in group), amended=sum(r["form"] == "8-K/A" for r in group),
                delay=describe([r["delay"] for r in group]), misses=Counter(r["missed"] for r in group),
                discovery=describe([r["discovery"] for r in group]),
                header=describe([r["header"] for r in group]),
                slowest=[{k: r[k] for k in ("delay", "discovery", "header", "remaining", "session")}
                         for r in group if r["delay"] == slowest],
                original=Counter(margin(r["public_seconds"]) for r in group),
                available=Counter(margin(r["remaining"]) for r in group),
                exact_boundary=Counter(str(int(r["remaining"])) for r in group if r["remaining"] in (0, *LIMITS)),
                receipt_dates=Counter(str(r["days_to_cut"]) for r in group),
                same_morning=sum(r["same_morning"] for r in group),
                first_margin=min((r["remaining"] for r in group), default=None),
                assigned_margin=min((r["observed"] for r in group), default=None),
                earlier=sum(r["earlier"] for r in group), later=sum(r["later"] for r in group))


def compare(rows, days):
    kept = [r for r in rows if r["reason"] == "included"]
    live = [r for r in kept if r["source"] == "stored"]
    results = [r for r in live if r["kind"] == RESULTS]
    mentions = [r for r in live if r["mentions"]]
    replay = [r for r in kept if r["source"] == "replayed"]
    require(all(v in mentions for v in results), "Missing results item")
    series = dict(stored=live, mentions=mentions, results=results, original=[r for r in results if r["form"] == "8-K"],
                  amendments=[r for r in results if r["form"] == "8-K/A"],
                  morning=[r for r in results if r["same_morning"]], replay=replay,
                  replay_results=[r for r in replay if r["kind"] == RESULTS],
                  replay_mentions=[r for r in replay if r["mentions"]])
    groups = {k: summarize(v, days) for k, v in series.items()}
    by_type = {k: summarize([r for r in live if r["kind"] == k], days) for k in sorted({r["kind"] for r in live})}
    require(by_type.get(RESULTS, summarize([], days)) == groups["results"]
            and sum(v["n"] for v in by_type.values()) == len(live), "Different counts by item")
    return dict(groups=groups, kinds=by_type, priority=Counter(r["kind"] for r in mentions),
                replay_priority=Counter(r["kind"] for r in replay if r["mentions"]),
                excluded=Counter("_".join([r["source"], r["reason"]]) for r in rows if r["reason"] != "included"),
                excluded_results=Counter("_".join([r["source"], r["reason"]]) for r in rows
                                         if r["reason"] != "included" and r["kind"] == RESULTS),
                excluded_mentions=Counter("_".join([r["source"], r["reason"]]) for r in rows
                                          if r["reason"] != "included" and r["mentions"]))


def report(root=DEFAULT_ROOT, *, progress=False):
    original, days, cases, headers, events = verified(root, progress=progress)
    rows = {p: classify(v, headers[p], events.get(p, [])) for p, v in sorted(cases.items())}
    require(pin(rows) == EVIDENCE, "Changed classification or measured intervals")
    result = compare(list(rows.values()), days)
    ref = result["groups"]["stored"]
    require(len(rows) == 1428 and len(days) == 14 and ref["n"] == 1260 and ref["links"] <= 1427
            and result["groups"]["replay"]["n"] == 14 and ref["earlier"] == 64 and ref["later"] == 0
            and ref["misses"] == {"none": 1258, "discovery": 2}
            and original["original"]["lag_minutes"] == original["extended"]["lag_minutes"] == 30,
            "Changed closed live sample")
    return dict(days=days, evidence=pin(rows), original=original["evidence"], **result, changes=0,
                header_only=True, evaluations=0, outcomes_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True, allow_nan=False))
