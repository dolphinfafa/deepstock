"""Keep alternative rate precision and daily quantity comparisons separate."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_third_feed import check, mark, outcome, potential, rounded


@pytest.mark.parametrize("qty,result", [(50, 1), (149, 1), (150, 2), (151, 2), (0, 0)])
def test_rounding(qty, result):
    assert rounded(qty, 100) == result


@pytest.mark.parametrize("value,scale,expected", [(149, 100, {1}), (150, 100, {1, 2}), (151, 100, {2}),
                                                  (15000, 10000, {1, 2}), (15001, 10000, {2})])
def test_closed_intervals(value, scale, expected):
    assert potential(value, scale) == expected
    with pytest.raises(DataQualityError):
        potential(value, 1)


def test_four_outcomes():
    assert [outcome(a, b) for a in (False, True) for b in (False, True)] == ["neither", "second", "first", "both"]


C, D = "002564", "20140310"


def public(rate):
    return dict(lots=mark(C, D, "lots", 2), close=mark(C, D, "close", 18), printed_zero=rate == 0,
                rate=mark(C, D, "turnover", rate) if rate is not None else None)


def test_tie_not_separated_and_true_separation():
    item = check(C, D, public(1), 18, (150, 150), (150, 10000))
    assert item["first_tie"] and item["half"] and item["close"] and item["lots"] == "nearest"
    assert item["rounding"] == "second" and item["inclusive"] == "both" and not item["separated"]
    test = check(C, D, public(1), 19, (200, 200), (200, 10000))
    assert test["separated"] and not test["close"] and test["inclusive"] == "second" and test["lots"] == "exact"


def test_missing_observation_and_contradictory_units():
    row = check(C, D, public(None), 18, (160, 15), (160, 1500))
    assert not row["measured"] and "rounding" not in row
    with pytest.raises(DataQualityError):
        check(C, D, public(1), 18, (150, 150), (151, 10000))
    with pytest.raises(DataQualityError):
        check(C, D, dict(public(0), printed_zero=False), 18, (150, 150), (150, 10000))
