"""Verify endpoint and record diagnostics without any native inputs, market access or plan writer."""
from dataclasses import asdict
import json

import exchange_calendars as xcals
import numpy as np
import pandas as pd
import pytest

from deepstock.data.store import DataQualityError
from deepstock.defensive import frozen_defensive_config
from deepstock.strategies.us.backtest import _month_end_dates
from scripts.report_defensive_observations import (
    ID, at_endpoint, compare, fingerprint, gaps, instant, logged_plans, original_plans, price_panel,
)


def panel():
    cal = xcals.get_calendar("XNYS", start="2025-01-01", end="2027-01-07")
    index = cal.sessions_in_range("2025-01-02", "2026-12-24")
    frame = pd.DataFrame(100., index=index, columns=frozen_defensive_config().symbols)
    frame.loc["2026-11-02", "GLD"] = 150.
    return cal, frame


def observation(frame, date="2026-11-02", hour="22"):
    weights = at_endpoint(frame, pd.Timestamp(date))
    payload = {"config": asdict(frozen_defensive_config()), "strategy": ID, "mode": "paper",
               "data_date": date, "target_weights": dict(weights)}
    record = {"strategy": ID, "data_date": date, "target_weights": dict(weights),
              "status": "ready_for_review", "kill_switch": False, "plan_id": fingerprint(payload, False)[:16]}
    return (dict(record, recorded_at_utc=f"{date}T{hour}:10:11+00:00"),
            dict(payload, **record, generated_at_utc=f"{date}T{hour}:10:10+00:00"))


def test_only_the_unique_original_attempt_supplies_a_record():
    _, frame = panel()
    row, plan = observation(frame)
    later = dict(plan, generated_at_utc="2026-11-03T16:00:00+00:00")
    log = "job\n{bad\n" + json.dumps(plan, indent=2) + "\n" + json.dumps(later)
    result, = original_plans([row], logged_plans(log))
    assert result["plan_id"] == plan["plan_id"]
    for candidates in ([later], [plan, plan], [dict(plan, mode="live")],
                       [dict(plan, config_hash="bad")], [dict(plan, status="blocked")]):
        with pytest.raises(DataQualityError):
            original_plans([row], candidates)
    with pytest.raises(DataQualityError):
        original_plans([row, row], [plan])
    with pytest.raises(DataQualityError):
        original_plans([dict(row, plan_id="different")], [dict(plan, plan_id="different")])
    with pytest.raises(DataQualityError):
        instant("2026-11-02T22:00:00")


def test_completed_month_and_clipped_history_can_assign_different_targets():
    cal, frame = panel()
    day = pd.Timestamp("2026-11-02")
    assert day not in _month_end_dates(frame.index)
    assert day in _month_end_dates(frame.loc[:day].index)
    row, plan = observation(frame)
    assert row["target_weights"]["GLD"] == pytest.approx(.2)
    report = frame * 0.
    report["SHY"] = 1.
    info = compare([row], [plan], frame, report, cal, None)
    assert info["dates_different"] == ["2026-11-02"]
    assert info["different_at_month_end"] == 0 and info["in_window"] == 1
    assert info["min_half_l1"] == pytest.approx(.2)
    assert info["absent"] == info["sessions"] - 1
    assert not info["governance_changed"] and not info["orders_authorized"]
    with pytest.raises(DataQualityError):
        at_endpoint(frame, pd.Timestamp("2026-11-01"))
    report.loc[day, "SHY"] = np.nan
    with pytest.raises(DataQualityError):
        compare([row], [plan], frame, report, cal, None)


def test_monitored_session_respects_early_close_and_next_session_boundary():
    cal, frame = panel()
    row, plan = observation(frame, "2026-11-27", "19")
    report = frame * 0.
    report["SHY"] = 1.
    info = compare([row], [plan], frame, report, cal, None)
    assert info["outside_window"] == []
    late = dict(row, recorded_at_utc="2026-11-30T14:30:00+00:00")
    early = dict(plan, generated_at_utc="2026-11-27T18:00:00+00:00")
    for r, p in [(late, plan), (row, early)]:
        info = compare([r], [p], frame, report, cal, None)
        assert info["outside_window"] == ["2026-11-27"]


def test_gap_counts_use_sessions_and_do_not_bridge_weekends():
    cal, _ = panel()
    sessions = cal.sessions_in_range("2026-11-25", "2026-12-01")
    assert gaps(sessions, {sessions[0], sessions[-1]}) == [
        {"from": "2026-11-27", "through": "2026-11-30", "sessions": 2}]
    with pytest.raises(DataQualityError):
        gaps(sessions, {pd.Timestamp("2026-11-26")})


def test_export_checks_both_digests_and_its_original_timestamp(tmp_path):
    _, frame = panel()
    path = tmp_path / "prices.csv"
    frame = frame.loc[:"2026-11-02"]
    frame.rename_axis("date").reset_index().melt("date", var_name="symbol", value_name="adjusted_close").to_csv(
        path, index=False)
    ref = {"version": "x", "node": "quant-computer", "raw_sha256": "r", "clean_sha256": "c",
           "source_name": "defensive_etf_prices.csv"}
    _, plan = observation(frame)

    class Store:
        def resolve(self, key):
            return dict(ref, id=key, origin="derived_provider_export", preview_allowed=False,
                        imported_at_utc="2026-11-02T22:00:00+00:00")

        def verified_path(self, value, layer="clean"):
            return path

    assert price_panel(ref, Store(), original=plan).shape == frame.shape
    for field in ("clean_sha256", "raw_sha256", "source_name"):
        with pytest.raises(DataQualityError):
            price_panel(dict(ref, **{field: "other"}), Store(), original=plan)
    for modified in (dict(plan, generated_at_utc="2026-11-02T21:00:00+00:00"),
                     dict(plan, data_date="2026-11-03"), dict(plan, input_exclusions=[{}])):
        with pytest.raises(DataQualityError):
            price_panel(ref, Store(), original=modified)
