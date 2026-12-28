"""Bound the interpretation of minute observations to confirmed timestamps and quantities."""
from datetime import time

import pytest

from deepstock.data.store import DataQualityError


from scripts.cn_monthly_minute_source import CLOCK, summary
from scripts.report_cn_monthly_minute_volume import boundaries, compare, pairing, profile, ticks


CODE = "002300.SZ"
DAY = "20120131"
HOUR = ((time(9, 30), time(10, 30)),)
PARENT = dict(symbol=CODE, day=DAY, daily_shares="1E+2", calendar="0930_to_1030", kind="unknown_halt_timing",
              slot="month_end", issuer_hour=True, activity=None)


def check(first=630, quantity=100, grid=CLOCK):
    record = summary(CODE, DAY, [(v, quantity if v == first else 0) for v in grid])
    return compare(CODE, DAY, record, PARENT, HOUR)


@pytest.mark.parametrize("first,early,at,later", [(570, True, False, False), (571, False, False, False),
                                                 (630, False, True, False), (631, False, False, True),
                                                 (632, False, False, True), (900, False, False, True)])
def test_hour_is_not_a_single_stamp(first, early, at, later):
    result = check(first)
    assert result["verified"] and result["exact"]
    assert result["start"] == early and result["at_end"] == at and result["after"] == later
    assert result["hour"] == (first >= 630) and result["next_label"] == (first == 631)
    assert result["interior"] == (570 < first < 630)


def test_separate_timestamp_boundaries_and_precise_seconds():
    labels = [570, 571, 600, 630, 631]
    span, = boundaries(HOUR, labels)
    assert span["on_start"] and span["on_end"] and span["interior"] and span["next_minute"]
    shorter, = boundaries(((time(9, 30, 5), time(9, 30, 58)),), labels)
    assert shorter["before"] and shorter["after"] and not shorter["interior"] and not shorter["on_start"]
    with pytest.raises(DataQualityError):
        boundaries(((time(10), time(9)),), labels)


@pytest.mark.parametrize("invalid", ["0x01", "-1", hex(1 << 125), hex(1 << 331), 1])
def test_mask_rejects_lunch_or_wrong_encoding(invalid):
    with pytest.raises(DataQualityError):
        ticks(invalid)
    assert ticks(hex((1 << 330)+1)) == [570, 900]


def test_partial_and_mismatched_sums_stay_unverified():
    partial = check(grid=CLOCK[1:])
    assert partial["exact"] and not partial["verified"] and not partial["hour"]
    wrong = check(quantity=99)
    assert not wrong["exact"] and not wrong["verified"] and not wrong["hour"]
    empty = check(quantity=0)
    assert not empty["verified"] and empty["active"] == 0
    no_file = compare(CODE, DAY, dict(day=DAY, rows=0, grid="absent_symbol"), PARENT, HOUR)
    assert not no_file["observed"] and "first" not in no_file
    stats = profile([partial, wrong, empty, no_file, check()])
    assert stats["total"] == 5 and stats["observed"] == 4 and stats["matching"] == 2
    assert stats["verified"] == stats["hour"] == stats["zero"] == 1


def test_different_case_day_or_interval_not_used():
    row = summary(CODE, DAY, [(570, 100)])
    with pytest.raises(DataQualityError):
        compare(CODE, DAY, row, PARENT, ())
    with pytest.raises(DataQualityError):
        compare(CODE, "20120201", row, PARENT, HOUR)
    with pytest.raises(DataQualityError):
        compare(CODE, DAY, dict(row, first=571), PARENT, HOUR)
    with pytest.raises(DataQualityError):
        compare(CODE, DAY, dict(row, grid="complete"), PARENT, HOUR)


def test_preceding_control_cannot_be_borrowed():
    previous = dict(check(570), day="20120130", main=False, control=True, paired=DAY)
    current = dict(check(), main=True, control=False, lead="20120130")
    result = pairing([current, previous])
    assert result["both"] == result["joint"] == 1 and result["case_start"] == 0
    assert pairing([dict(current, verified=False), previous])["both"] == 0
    with pytest.raises(DataQualityError):
        pairing([current, dict(previous, paired="20120201")])
