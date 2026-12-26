"""Printed cash is gross per ten. A record, ex date and expected payment have different meanings."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_band_cash as notices
from scripts.report_cn_band_dividends import cash


def test_reconcile_public_table_and_year_conflicts():
    rows = notices.load_table()
    assert len({v[0] for v in rows}) == 68
    assert {v[0] for v in rows if v[1] != v[4]} == {"000619.SZ"}
    assert {v[0] for v in rows if v[1] != v[5]} == {"002490.SZ"}
    assert {v[0] for v in rows if "1-2" in v} == {"000748.SZ", "000861.SZ", "000637.SZ", "002124.SZ"}
    assert {v[0] for v in rows if v[-2].endswith("page_break")} == {"000861.SZ", "000637.SZ"}
    assert all(v[2] < v[3] < v[1] for v in rows)
    assert next(v[6] for v in rows if v[0] == "002015.SZ") == "0.167613"


def test_distinguish_a_from_b_record_dates_and_cash_from_net():
    text = ("\u8bc1\u5238\u4ee3\u7801000541 \u6bcf10\u80a1\u6d3e\u73b0\u91d1\u4eba\u6c11\u5e012.50\u5143(\u542b\u7a0e) \u6263\u7a0e\u540e\u6bcf10\u80a1\u6d3e2.25\u5143"
            "A\u80a1\u80a1\u6743\u767b\u8bb0\u65e5\u4e3a2011\u5e746\u670822\u65e5,\u9664\u6743\u9664\u606f\u65e5\u4e3a2011\u5e746\u670823\u65e5"
            "B\u80a1\u80a1\u6743\u767b\u8bb0\u65e5\u4e3a2011\u5e746\u670827\u65e5,A\u80a1\u7ea2\u5229\u4e8e2011\u5e746\u670823\u65e5")
    terms = notices.parsed([text], "000541")
    assert terms["record"] == [["20110622", "1"], ["20110627", "1"]]
    assert terms["gross"] == ["2.50", "1"]
    with pytest.raises(DataQualityError):
        notices.parsed([text + "\u6bcf10\u80a1\u8f6c\u589e2\u80a1"], "000541")
    with pytest.raises(DataQualityError):
        notices.parsed([text + "\u6bcf10\u80a1\u6d3e2.25\u5143(\u542b\u7a0e)"], "000541")


def test_specific_page_break_does_not_normalize_arbitrary_dates():
    lines = ["000861 \u6bcf10\u80a1\u6d3e0.30\u5143\u73b0\u91d1(\u542b\u7a0e)\u80a1\u6743\u767b\u8bb0\u65e5\u4e3a2011\u5e746\u670830\u65e5,\u9664\u6743\u9664\u606f\u65e5\u4e3a:2011",
             "2\u5e7407\u670801\u65e5 \u4ee3\u6d3e\u7684\u80a1\u606f\u5c06\u4e8e2011\u5e747\u67081\u65e5"]
    terms = notices.parsed(lines, "000861")
    assert terms["ex"] == [["20110701", "1-2"]]
    with pytest.raises(DataQualityError):
        notices.parsed([lines[0], "3" + lines[1][1:]], "000861")
    with pytest.raises(DataQualityError):
        notices.parsed(lines, "000619")


def test_round_reference_only_once_at_exact_fen_and_half_fen():
    exact = cash(1030, "3.00", 1000, 1100, 927)
    assert exact["raw_equal"] and exact["prior_lower"] and not exact["today_lower"]
    x = cash(1003, "0.35", 1000, 1100, 903)
    assert x["tie"] and x["rounded_equal"] and not x["cash_first"] and not x["raw_equal"]
    assert cash(1002, "0.167613", 1000, 1100, 902)["rounded_equal"]
    assert not cash(1002, "0.10", 1000, 1100, 902)["rounded_equal"]


@pytest.mark.parametrize("gross", ["0", "-0.10", "100.00", "Infinity", "NaN", "2.1000000"])
def test_invalid_terms(gross):
    with pytest.raises(DataQualityError):
        cash(1000, gross, 990, 1089, 900)
