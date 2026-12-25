"""Verify recorded Defensive plan clocks and historical target alignment. Offline and order-free."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
import re

import exchange_calendars as xcals
import numpy as np
import pandas as pd

from deepstock.data.store import ROOT, DataQualityError, DataStore, complete_panel, digest
from deepstock.defensive import frozen_defensive_config, require_frozen_config
from deepstock.research.portfolio.book import month_end_rows
from deepstock.strategies.us.backtest import _month_end_dates, _target_for_date, validate_prices
from deepstock.strategy_governance import POLICY_EFFECTIVE_DATE
from scripts.report_defensive_attribution import DEFAULT, PINS, verify


FIRST = "2026-08-31"
LAST = "2026-12-24"
ID = "adaptive_defensive_etf"
OBS = ROOT / "artifacts/paper/defensive-etf"
RECORDS_HASH = "814d4d19c60866c1578804e0c00685d038c5f90cbe3c904d3f2173d3f7cd91d6"
PLANS_HASH = "b10a8d6bca5c61a95dbd71da5f8c577d1ca7a48fefe5c11c2729cda32d38172c"


def require(ok, message):
    if not ok:
        raise DataQualityError(message)


def fingerprint(data, newline=True):
    body = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return sha256((body + ("\n" if newline else "")).encode()).hexdigest()


def instant(text):
    value = datetime.fromisoformat(text)
    require(value.utcoffset() is not None, "Expected an absolute clock")
    return value


def logged_plans(text):
    """The scheduler log mixes indented JSON with other command output and repeated attempts."""
    decoder = json.JSONDecoder()
    for start in re.finditer(r"(?m)^\{", text):
        try:
            doc, _ = decoder.raw_decode(text, start.start())
        except json.JSONDecodeError:
            continue
        if (isinstance(doc, dict) and doc.get("mode") == "paper" and doc.get("strategy") == ID
                and doc.get("plan_id") and FIRST <= doc.get("data_date", "") <= LAST):
            yield doc


def original_plans(rows, attempts):
    """Only an exact plan logged before the append can account for a recorded observation."""
    selected = []
    dates = [r["data_date"] for r in rows]
    require(dates == sorted(set(dates)) and len({r["plan_id"] for r in rows}) == len(rows),
            "Repeated or out-of-order observations")
    by_id = {}
    for plan in attempts:
        by_id.setdefault(plan["plan_id"], []).append(plan)
    for row in rows:
        matches = [p for p in by_id.get(row["plan_id"], ())
                   if instant(p["generated_at_utc"]) < instant(row["recorded_at_utc"])]
        require(len(matches) == 1, "Missing or ambiguous original plan")
        plan, = matches
        require(all(plan[k] == row[k] for k in ("strategy", "status", "kill_switch", "data_date", "target_weights"))
                and row["strategy"] == ID and row["status"] == "ready_for_review"
                and row["kill_switch"] is False and plan["mode"] == "paper", "Wrong observation content")
        config_key = require_frozen_config(plan["config"])
        require(plan.get("config_hash", config_key) == config_key, "Configuration mismatch")
        payload = {k: plan[k] for k in ("config", "strategy", "mode", "data_date", "target_weights")}
        require(fingerprint(payload, newline=False)[:16] == row["plan_id"], "Changed plan identity")
        selected.append(plan)
    return selected


def price_panel(reference, store, *, original=None):
    """Verify the raw and cleaned version named in the original plan, ignoring the mutable alias."""
    manifest = store.resolve(reference["version"])
    require(all(reference[k] == manifest[k] for k in ("node", "source_name", "raw_sha256", "clean_sha256"))
            and manifest["id"] == reference["version"] and manifest["node"] == "quant-computer"
            and manifest["preview_allowed"] is False and manifest["source_name"] == "defensive_etf_prices.csv"
            and manifest["origin"] == "derived_provider_export", "Unmatched historical export")
    store.verified_path(manifest, "raw")
    raw = pd.read_csv(store.verified_path(manifest), usecols=["date", "symbol", "adjusted_close"],
                      parse_dates=["date"])
    original_frame = raw.pivot(index="date", columns="symbol", values="adjusted_close").sort_index()
    config = frozen_defensive_config()
    require(set(original_frame.columns) == set(config.symbols), "Mismatched ETF universe")
    frame = validate_prices(complete_panel(original_frame), config)
    if original:
        require(instant(manifest["imported_at_utc"]) <= instant(original["generated_at_utc"])
                and str(frame.index[-1].date()) == original["data_date"], "Unsupported original input clock")
        excluded = len(original_frame) - len(frame)
        expected = [{"reason": "common_inception", "excluded_sessions": excluded,
                     "start": str(frame.index[0])}] if excluded else []
        require(original.get("input_exclusions", []) == expected, "Inconsistent input exclusions")
    return frame


def at_endpoint(frame, day):
    """Reproduce only the recorded endpoint. No new return path or trade is calculated."""
    prefix = frame.loc[:day]
    require(not prefix.empty and prefix.index[-1] == day and _month_end_dates(prefix.index)[-1] == day,
            "Missing historical endpoint")
    returns = prefix.pct_change(fill_method=None).fillna(0.0)
    return _target_for_date(prefix, returns, day, frozen_defensive_config())


def gaps(sessions, observed):
    """A gap is a maximal run of scheduled exchange closes without an observation."""
    require(set(observed) <= set(sessions), "Unknown observation date")
    groups = []
    current = None
    for day in sessions:
        if day in observed:
            current = None
            continue
        if current is None:
            current = {"from": str(day.date()), "sessions": 0}
            groups.append(current)
        current["through"] = str(day.date())
        current["sessions"] += 1
    return groups


def scheduled_month_ends(cal, sessions):
    """Use one extra scheduled session, without reading or assuming its price."""
    require(len(sessions) > 0 and sessions.is_unique and sessions.is_monotonic_increasing
            and sessions[-1] < cal.last_session, "Missing or unordered exchange calendar")
    require(cal.sessions_in_range(sessions[0], sessions[-1]).equals(sessions), "Missing exchange session")
    extended = sessions.append(pd.DatetimeIndex([cal.next_session(sessions[-1])]))
    return sessions[month_end_rows(extended)]


def compare(rows, plans, frame, targets, cal, store):
    config = frozen_defensive_config()
    sessions = cal.sessions_in_range(FIRST, LAST)
    observed = {pd.Timestamp(r["data_date"]) for r in rows}
    absent = gaps(sessions, observed)
    due = scheduled_month_ends(cal, sessions)
    calendar_check = {"scheduled": list(due.strftime("%Y-%m-%d")),
                      "missing": list(due.difference(pd.DatetimeIndex(list(observed))).strftime("%Y-%m-%d")),
                      "on_time_linked": [], "on_time_unlinked": [], "late_or_early": []}
    cols = list(config.symbols)
    require(len(observed) == len(rows) and targets.index.equals(frame.index)
            and set(targets.columns) == set(cols), "Missing or duplicated comparison rows")
    clocks, different, sizes = [], [], []
    counts = Counter()
    for row, plan in zip(rows, plans, strict=True):
        day = pd.Timestamp(row["data_date"])
        following = cal.next_session(day)
        month_end = day in due
        require(month_end == (day.month != following.month), "Disagreement on scheduled month-end")
        generated, recorded = instant(plan["generated_at_utc"]), instant(row["recorded_at_utc"])
        on_time = cal.session_close(day) < generated < recorded < cal.session_open(following)
        if not on_time:
            clocks.append(row["data_date"])
        require(set(row["target_weights"]) == set(cols), "Missing exposure")
        saved = pd.Series(row["target_weights"], dtype=float).loc[cols]
        require(np.isfinite(saved).all() and saved.min() >= 0
                and saved.loc[list(config.risk_assets)].max() <= config.max_position_weight + 1e-10,
                "Invalid recorded allocation")
        verify(saved.sum(), 1., "weight sum")
        verify(saved, at_endpoint(frame, day).loc[cols], "later archive truncated to observation")
        sources = plan.get("data_versions", [])
        require(len(sources) <= 1, "Ambiguous plan versions")
        if sources:
            prior = price_panel(sources[0], store, original=plan)
            verify(saved, at_endpoint(prior, day).loc[cols], "original export endpoint")
            counts["linked_original_exports"] += 1
            counts["linked_and_in_window"] += int(on_time)
        else:
            counts["unversioned"] += 1
        counts["month_ends"] += int(month_end)
        counts["in_window"] += int(on_time)
        require(np.isfinite(targets.loc[day, cols]).all(), "Missing historical target")
        distance = 0.5 * float((saved - targets.loc[day, cols]).abs().sum())
        require(np.isfinite(distance), "Incomplete historical target")
        if month_end:
            category = "late_or_early" if not on_time else "on_time_linked" if sources else "on_time_unlinked"
            calendar_check[category].append(row["data_date"])
        if sources and on_time and distance <= 1e-10:
            counts["linked_in_window_matching"] += 1
            counts["matching_before_export_endpoint"] += int(day < frame.index[-1])
        if distance > 1e-10:
            different.append(row["data_date"])
            sizes.append(distance)
            counts["different_at_month_end"] += int(month_end)
            counts["different_with_linked_export"] += int(bool(sources))
            counts["different_in_window"] += int(on_time)
    return {"sessions": len(sessions), "recorded": len(rows), "absent": len(sessions) - len(rows),
            "gaps": absent, "outside_window": clocks, "dates_different": different,
            "min_half_l1": min(sizes, default=0.), "max_half_l1": max(sizes, default=0.),
            "calendar_check": calendar_check, **counts, "diagnostic_only": True,
            "governance_changed": False, "orders_authorized": False}


def audit(folder=OBS, root=DEFAULT):
    require(POLICY_EFFECTIVE_DATE.isoformat() == FIRST, "Different effective policy")
    rows = [json.loads(line) for line in (folder / "observations.jsonl").read_bytes().splitlines() if line]
    rows = [r for r in rows if FIRST <= r["data_date"] <= LAST]
    require(fingerprint(rows) == RECORDS_HASH, "Changed observations")
    logs = (folder / "scheduler.log").read_bytes().decode("utf-8", errors="replace")
    plans = original_plans(rows, logged_plans(logs))
    require(fingerprint(plans) == PLANS_HASH, "Changed original scheduler outputs")
    files = {Path(path).name: root / path for path in PINS}
    for name in ("adaptive-defensive-snapshot.json", "target_weights.csv", "defensive_etf_prices.csv"):
        path = files[name]
        require(digest(path) == PINS[path.relative_to(root).as_posix()], "Changed comparison evidence")
    snap = json.loads(files["adaptive-defensive-snapshot.json"].read_bytes())
    require(snap["shadow_sessions"] == len(rows) and snap["data_date"] == LAST, "Observation count changed")
    source, = snap["data_versions"]
    store = DataStore()
    frame = price_panel(source, store)
    require(str(frame.index[-1].date()) == LAST, "Wrong historical cutoff")
    targets = pd.read_csv(files["target_weights.csv"], index_col="date", parse_dates=["date"])
    cal = xcals.get_calendar("XNYS", start=FIRST, end=pd.Timestamp(LAST) + timedelta(days=14))
    return compare(rows, plans, frame, targets, cal, store)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--observations", type=Path, default=OBS)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    args = parser.parse_args()
    print(json.dumps(audit(args.observations, args.root), allow_nan=False, sort_keys=True))
