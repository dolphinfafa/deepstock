"""Supplementary readings can never change disclosure dates or supply missing precision."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_other_leads import (
    VERSIONS, amount, inspect, numeric, period_head, quarterly, read_row, verify_three,
)


def test_signed_adjustment_orders_and_balance():
    assert verify_three([100, -150, -50], "before_delta_after")["value"] == amount(-50)
    assert verify_three([-120, 25, 145], "before_after_delta")["change"] == amount(145)
    for seq, label in [([100, 150, 50], "before_delta_after"), ([3, 3], "before_after_delta"), ([1, 2, 3], "unknown")]:
        with pytest.raises(DataQualityError):
            verify_three(seq, label)


def test_caption_split_over_lines_and_integer_fen():
    page = "Year\nParent\nnet\nprofit \u22121,234.56 0.01 -10%"
    assert read_row(page, "Parentnetprofit", 2, percentage=True) == [-123456, 1]
    for wrong in (page.replace("\u2212", "- "), page.replace("\u2212", "("), page + "\n" + page,
                  page.replace("-10%", "0.01"), page.replace("Parent", "Other")):
        with pytest.raises(DataQualityError):
            read_row(wrong, "Parentnetprofit", 2, percentage=True)


@pytest.mark.parametrize("value", ["1,2.34", "12.3", "1.00%", "0.123", "- 3.20", "1.0e2"])
def test_no_fragmented_or_rounded_amount(value):
    with pytest.raises(DataQualityError):
        numeric(value)


def test_headings_require_an_ordered_sequence():
    period_head("2017 YTD yuan parent", ["2017", "YTD", "yuan", "parent"])
    for missing in (["2016"], ["yuan", "YTD"], ["2017", "2017"]):
        with pytest.raises(DataQualityError):
            period_head("2017 YTD yuan parent", missing)


def test_cumulative_amounts_only_with_annual_reconciliation():
    pages = ["600677"] + [""] * 71
    pages[7] = ("2017\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e \u5355\u4f4d\uff1a\u5143 \u5e01\u79cd\uff1a\u4eba\u6c11\u5e01 \u7b2c\u4e00\u5b63\u5ea6\uff081-3\u6708\u4efd\uff09\u7b2c\u4e8c\u5b63\u5ea6\uff084-6\u6708\u4efd\uff09"
                "\u7b2c\u4e09\u5b63\u5ea6\uff087-9\u6708\u4efd\uff09\u7b2c\u56db\u5b63\u5ea6\uff0810-12\u6708\u4efd\uff09\n\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 1.00 -0.20 4.00 0.10")
    pages[71] = ("\u5408\u5e76\u5229\u6da6\u8868 2017\u5e741-12\u6708 \u5355\u4f4d\uff1a\u5143 \u5e01\u79cd\uff1a\u4eba\u6c11\u5e01 \u672c\u671f\u53d1\u751f\u989d \u4e0a\u671f\u53d1\u751f\u989d \u6309\u6240\u6709\u6743\u5f52\u5c5e\u5206\u7c7b\n"
                 "2.\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6 4.90 8.10")
    got = quarterly(pages)
    assert [v["value"] for v in got.values()] == [amount(x) for x in (100, 80, 480)]
    pages[71] = pages[71].replace("4.90", "4.91")
    with pytest.raises(DataQualityError, match="disagree"):
        quarterly(pages)


def test_original_publisher_and_both_readers_required():
    page = ("000995 2015\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981 \u4e3b\u8981\u8d22\u52a1\u6570\u636e \u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f\n"
            "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6\uff08\u5143\uff09 -31.00 10.00 -410%")
    path = "finalpage/2015-08-26/1201491130.PDF"
    args = (path, "000995", "half_year_summary", "20150826")
    data = dict(pages=dict(pdfium=[page], pypdf=[page]), readers=VERSIONS, issues=dict(pdfium=[], pypdf=[]))
    result = inspect(data, *args)
    assert result["terms"]["20150630"]["value"] == amount(-3100)
    with pytest.raises(DataQualityError):
        inspect(data, path, "000995", "half_year_summary", "20150825")
    for wrong in (page.replace("000995", "000998"), page.replace("31.00", "31.01")):
        with pytest.raises(DataQualityError):
            inspect(dict(data, pages=dict(pdfium=[page], pypdf=[wrong])), *args)
    data["issues"]["pypdf"] = [1]
    with pytest.raises(DataQualityError, match="Incomplete"):
        inspect(data, *args)


def test_scan_produces_no_values():
    data = dict(pages=dict(pdfium=[""], pypdf=[""]), readers=VERSIONS, issues=dict(pdfium=[], pypdf=[]))
    result = inspect(data, "finalpage/2018-04-12/1204616253.PDF", "600677", "prior_error_audit", "20180412")
    assert result == dict(status="scan", terms={}, pages=1)
