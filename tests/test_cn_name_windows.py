"""Neither a title mentioning an abbreviation nor a proposal establishes an observed label."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_name_windows as names


def record(day, path, name="ABC", title="\u5173\u4e8e\u67d0\u4e8b\u9879\u7684\u516c\u544a", kb=11):
    return dict(path=path, name=name, day=day, kb=kb, title=title)


def test_issuer_publication_selection_uses_fixed_sides_and_ties():
    d = "20171112"
    entries = [record("20171102", "01"), record("20171110", "10"), record("20171110", "08"),
               record(d, "on"), record("20171115", "17"), record("20171116", "18"),
               record("20171121", "19", kb=2049), record("20171122", "20", title="Other")]
    chosen = names.select(entries, d, "on")
    assert [chosen[k]["path"] for k in names.ANCHORS] == ["08", "on", "18"]
    assert names.select([entries[3]], d, "on")["after"] is None
    with pytest.raises(DataQualityError):
        names.select(entries, d, "missing")
    assert names.window("20100106") == "2010-01-01~2010-02-17"
    assert names.window("20201230") == "2020-12-09~2020-12-31"


def test_names_keep_dates_distinct_and_preserve_all_labels():
    a, b, c = "20201103", "20201104", "20201105"
    r = dict(day=b, old="ABC", new="DEF", history=[record(a, "a"), record(b, "b"), record(c, "c", "DEF")])
    status = names.timeline(r)
    assert status["first"] == "later" and status["first_record"] == c
    assert status["group"] == dict(before="prior", on="prior", after="proposed")
    assert names.timeline(dict(r, new="ABC"))["first"] == "unchanged"
    r["history"].append(record(c, "d", "ABC"))
    assert names.timeline(r)["group"]["after"] == "multiple"
    assert names.timeline(dict(r, new="GHI"))["first"] == "absent"


def test_direct_header_needs_the_label_marker_and_a_single_security():
    title = "\u5173\u4e8e\u8bc1\u5238\u7b80\u79f0\u53d8\u66f4\u7684\u516c\u544a"
    header = "\u8bc1\u5238\u4ee3\u7801\uff1a000001 \u8bc1\u5238\u7b80\u79f0\uff1a\uff0a\uff33\uff34 \u516c\u53f8 \u516c\u544a\u7f16\u53f7\uff1a\uff11"
    assert names.heading(title + header, "000001") == ("identified", "*ST\u516c\u53f8")
    assert names.heading(title + "\u80a1\u7968\u4ee3\u7801\uff1a000001", "000001")[1] is None
    assert names.heading(header + "\u80a1\u7968\u7b80\u79f0\uff1a\u522b\u540d \u7f16\u53f7\uff1a2", "000001")[1] is None
    assert names.heading(header + "\u80a1\u7968\u4ee3\u7801\uff1a000003", "000001")[1] is None
    assert names.heading(header.replace("000001", "000001\u3001200001").replace("\u516c\u53f8", "\u516c\u53f8A\u3001\u516c\u53f8B"),
                         "000001")[1] is None


def test_interval_requires_one_publication_and_a_date():
    row = dict(start_date="20160203", end_date="", ann_date="20160202", name=" name ")
    assert names.name_at([row], "20160203") == ["NAME", "20160202", "20160203"]
    for rows in ([], [row, row], [dict(row, ann_date="")]):
        with pytest.raises(DataQualityError):
            names.name_at(rows, "20160204")
