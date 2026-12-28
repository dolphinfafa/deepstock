import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_halt_validation import (
    ISSUE, OPEN, agreements, correction, discrepancy, normalized, result, tradable_minutes,
)
from scripts.report_cn_monthly_multiple_halts import parse


def test_keep_the_lunch_break_and_both_end_labels():
    left = [[OPEN, 46800]]
    right = [[OPEN, 41400]]
    assert result(left, right, True, None) == "conflict"
    assert tradable_minutes(left) == tradable_minutes(right)
    assert 41400 not in tradable_minutes(left) and 46800 not in tradable_minutes(left)
    assert len(tradable_minutes(left)) == 120
    assert discrepancy(("002114.SZ", "20130902"), left, right) == dict(
        category="midday", opening_agrees=True, raw_extra=0, calendar_extra=0)
    with pytest.raises(DataQualityError):
        tradable_minutes([[OPEN+1, 41400]])
    with pytest.raises(DataQualityError):
        discrepancy(("600732.SH", "20170606"), left, right)


def test_first_notice_does_not_prove_a_second_notice():
    k = ("600732.SH", "20170606")
    left = [[OPEN, 53700]]
    right = [[OPEN, 36000], [36000, 53700]]
    assert discrepancy(k, left, right)["category"] == "separate"
    with pytest.raises(DataQualityError):
        discrepancy(k, left, right[:1])


def test_third_minute_is_different_from_the_printed_second():
    raw = normalized(dict(parsed=parse("09:30-10:31,10:31-13:02,13:42-14:57")))
    alternate = [*raw[:2], [47580, 53820]]
    assert raw[-1][0] == 49320
    item = correction(raw, alternate)
    assert item["last_difference_seconds"] == 1698 and item["minute_difference"] == 29
    assert not item["opening_released"] and item["exact_starts"][2][0] == 47622
    assert discrepancy(ISSUE, raw, alternate)["calendar_extra"] == 29
    with pytest.raises(DataQualityError):
        correction(alternate, raw)


def test_missing_data_never_imply_agreement():
    assert result([], None, False, None) == "not_covered"
    assert result([], None, True, None) == "unresolved"
    for reason in ("no_identity", "no_page", "no_date"):
        assert result([], [], True, reason) == reason
    assert result([], [[OPEN, 36000]], True, None) == "no_complete_input"
    with pytest.raises(DataQualityError):
        result([], [], True, None)
    with pytest.raises(DataQualityError):
        result([], [[OPEN, 36000]], False, None)


def test_mature_notice_scope_is_distinct_from_first_listing():
    row = dict(symbol=ISSUE[0], day=ISSUE[1], kind="unknown_halt_timing", issuer=ISSUE[0], parsed=None)
    earlier = dict(row, intervals=[], band=True, first_listing=True, age="future_listing")
    assert agreements(row, earlier, None, []) is None
    with pytest.raises(DataQualityError):
        agreements(row, dict(earlier, age="mature"), None, [])
    with pytest.raises(DataQualityError):
        agreements(row, dict(earlier, first_listing=False), None, [])
