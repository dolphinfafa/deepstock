"""Check monthly target stability on the original Defensive evidence without changing the daily observation."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import timedelta
import json
from pathlib import Path

import exchange_calendars as xcals
import numpy as np
import pandas as pd

from deepstock.data.store import DataStore, digest
from deepstock.defensive import frozen_defensive_config
from deepstock.strategy_governance import POLICY_EFFECTIVE_DATE
from scripts.report_defensive_observations import (
    DEFAULT, FIRST, LAST, OBS, PINS, PLANS_HASH, RECORDS_HASH, at_endpoint, fingerprint, instant,
    logged_plans, original_plans, price_panel, require, scheduled_month_ends, verify,
)

CHECKED = "f17c8c13002204bfef40c82e46123ff5b3b8c56116bf67bdb5875de70b32d853"
GUARDS = dict(diagnostic_only=True, governance_changed=False, orders_authorized=False,
              observations_written=0, returns_evaluated=False, new_targets_published=0)


def dated_schedule(cal, days):
    """A prefix may use the next scheduled session date. It cannot depend on the next observation."""
    dates = scheduled_month_ends(cal, days)
    expected = days[[cal.next_session(d).to_period("M") != d.to_period("M") for d in days]]
    require(expected.equals(dates) and len(dates) and dates[0] == days[0], "Need a scheduled initial month-end")
    return dates


def equivalent(a, b):
    return np.isclose(a, b, rtol=1e-10, atol=1e-10, equal_nan=False)


def shape(frame, days, symbols):
    require(frame.index.is_unique and frame.index.is_monotonic_increasing and frame.columns.is_unique
            and set(frame.columns) == set(symbols) and frame.index[-1] == days[-1]
            and frame.loc[days[0]:].index.equals(days), "No silent date or instrument substitution")
    result = frame.loc[:, symbols]
    require(np.isfinite(result.values).all() and (result.values > 0).all(), "Incomplete price evidence")
    return result


def target_matrix(frame, days, cal, endpoint=at_endpoint):
    due = dated_schedule(cal, days)
    require(frame.index[-1] == days[-1], "Truncate inputs at the comparison date")
    # Each allocation function sees only that month's historical prefix.
    computed = [endpoint(frame.loc[:d], d).loc[frame.columns] for d in due]
    pairs = pd.DataFrame(computed, index=due, columns=frame.columns)
    require(np.isfinite(pairs.values).all() and pairs.ge(0).all().all(), "Bad historical endpoint")
    verify(pairs.sum(axis=1), 1., "scheduled sum")
    return due, pairs.reindex(days).ffill()


def prefixes(frame, days, cal, endpoint=at_endpoint):
    """Rebuild every prefix rather than extracting the rows of a completed calculation."""
    scheduled, reference = target_matrix(frame, days, cal, endpoint)
    comparisons = 0
    decisions = 0
    for i, end in enumerate(days, 1):
        active = days[:i]
        present, carried = target_matrix(frame.loc[:end], active, cal, endpoint)
        require(present.equals(scheduled[scheduled <= end]) and carried.index.equals(active),
                "Appended sessions changed the calendar")
        verify(carried, reference.loc[:end], "calendar prefix")
        comparisons += len(carried)
        decisions += len(present)
    return scheduled, reference, dict(prefixes=len(days), carried_rows=comparisons, scheduled_rows=decisions)


def compare_versions(earlier, later, scheduled, original, reference):
    """Separate input changes from changes in a scheduled decision or its carried value."""
    require(earlier.index.equals(later.index) and earlier.columns.equals(later.columns)
            and original.index.equals(reference.index) and original.columns.equals(reference.columns)
            and scheduled.isin(original.index).all() and original.index[-1] == earlier.index[-1],
            "Noncomparable historical prefixes")
    changed = earlier.ne(later)
    material = ~equivalent(earlier, later)
    disagreement = ~equivalent(original, reference).all(axis=1)
    due = original.index.isin(scheduled)
    differences = int(disagreement[due].sum())
    return dict(changed_inputs=bool(changed.any().any()), changed_input_date_uses=int(changed.any(axis=1).sum()),
                price_differences_beyond_tolerance=bool(material.any()),
                compared_input_date_uses=len(earlier), compared_target_date_uses=len(original),
                changed_recent_inputs=bool(changed.loc[original.index[0]:].any().any()),
                scheduled_dates=len(scheduled), changed_scheduled=differences,
                changed_rows=int(disagreement.sum()), carried_different=bool(disagreement[-1]),
                any_decision_difference=bool(differences))


def frozen_inputs(folder, root):
    require(POLICY_EFFECTIVE_DATE.isoformat() == FIRST, "Changed observation policy")
    files = {Path(x).name: root / x for x in PINS}
    require(len(files) == len(PINS) and all(digest(root / x) == sha for x, sha in PINS.items()),
            "Different December 24 review evidence")
    rows = [json.loads(s) for s in (folder / "observations.jsonl").read_bytes().splitlines() if s]
    rows = [r for r in rows if FIRST <= r["data_date"] <= LAST]
    require(fingerprint(rows) == RECORDS_HASH and len(rows) == 48, "Earlier observations changed")
    logs = (folder / "scheduler.log").read_bytes().decode("utf-8", errors="replace")
    plans = original_plans(rows, logged_plans(logs))
    require(fingerprint(plans) == PLANS_HASH, "Earlier job outputs changed")
    snap = json.loads(files["adaptive-defensive-snapshot.json"].read_bytes())
    require(snap["shadow_sessions"] == len(rows) and snap["data_date"] == LAST, "Different original endpoint")
    stored = pd.read_csv(files["target_weights.csv"], index_col="date", parse_dates=["date"])
    source, = snap["data_versions"]
    return rows, plans, source, stored


def evidence(folder=OBS, root=DEFAULT):
    rows, plans, source, stored = frozen_inputs(folder, root)
    cal = xcals.get_calendar("XNYS", start=FIRST, end=pd.Timestamp(LAST)+timedelta(days=14))
    days = cal.sessions_in_range(FIRST, LAST)
    symbols = list(frozen_defensive_config().symbols)
    store = DataStore()
    frame = shape(price_panel(source, store), days, symbols)
    require(stored.index.equals(frame.index) and set(stored.columns) == set(symbols), "Different retained targets")
    dates, monthly, schedule = prefixes(frame, days, cal)
    retained = stored.loc[days, symbols]
    require(len(days) == 82 and len(dates) == 4, "Different exchange range")
    verify(monthly.iloc[:-1], retained.iloc[:-1], "earlier retained rows")
    verify(retained.iloc[-1], at_endpoint(frame, days[-1]).loc[symbols], "original final row")
    schedule["retained_before_endpoint"] = len(days)-1
    schedule["last_differs"] = bool(not equivalent(monthly.iloc[-1], retained.iloc[-1]).all())
    versions, findings = set(), []
    for row, plan in zip(rows, plans, strict=True):
        day = pd.Timestamp(row["data_date"])
        nxt = cal.next_session(day)
        in_window = (cal.session_close(day) < instant(plan["generated_at_utc"])
                     < instant(row["recorded_at_utc"]) < cal.session_open(nxt))
        saved = pd.Series(row["target_weights"]).loc[symbols]
        verify(saved, at_endpoint(frame, day).loc[symbols], "daily endpoint")
        sources = plan.get("data_versions", [])
        require(day in days and len(sources) <= 1, "Extra evidence or date")
        record = dict(due=day in dates, linked=bool(sources), on_time=in_window,
                      differs=bool(not equivalent(saved, monthly.loc[day]).all()),
                      prior_report_differs=bool(not equivalent(saved, retained.loc[day]).all()))
        if sources:
            version = sources[0]["version"]
            require(version not in versions, "Repeated source")
            versions.add(version)
            earlier = days[days <= day]
            original = shape(price_panel(sources[0], store, original=plan), earlier, symbols)
            verify(saved, at_endpoint(original, day).loc[symbols], "original daily endpoint")
            due, carried = target_matrix(original, earlier, cal)
            review = compare_versions(original, frame.loc[:day], due, carried, monthly.loc[:day])
            record.update(review)
            record["differs_same_export"] = bool(not equivalent(saved, carried.iloc[-1]).all())
            record["comparison_changed"] = record["differs_same_export"] != record["differs"]
        findings.append(record)
    counts = sum((Counter({k: int(v) for k, v in r.items()}) for r in findings), Counter())
    observations = {pd.Timestamp(r["data_date"]) for r in rows}
    require(len(observations) == len(rows) and counts["on_time"] == 46 and len(versions) == 28
            and counts["prior_report_differs"] == 21, "Earlier reconciliation changed")
    total = {k: counts[k] for k in sorted(set().union(*(r.keys() for r in findings)))}
    total.update(observed=len(rows), missing=len(days)-len(rows), due_absent=sum(d not in observations for d in dates),
                 linked_on_time_due=sum(r["linked"] and r["on_time"] and r["due"] for r in findings),
                 linked_and_differs=sum(r["linked"] and r["differs"] for r in findings),
                 due_and_differs=sum(r["due"] and r["differs"] for r in findings))
    return dict(calendar=schedule, counts=total, checks=fingerprint(findings), **GUARDS)


def report(folder=OBS, root=DEFAULT):
    result = evidence(folder, root)
    require(fingerprint(result) == CHECKED, "Different calendar or source comparisons")
    return dict(proof=CHECKED, **result)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=OBS)
    cli.add_argument("--root", type=Path, default=DEFAULT)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
