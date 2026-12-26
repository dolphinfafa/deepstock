"""A word and date are only leads until the exact issuer action and publication are checked."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_listing_readings as read
from scripts import cn_minority_directory as corpus


@pytest.mark.parametrize("s", ["2012\u5e742\u67089\u65e5", "2012\u5e7402\u670809\u65e5", "\u4e8c\u3007\u4e00\u4e8c\u5e74\u4e8c\u6708\u4e5d\u65e5", "2012-02-09", "2012.2.9"])
def test_dates_must_identify_every_part_of_the_observed_day(s):
    rex = read.literal("20120209")
    assert rex.search(read.normalize(s))
    for bad in ("2012\u5e7402\u670819\u65e5", "2012-2-90", "\u4e0a\u5e742\u67089\u65e5", "2013-02-09", "12012-2-9", "2\u67089\u65e5"):
        assert not rex.search(bad)
    assert read.literal("20201130").search("\u4e8c\u96f6\u4e8c\u96f6\u5e74\u5341\u4e00\u6708\u4e09\u5341\u65e5")


def test_wording_and_issuer_require_the_same_pages_and_no_inferred_ending():
    intervals = [["000123.SZ", "20100501", "20120702", "resumption"]]
    windows = read.schedule(intervals)
    a = "\u8bc1\u5238\u4ee3\u7801000123\u516c\u53f8\u80a1\u7968\u81ea2012\u5e747\u67082\u65e5\u6062\u590d\u4e0a\u5e02"
    b = "\u5173\u4e8e\u6062\u590d\u4e0a\u5e02\u7684\u516c\u544a"
    doc = read.paper("000123", "20120701", {"pdfium": [a, b], "pypdf": [b, a]}, intervals, windows)
    hit = doc["0/resumption"]
    assert hit["pdfium"]["near"] == [1] and hit["pypdf"]["near"] == [2]
    assert hit["common"]["near"] == hit["common"]["code"] == []
    issue = read.reading(["\u8bc1\u5238\u4ee3\u78012000123\uff0c2012\u5e747\u67082\u65e5\u53ef\u80fd\u6062\u590d\u4e0a\u5e02"], "000123", "20120702", "resumption")
    assert issue["near"] == [1] and not issue["code"] and "approved" not in issue
    assert not read.reading([a], "000123", "20120702", "delisting")["near"]
    with pytest.raises(DataQualityError):
        read.paper("000123", "20140701", {}, intervals, windows)


def test_early_warm_up_support_must_still_identify_the_actual_start():
    intervals = [["000123.SZ", "20060502", "20120702", "resumption"]]
    windows = read.schedule(intervals)
    assert read.roles(intervals, windows, "000123", "20100305") == [(0, "start", "20060502")]
    assert read.roles(intervals, windows, "000123", "20060502") == [(0, "start", "20060502")]
    with pytest.raises(DataQualityError):
        read.roles(intervals, windows, "000123", "20060510")


def test_correction_notices_are_searched_separately_from_earnings_tables():
    for label in ("\u4f1a\u8ba1\u653f\u7b56\u53d8\u66f4", "\u4f1a\u8ba1\u4f30\u8ba1\u53d8\u66f4", "\u66f4\u6b63\u516c\u544a", "\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a", "\u4e13\u9879\u8bf4\u660e", "\u8ffd\u6eaf\u8c03\u6574"):
        assert corpus.NOTICE.search(label)
    assert not corpus.NOTICE.search("\u5173\u4e8e\u516c\u53f8\u63d0\u4f9b\u62c5\u4fdd\u7684\u516c\u544a")
