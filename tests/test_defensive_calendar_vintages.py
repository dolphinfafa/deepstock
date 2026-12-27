"""Calendar and version changes are different operations. Test each with synthetic targets only."""
import exchange_calendars as xcals
import numpy as np
import pandas as pd
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_defensive_calendar_vintages import (
    compare_versions, dated_schedule, prefixes, shape, target_matrix,
)


@pytest.fixture
def schedule():
    cal = xcals.get_calendar("XNYS", start="2024-10-15", end="2025-01-10")
    days = cal.sessions_in_range("2024-10-31", "2024-12-24")
    frame = pd.DataFrame({"a": np.arange(len(days)) + 7., "b": 5.}, index=days)
    return cal, days, frame


def target(history, day):
    assert history.index[-1] == day
    return pd.Series({"a": .2 if history.at[day, "a"] > 20 else 0., "b": .8 if history.at[day, "a"] > 20 else 1.})


def test_all_prefixes_use_known_boundaries_and_no_future_input(schedule):
    cal, days, frame = schedule
    due, carried, counts = prefixes(frame, days, cal, target)
    assert due.tolist() == [pd.Timestamp("2024-10-31"), pd.Timestamp("2024-11-29")]
    assert carried.loc["2024-11-27", "a"] == 0.
    assert carried.loc["2024-11-29", "a"] == carried.iloc[-1]["a"] == .2
    assert counts["carried_rows"] == len(days)*(len(days)+1)//2
    assert counts["prefixes"] == len(days)
    with pytest.raises(DataQualityError):
        dated_schedule(cal, days.delete(2))
    with pytest.raises(DataQualityError):
        dated_schedule(cal, days[1:])
    with pytest.raises(DataQualityError):
        target_matrix(frame, days[:-1], cal, target)


def test_original_export_changes_can_leave_every_decision_unchanged(schedule):
    cal, days, frame = schedule
    copy = frame.copy()
    copy.iloc[-1, 1] = 900.
    due, fixed = target_matrix(frame, days, cal, target)
    _, actual = target_matrix(copy, days, cal, target)
    result = compare_versions(copy, frame, due, actual, fixed)
    assert result["changed_input_date_uses"] == 1 and result["changed_inputs"]
    assert result["changed_scheduled"] == result["changed_rows"] == 0
    assert not result["any_decision_difference"] and not result["carried_different"]


def test_month_end_revision_and_later_carried_rows_are_counted_separately(schedule):
    cal, days, frame = schedule
    copy = frame.copy()
    copy.loc["2024-11-29", "a"] = 8.
    due, fixed = target_matrix(frame, days, cal, target)
    _, revised = target_matrix(copy, days, cal, target)
    result = compare_versions(copy, frame, due, revised, fixed)
    assert result["changed_scheduled"] == 1
    assert result["changed_rows"] == len(revised.loc["2024-11-29":])
    assert result["carried_different"] and result["any_decision_difference"]
    with pytest.raises(DataQualityError):
        compare_versions(copy.iloc[:-1], frame, due, revised, fixed)


def test_missing_columns_nonfinite_input_and_broken_weights_fail(schedule):
    cal, days, frame = schedule
    for invalid in (frame.iloc[1:], frame.iloc[:, :1], frame.iloc[::-1], frame.assign(a=np.nan), frame.assign(b=0.)):
        with pytest.raises(DataQualityError):
            shape(invalid, days, ["a", "b"])
    with pytest.raises(DataQualityError):
        target_matrix(frame, days, cal, lambda h, d: pd.Series({"a": 0., "b": .5}))
