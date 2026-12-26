"""Exercise column orientation, signed amounts and date provenance without market observations."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_component_coverage as r


def test_current_ytd_and_quarter_positions_are_not_interchangeable():
    period = "20180930"
    comparative = "\u5355\u4f4d:\u5143\u672c\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u672b\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(1-9\u6708)\u671f\u672b(1-9\u6708)"
    assert r.summary_column(comparative, "", period, 2) == 0
    successive = "\u5355\u4f4d:\u5143\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf"
    assert r.summary_column(successive, "", period, 2) == 1
    assert r.summary_column("\u5355\u4f4d:\u51432018\u5e747-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)2018\u5e741-9\u6708", "", period, 2) == 1
    assert r.summary_column("\u5355\u4f4d:\u5143\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf", "", period, 2) is None
    assert r.summary_column(successive.replace("\u5355\u4f4d:\u5143", "\u5355\u4f4d:\u4e07\u5143"), "", period, 2) is None
    assert r.consolidated("\u6bcd\u516c\u53f8\u5229\u6da6\u8868\u5355\u4f4d:\u5143\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d", "20180331", 2) is None
    assert r.consolidated("\u5408\u5e76\u5229\u6da6\u8868\u5355\u4f4d:\u51437-9\u6708\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d", period, 2) is None


def test_repeated_signed_fields_on_distinct_pages_and_other_fields():
    token = r.amount(-205000)
    lines = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6  -2,050.00  1,000.00"
    first = "\u5355\u4f4d:\u5143 \u672c\u62a5\u544a\u671f \u4e0a\u5e74\u540c\u671f\n" + lines
    second = "\u5408\u5e76\u5229\u6da6\u8868 \u5355\u4f4d:\u5143 \u672c\u671f\u91d1\u989d \u4e0a\u671f\u91d1\u989d \n" + lines

    def tag(pages):
        return r.evidence_class(r.reading(pages, "20180331", {token}), token)

    assert tag([first, second]) == "two_columns"
    assert tag([first + "\n" + lines]) == "one_column"
    assert tag([first, lines]) == "column_and_label"
    assert tag([lines]) == "labels_only"
    assert tag([first, second.replace("-2,050.00", "2,050.00")]) == "column_conflict"
    assert tag(["\u5f52\u5c5e\u4e8e\u5c11\u6570\u80a1\u4e1c\u7684\u51c0\u5229\u6da6  -2,050.00  1,000.00"]) == "token_only"
    assert tag(["\u8425\u4e1a\u5229\u6da6  -2,050.00  1,000.00"]) == "token_only"
    assert tag([""]) == "no_text"
    assert r.evidence_class(dict(earlier=dict(token="")), token) == "previous_unresolved"


def entry(day, title, name):
    stamp = datetime.fromisoformat(day).replace(tzinfo=timezone(timedelta(hours=8)))
    return ["000001", "finalpage/" + day + "/" + name + ".PDF", title, int(stamp.timestamp() * 1000), 1]


def test_visibility_is_strict_and_a_newer_copy_can_never_clear_the_original():
    token = r.amount(-205000)
    first = entry("2018-08-16", "2018\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "1")
    other = entry("2018-08-16", "2018\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\uff08\u5df2\u53d6\u6d88\uff09", "2")
    new = entry("2018-08-31", "2018\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\uff08\u66f4\u6b63\u7248\uff09", "3")
    docs = {x[1]: dict(date=r.check_entry(x[:4], x[0]), earlier=dict(token=token)) for x in (first, other, new)}
    assert not r.check_term([first, new], "20180816", token, "20180831", docs)["issues"]
    assert r.check_term([first, new], "20180816", token, "20180928", docs)["issues"] == ["newer_copy", "revised"]
    assert r.check_term([first, other], "20180816", token, "20180831", docs)["issues"] == [
        "cancelled", "same_day_titles"]
    assert "date_missing" in r.check_term([first], "20180818", token, "20180831", docs)["issues"]
    with pytest.raises(DataQualityError):
        r.check_term([first], "20180816", token, "20180816", docs)
