import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_opening_eligibility import (
    ABSENT, HALTS, OFF, QUOTES, WITHHELD, reason, source_day, time_evidence,
)


@pytest.mark.parametrize("age,status,seen,answer", [
    ("future_listing", OFF, False, "future_listing"),
    ("young", QUOTES[0], False, "young"),
    ("mature", QUOTES[0], False, "mature_quoted"),
    ("mature", QUOTES[1], False, "mature_quoted"),
    ("mature", HALTS[0], False, "halted"),
    ("mature", ABSENT, False, "unknown_gap"),
    ("mature", ABSENT, True, "listing_gap"),
])
def test_cutoff_reasons_remain_distinct(age, status, seen, answer):
    assert reason(age, status, seen) == answer


@pytest.mark.parametrize("age,status,seen", [
    ("future_listing", QUOTES[0], False), ("young", OFF, False), ("mature", OFF, False),
    ("mature", HALTS[0], True), ("mature", QUOTES[0], True), ("other", QUOTES[0], False),
])
def test_conflicting_lifetime_or_publication_is_rejected(age, status, seen):
    with pytest.raises(DataQualityError):
        reason(age, status, seen)


def test_unobserved_open_is_distinct_from_missing_activity():
    priced = dict(quote=True, open=False, volume=True, halt=False, limit=False)
    assert not source_day(QUOTES[0], WITHHELD, priced)["open"]
    for field in ("quote", "open", "volume", "halt"):
        with pytest.raises(DataQualityError):
            source_day(QUOTES[0], WITHHELD, {**priced, field: not priced[field]})
    halted = dict(quote=False, open=False, volume=False, halt=True, limit=False)
    assert source_day(HALTS[0], 0, halted)["halt"]
    with pytest.raises(DataQualityError):
        source_day(ABSENT, 0, halted)


def test_delayed_opens_do_not_use_disputed_schedules():
    entry = dict(kind="delayed_open")
    assert time_evidence(entry, None, None) is None
    with pytest.raises(DataQualityError):
        time_evidence(entry, dict(opening_withheld=True), None)
    with pytest.raises(DataQualityError):
        time_evidence(dict(kind="unknown_halt_timing"), None, None)


def test_historical_dates_preserve_unmeasured_periods():
    item = dict(kind="halt_quote_conflict", slot="first_session", band=False)
    clock = dict(cutoff="20111230", offset=1, age="mature")
    obs = dict(clock, band=False, grid="partial", daily_equal=True, minute_daily=False, primary=dict(robust=False))
    old = dict(item, opening_withheld=True, historical_delivery_verified=False, observations=obs,
               periods=[], alternative={})
    result = time_evidence(item, old, clock)
    assert not result["bounded"] and not result["minute_daily"]
    for change in (dict(offset=2), dict(age="young"), dict(cutoff="20111231")):
        with pytest.raises(DataQualityError):
            time_evidence(item, old, {**clock, **change})
    with pytest.raises(DataQualityError):
        time_evidence(item, dict(old, opening_withheld=False), clock)
