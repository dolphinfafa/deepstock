"""Synthetic ownership and cumulative column controls for a dated correction."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_002132_publication import ISSUER, SCOPE, SHARE, SUMMARY, compare, condensed, statement
from scripts.report_cn_correction_evidence import amount

PAGE = "\n".join(["\u539f\u62ab\u9732\u4e3a:", SUMMARY, SHARE, "(\u5143)", "-1,111.25 2.21% 3,310.01 -3.22%", "\u6263\u9664"])
HEAD = SCOPE + "\u7f16\u5236\u5355\u4f4d:" + ISSUER + "\u5355\u4f4d:\u5143\u9879\u76ee\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d"
ROW = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6 3,310.01 -4,555.91"


def test_summary_keeps_the_quarter_separate_and_retains_signs():
    assert condensed(PAGE, "\u539f\u62ab\u9732\u4e3a:") == [-111125, 331001]
    wrapped = PAGE.replace("2.21% 3", "2.21%\n3")
    assert condensed(wrapped) == [-111125, 331001]


def test_summary_does_not_borrow_other_earnings_or_wrong_units():
    for invalid in (PAGE.replace("(\u5143)", "(\u4e07\u5143)"), PAGE + "\n" + SHARE,
                    PAGE.replace("\u6263\u9664", ""), PAGE.replace("3,310.01", ""),
                    PAGE.replace("2.21%", "2.21"), PAGE.replace("\u5e74\u521d\u81f3", "\u672c\u62a5\u544a")):
        with pytest.raises(DataQualityError):
            condensed(invalid)
    with pytest.raises(DataQualityError):
        condensed(PAGE, "\u66f4\u6b63\u540e:")


def test_signed_consolidated_year_to_date_only():
    assert statement(HEAD, ROW, "example") == [amount(331001), amount(-455591)]
    for invalid in (HEAD.replace(SCOPE, "\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868"), HEAD.replace(ISSUER, "other"),
                    HEAD.replace("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4e07\u5143"), HEAD.replace("\u4e0a\u671f\u91d1\u989d", "\u53bb\u5e74")):
        with pytest.raises(DataQualityError):
            statement(invalid, ROW, "example")


def test_two_values_must_differ_and_direction_uses_signed_not_absolute():
    old = [-200, -550, "prior"]
    new = [-180, -430, "prior"]
    result = compare([old, new])
    assert result["ytd_increased"] and result["same_sign"] and not result["prior_changed"]
    assert result["quarter_changed"] and result["values"][1][1] == amount(-430)
    with pytest.raises(DataQualityError):
        compare([old, old])
