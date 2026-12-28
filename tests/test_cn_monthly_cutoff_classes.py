"""Verify precision, original anchors, announced classes and the date of each comparison."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_monthly_cutoff_classes import (
    CODE, FINAL, ORIGINAL, SYMBOL, compare, counts, intervals, prior, reference,
)


def quoted(issue, issuer, day, q, a, b, circulating, issued, scale=1):
    return compare(issue, issuer, day, (q, a), (q, b), circulating, issued, 100, circulating//scale, issued//scale)


def test_retain_positive_trading_at_printed_zero():
    row = quoted("zero_one", "000033.SZ", "20170531", 1, 0, 1, 100000000, 100000000)
    assert row["agreement"] and row["current"] == dict(first="in", second="in", wide="in")
    for q, r in [(0, 1), (1, 0), (1, 51)]:
        with pytest.raises(DataQualityError):
            quoted("zero_one", "000033.SZ", "20170531", q, 0, r, 100000000, 100000000)


def test_later_declaration_does_not_enter_basis():
    params = "restriction", SYMBOL, "20140430", 700000, 10000, 1000000, 670000000, 670000000
    row = quoted(*params)
    assert row["current"]["first"] == "out" and all(row["market"])
    assert row["countercheck"]["second"] == "in"
    for date in ("20140416", "20150312"):
        with pytest.raises(DataQualityError):
            quoted(*params[:2], date, *params[3:])


def test_only_both_scaled_products_accepted():
    terms = "distribution", "002862.SZ", "20200731", 64335450, 1000000, 100000000, 643354500, 1200000000
    row = quoted(*terms, scale=10)
    assert row["market"] == [False, False] and row["countercheck"]["first"] == "in"
    with pytest.raises(DataQualityError):
        quoted(*terms)


def test_exercise_amount_without_later_replacement():
    args = "exercise", CODE, "20200930", FINAL, 1000000, 100000000, FINAL
    row = quoted(*args, ORIGINAL)
    assert row["excess"] and all(row["market"]) and row["issued"]["first"] == "out"
    with pytest.raises(DataQualityError):
        quoted(*args, FINAL)


@pytest.mark.parametrize("code,day,news", [
    ("002357.SZ", "20130131", "61364443"), ("002357.SZ", "20130228", "62115627"),
    ("002357.SZ", "20131231", "62973393"), ("002564.SZ", "20140130", "62972804"),
    ("002564.SZ", "20140331", "63645939"), ("002564.SZ", "20150331", "1200219617"),
    (SYMBOL, "20140331", "63650795"), (SYMBOL, "20150331", "1200687041"),
])
def test_specific_anchor(code, day, news):
    assert reference(code, day) == [news]
    assert reference("002564.SZ", "20151231") == ["1200883399", "1201493941"]
    with pytest.raises(DataQualityError):
        reference(code, "20151230")


def test_effective_date_and_code_specific_balance():
    code = "002564.SZ"
    keys = reference(code, "20140430")
    mapping = {keys[0]: (code[:6], "nominal", "20140307", "20140311", intervals(910000))}
    entry, = prior(keys, mapping, code, "20140311", 910000)
    assert entry["kind"] == "nominal"
    for name, day, n in [(SYMBOL, "20140430", 910000), (code, "20140307", 910000),
                         (code, "20140310", 910000), (code, "20140430", 910001)]:
        with pytest.raises(DataQualityError):
            prior(keys, mapping, name, day, n)


def test_disagreement_keeps_original_and_revised_clocks():
    args = "other_rate", SYMBOL, "20140331", 6700000, 10000
    row = quoted(*args, 1000600, 670000000, 670000000)
    assert not row["agreement"] and all(row["market"])
    report = counts(dict(records=[dict(row, basis="gross", issue="other_rate",
                                      second_clock="earlier", original_clock="later")]))
    assert report["other_rate"]["current"] == dict(first=1, second=0, wide=0)
    assert report["other_rate"]["before"] == {"later": 1}
    assert report["other_rate"]["clocks"] == {"earlier": 1}
    with pytest.raises(DataQualityError):
        quoted(*args, 1000050, 670000000, 670000000)
