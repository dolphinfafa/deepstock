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
    scheduled_month_ends,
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


def test_schedule_keeps_completed_months_when_every_session_is_appended():
    cal = xcals.get_calendar("XNYS", start="2023-12-20", end="2025-01-15")
    index = cal.sessions_in_range("2024-01-02", "2024-12-31")
    expected = _month_end_dates(index)
    assert len(expected) == 12
    assert pd.Timestamp("2024-11-29") in expected and pd.Timestamp("2024-12-24") not in expected
    for n, day in enumerate(index, start=1):
        planned = scheduled_month_ends(cal, index[:n])
        assert planned.equals(expected[expected <= day])
    for invalid in (index[:0], index[::-1], index.delete(20), index.insert(2, index[1]), cal.sessions):
        with pytest.raises(DataQualityError):
            scheduled_month_ends(cal, invalid)


def test_synthetic_monthly_target_is_unchanged_by_appending_new_sessions():
    cal = xcals.get_calendar("XNYS", start="2023-01-01", end="2025-01-15")
    index = cal.sessions_in_range("2023-01-03", "2024-12-31")
    frame = pd.DataFrame(100., index=index, columns=frozen_defensive_config().symbols)
    frame.loc["2024-11-27", "GLD"] = 150.
    frame.loc["2024-11-29", "QQQ"] = 150.
    frame.loc["2024-12-24", "SPY"] = 150.

    def monthly(prices):
        ends = scheduled_month_ends(cal, prices.index)
        points = [at_endpoint(prices, d) for d in ends if d >= pd.Timestamp("2024-10-31")]
        return pd.DataFrame(points, index=ends[-len(points):]).reindex(prices.loc["2024-10-31":].index, method="ffill")

    whole = monthly(frame)
    for day in whole.index:
        pd.testing.assert_frame_equal(monthly(frame.loc[:day]), whole.loc[:day])
    assert whole.loc["2024-11-27", "GLD"] == 0.
    assert whole.loc["2024-11-29", "QQQ"] == pytest.approx(.2)
    assert whole.loc["2024-12-24", "QQQ"] == pytest.approx(.2)
    assert whole.loc["2024-12-31", "SHY"] == pytest.approx(1.)
    for day, shock in (("2024-11-27", "GLD"), ("2024-12-24", "SPY")):
        day = pd.Timestamp(day)
        assert at_endpoint(frame, day)[shock] == pytest.approx(.2)
        assert whole.loc[day, shock] == 0.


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


def test_recorded_month_end_needs_timely_version_link(monkeypatch):
    cal, frame = panel()
    report = frame * 0.
    report["SHY"] = 1.
    row, plan = observation(frame, "2026-10-30")
    # The isolated 11/2 spike is outside this plan's prefix.
    without = compare([row], [plan], frame, report, cal, None)
    assert without["calendar_check"] == {
        "scheduled": ["2026-08-31", "2026-09-30", "2026-10-30", "2026-11-30"],
        "missing": ["2026-08-31", "2026-09-30", "2026-11-30"],
        "on_time_linked": [], "on_time_unlinked": ["2026-10-30"], "late_or_early": []}
    monkeypatch.setattr("scripts.report_defensive_observations.price_panel",
                        lambda source, store, original: frame.loc[:original["data_date"]])
    plan = dict(plan, data_versions=[{}])
    linked = compare([row], [plan], frame, report, cal, None)
    assert linked["calendar_check"]["on_time_linked"] == ["2026-10-30"]
    assert linked["linked_in_window_matching"] == linked["matching_before_export_endpoint"] == 1
    late = dict(row, recorded_at_utc="2026-11-02T14:30:00+00:00")
    result = compare([late], [plan], frame, report, cal, None)
    assert result["calendar_check"]["late_or_early"] == ["2026-10-30"]
    assert not result["calendar_check"]["on_time_linked"]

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
