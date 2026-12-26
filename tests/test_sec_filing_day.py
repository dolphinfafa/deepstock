from datetime import date, datetime

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_sec_filing_day import clock, last_window, report


@pytest.mark.parametrize("start,filed,status,bound", [
    ("2024-04-24T21:30:26+00:00", "2024-04-24", "late_same", "2024-04-24T22:00:26+00:00"),
    ("2024-04-24T21:30:00+00:00", "2024-04-24", "same", "2024-04-24T22:00:00+00:00"),
    ("2024-07-30T22:00:23+00:00", "2024-07-31", "late_next", "2024-07-31T10:00:00+00:00"),
    ("2024-11-27T02:24:56+00:00", "2024-11-27", "late_next", "2024-11-27T11:00:00+00:00"),
    ("2024-03-08T23:40:00+00:00", "2024-03-11", "late_next", "2024-03-11T10:00:00+00:00"),
])
def test_actual_date_and_clock(start, filed, status, bound):
    assert clock(datetime.fromisoformat(start), date.fromisoformat(filed)) == (status, datetime.fromisoformat(bound))


def test_nonbusiness_day_zone_and_reversal():
    utc = datetime.fromisoformat("2024-11-26T22:03:03+00:00")
    for t in (date(2024, 11, 25), date(2024, 11, 28), date(2024, 11, 30)):
        with pytest.raises(DataQualityError):
            clock(utc, t)
    with pytest.raises(DataQualityError):
        clock(utc.replace(tzinfo=None), utc.date())


def test_minute_edges_and_strict_deadline():
    assert last_window(170, 120, [120, 180]) == ([120, 120], "periodic")
    assert last_window(120, 170, [60, 120]) == ([60, 120], "overlap")
    assert last_window(170, 170, [180, 240]) == ([170, 170], "joint_fixed")
    assert last_window(170, 171, [60, 120]) == ([60, 120], "distribution")
    with pytest.raises(DataQualityError):
        last_window(0, 120, [60, 120])


def test_four_reduced_joint_bounds_and_two_prior_terms():
    result = report()
    assert result["shorter"] == [65, 129, 165, 186]
    assert result["eps"] == [[120, [4249] * 2], [129, [10800] * 2], [186, [10800] * 2], [188, [8904] * 2]]
    assert result["possible"]["count"] == 40 and result["joint"]["count"] == 38
    assert result["timing_adjustments"] == result["trials_run"] == 0
    assert result["holdout_locked"] and not result["historical_delivery_verified"]
