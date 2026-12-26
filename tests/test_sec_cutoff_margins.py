"""Public minute precision, daylight saving time and an unchanged strict SEC decision."""
from datetime import date, datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_cutoff_margins as gap

AT = datetime(2024, 2, 22, 14, 0, tzinfo=timezone.utc)


def test_strict_and_exclusive_end():
    earliest = AT - timedelta(minutes=1)
    assert gap.span(AT, earliest, AT) == [0, 60]
    assert gap.span(AT, earliest, AT, AT - timedelta(seconds=14)) == [0, 14]
    assert gap.span(AT, earliest - timedelta(minutes=1), earliest, AT - timedelta(seconds=1)) == [1, 1]
    with pytest.raises(DataQualityError):
        gap.span(AT, AT)
    with pytest.raises(DataQualityError):
        gap.span(AT, earliest + timedelta(seconds=1), AT + timedelta(seconds=1))


def test_source_minute_tie_is_not_an_ordering():
    begin = AT - timedelta(minutes=1)
    assert gap.source_order(AT, begin, begin, AT) == "sec"
    assert gap.source_order(begin, AT, begin, AT) == "periodic"
    assert gap.source_order(begin, begin, begin, AT) == "overlap"
    assert gap.source_order(AT, AT, begin, AT) == "sec_equal_periodic"
    assert gap.source_order(begin, begin, AT, AT + timedelta(minutes=1)) == "distribution"


def test_independent_local_timezone_and_previous_close():
    assert gap.sessions.decision_cutoff(date(2024, 2, 22)) == AT
    assert gap.sessions.decision_cutoff(date(2024, 7, 31)).hour == 13
    assert gap.sessions.assign_session(AT)[0] == date(2024, 2, 23)
    assert gap.sessions.assign_session(AT - timedelta(microseconds=1))[0] == date(2024, 2, 22)


def test_fixed_coverage_and_boundaries():
    study = gap.report()
    assert study["groups"]["all"]["sec"]["smallest"] == [14, 14]
    assert study["groups"]["possible"]["joint"]["count"] == 38
    assert study["groups"]["possible"]["joint"]["smallest"] == [893, 893]
    assert study["groups"]["eps"]["latest"] == {"periodic": 4}
    assert study["groups"]["eps"]["screen"] == {"same_day_possible": 4}
    assert study["holdout_locked"] and study["trials_run"] == study["timing_adjustments"] == 0
    assert not study["historical_delivery_verified"] and not study["strategy_input_approved"]
    with pytest.raises(DataQualityError):
        gap.report(save=True)
