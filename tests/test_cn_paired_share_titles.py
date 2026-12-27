"""Keep periodic, status and capital labels separate from numerical evidence."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.cn_paired_share_titles import classify, earlier, missing, selected


def test_other_notices_and_revised_reports_remain_distinct():
    old = classify("2019\u5e74\u5e74\u5ea6\u62a5\u544a\uff08\u66f4\u6b63\u7248\uff09")
    assert old["form"] == "full" and not old["standard"] and "changed" in old["cautions"]
    assert classify("2019\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6b63\u6587")["form"] == "body"
    later = classify("\u5173\u4e8e\u7ec8\u6b62\u9650\u5236\u6027\u80a1\u7968\u6fc0\u52b1\u8ba1\u5212\u5e76\u56de\u8d2d\u6ce8\u9500\u7684\u516c\u544a")
    assert {"option", "purchase"} <= set(later["kind"])
    assert {"proposed", "stopped"} <= set(later["cautions"])
    assert not classify("\u5e74\u5ea6\u4f1a\u8bae\u8d44\u6599")["kind"]
    assert "cross" in classify("\u53d1\u884cH\u80a1\u5e76\u4e0a\u5e02")["kind"]
    assert "count" in classify("\u5b8c\u6210\u5de5\u5546\u53d8\u66f4\u767b\u8bb0")["kind"]


def test_full_record_must_be_dated_even_when_title_mentions_delivery():
    row = ["600002", "finalpage/2020-08-25/1202222222.PDF", "\u53ef\u8f6c\u503a\u8f6c\u80a1", 0, 21, "g1", "20200825", "dated"]
    assert selected(row, "20200825")["same_day"]
    assert not selected([*row[:-1], "conflict"], "20200825")
    with pytest.raises(DataQualityError):
        selected(row, "20200824")


def test_later_issuer_release_does_not_replace_earlier_version_date():
    index = {"600111": dict(begin="20200425", last="20200425", end="20201023")}
    annual = dict(code="600111", day="20200425", form="full", standard=True, same_day=False)
    interim = dict(annual, day="20200828")
    assert earlier(index, {"old": annual, "new": interim}) == {"600111": ["20200425", "20200828"]}
    assert not earlier(index, {"old": annual, "new": dict(interim, standard=False)})
    with pytest.raises(DataQualityError, match="Missing"):
        earlier(index, {"new": interim})


def test_coincident_paths_require_the_same_bytes_on_both_hosts():
    values = {"a": 1, "b": 2, "c": 3}
    seen = {"b": ["aa", "day1", 2]}
    assert missing(values, seen, {"b": ["aa", "day2", 2]}) == {"a": 1, "c": 3}
    with pytest.raises(DataQualityError):
        missing(values, seen, {"b": ["bb", "day2", 2]})
