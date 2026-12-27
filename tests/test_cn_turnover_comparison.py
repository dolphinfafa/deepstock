import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_turnover_controls as calls


def test_both_endpoint_ties_are_retained_as_candidates():
    assert calls.band(1, 1, 4) == [666667, 2000000]
    assert calls.band(1, 1, 6) == [66666667, 200000000]
    assert calls.cap_band(1234, 50) == [2467, 2469]
    assert calls.overlap([[10, 20], [20, 30]]) == [20, 20]
    assert calls.overlap([[10, 20], [22, 30]]) is None
    assert calls.overlap([[12, 11]]) is None
    for args in [(1, 0, 4), (0, 1, 6), (-1, 1, 6), (1, 1, 5), (1, 0.1, 4)]:
        with pytest.raises(DataQualityError):
            calls.band(*args)


def test_six_decimal_rounding_and_share_precision_are_different_checks():
    sample = ["20180228", "rate", "600001.SH", "case", 0, 1234, 1000000, 2000000, 1000,
              1234, 10000000, 20000000]
    exact = calls.paired(sample, ["10.0000", "1234", "0.123400"])
    assert all(exact[k] for k in ("price", "shares", "first_fits4", "same_rate", "value", "float_value", "second_fits6"))
    tie = calls.paired(sample, ["10.0000", "1284", "0.123450"])
    assert tie["within_half_lot"] and tie["within_rate"] and tie["half"] and not tie["shares"]
    outside = calls.paired(sample, ["9.9999", "1234", "0.123451"])
    assert not outside["within_rate"] and not outside["price"]
    for item in (None, ["10.0000", "", "0.123450"], ["10.0000", "1234", "0.1234"]):
        with pytest.raises(DataQualityError):
            calls.paired(sample, item)


def test_reported_zero_must_not_be_interpreted_as_a_zero_volume_day():
    sample = ["20180228", "zero", "600001.SH", "case", 0, 1, 100000000, 200000000, 1000,
              0, 1000000000, 2000000000]
    result = calls.paired(sample, ["10.0000", "1", "0.000001"])
    assert result["zero_original"] and not result["zero"]
    assert result["shares"] and result["first_fits4"] and result["second_fits6"]
