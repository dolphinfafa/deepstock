"""The target amount is unavailable during header and cell detection."""
from dataclasses import replace
from xml.etree.ElementTree import ParseError

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_interim_geometry as runner
from scripts.cn_interim_coordinates import PARENT, SHARE, Word, labels, page_cells
from scripts.report_cn_correction_evidence import amount


def w(x, y, text, size=46):
    return Word(x, y, x + size, y + 8, text)


def q3():
    return [w(155, 112, "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b"), w(258, 112, "\u4e0a\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b"),
            w(47, 135, "\u7ecf\u8425\u6d3b\u52a8\u4ea7\u751f\u7684\u73b0\u91d1\u6d41\u91cf\u51c0\u989d", 100),
            w(172, 157, "\u672c\u62a5\u544a\u671f"), w(370, 157, "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b"),
            w(475, 157, "\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf"), w(50, 235, SHARE + "(\u5143)", 112),
            w(166, 235, "98,786.10", 60), w(257, 235, "80%"), w(367, 235, "-12,345.02", 60),
            w(473, 235, "-70%")]


def test_cash_flow_heading_cannot_choose_the_third_quarter_only_column():
    page = q3()
    only, = page_cells({1: page}, 1, "20170930")
    assert only["role"] == "summary" and only["token"] == amount(-1234502)
    assert only["column"][0] == page[4].box()
    for idx, new in [(4, "\u672c\u62a5\u544a\u671f"), (4, "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u540c\u6bd4\u589e\u51cf"), (6, SHARE), (6, SHARE + "\u975e\u7ecf\u5e38"),
                     (6, SHARE + "(\u4e07\u5143)"), (9, "12,345.0"), (9, "-12,345.02%"), (9, "12,345")]:
        changed = list(page)
        changed[idx] = replace(changed[idx], value=new)
        assert not page_cells({1: changed}, 1, "20170930")
    for stray in [w(347, 235, "-", 5), w(427, 236, ")", 3), w(436, 235, "%", 4),
                  w(202, 193, "\u5355\u4f4d:\u4e07\u5143"), w(122, 192, "\u5907\u8003"), w(319, 157, "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b")]:
        assert not page_cells({1: page + [stray]}, 1, "20170930")
    with pytest.raises(DataQualityError):
        page_cells({1: page}, 1, "20171231")


def statement():
    return [w(200, 120, "\u5408\u5e76\u5229\u6da6\u8868"), w(263, 150, "\u5355\u4f4d:\u5143"),
            w(264, 180, "\u672c\u671f\u91d1\u989d"), w(405, 180, "\u4e0a\u671f\u91d1\u989d"), w(59, 218, "\u8425\u4e1a\u603b\u6536\u5165"),
            w(54, 260, PARENT, 105), w(258, 260, "23,451.19"), w(396, 260, "45,123.98")]


def test_issuer_scope_units_and_duration_are_required():
    page = statement()
    assert page_cells({1: page}, 1, "20180331")[0]["token"] == amount(2345119)
    assert not page_cells({1: page}, 1, "20180930")
    for idx, new in [(0, "\u6bcd\u516c\u53f8\u5229\u6da6\u8868"), (0, "\u5229\u6da6\u8868"), (1, "\u5355\u4f4d:\u7f8e\u5143"), (1, "\u5355\u4f4d:\u5343\u5143"),
                     (2, "\u4e0a\u5e74\u540c\u671f"), (3, "\u672c\u5e74"), (4, "\u94f6\u884c\u5b58\u6b3e"), (5, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"),
                     (5, PARENT + "(\u51c0\u4e8f\u635f\u4ee5\u5176\u4ed6\u53e3\u5f84)"), (5, PARENT + "(\u51c0")]:
        changed = list(page)
        changed[idx] = replace(changed[idx], value=new)
        assert not page_cells({1: changed}, 1, "20180331")
    for title in ("\u5408\u5e76\u672c\u62a5\u544a\u671f\u5229\u6da6\u8868", "\u5408\u5e76\u672c\u5b63\u5ea6\u5229\u6da6\u8868", "\u6bcd\u516c\u53f8\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868"):
        assert not page_cells({1: [replace(page[0], value=title)] + page[1:]}, 1, "20180930")
    cumulative = [replace(page[0], value="\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868")] + page[1:]
    assert page_cells({1: cumulative}, 1, "20180930")
    assert not page_cells({1: cumulative[:5] + [w(120, 225, "2018\u5e747-9\u6708")] + cumulative[5:]}, 1, "20180930")


def test_label_continuation_requires_a_complete_loss_explanation():
    label = w(50, 220, "1." + PARENT + "(\u51c0\u4e8f\u635f")
    items = [label, w(50, 235, "\u4ee5\u201c-\u201d\u53f7\u586b"), w(50, 250, "\u5217)")]
    assert not list(labels(items[:2]))
    assert list(labels(items)) == [("consolidated", items, False)]
    assert not list(labels(items + [items[1]]))


def test_only_the_cumulative_year_pair_matches_in_a_four_column_layout():
    years = []
    months = []
    intervals = []
    for i, x in enumerate((185, 269, 353, 437)):
        years.extend([w(x, 171, str(2019 - i % 2), 20), w(x + 21, 171, "\u5e74\u7b2c\u4e09\u5b63\u5ea6" if i < 2 else "\u5e74\u524d\u4e09\u5b63\u5ea6")])
        intervals.append(w(x + 8, 184, "(7-9" if i < 2 else "(1-9"))
        months.append(w(x + 9, 195, "\u6708)"))
    tail = [w(48, 259, PARENT, 114), w(196, 260, "2,222.22"), w(279, 260, "6,111.00"),
            w(365, 260, "-3,333.33"), w(453, 260, "4,444.44")]
    page = statement()[:2] + years + intervals + months + [statement()[4]] + tail
    item, = page_cells({1: page}, 1, "20190930")
    assert item["pattern"] == "four_periods" and item["token"] == amount(-333333)
    assert not page_cells({1: page}, 1, "20180930")
    for idx in (1, 2, 6, 8, 13, 16, 18):
        assert not page_cells({1: page[:idx] + page[idx + 1:]}, 1, "20190930")


def test_split_across_entities_requires_all_four_subcolumns_and_title():
    head = [w(220, 150, "\u5229\u6da6\u8868"), w(315, 170, "\u5355\u4f4d:\u5143"), w(228, 185, "\u672c\u671f\u91d1\u989d"), w(409, 185, "\u4e0a\u671f\u91d1\u989d"),
            w(180, 201, "\u5408\u5e76"), w(269, 201, "\u6bcd\u516c\u53f8"), w(365, 201, "\u5408\u5e76"), w(456, 201, "\u6bcd\u516c\u53f8")]
    page = head + [w(49, 229, "\u8425\u4e1a\u6536\u5165"), w(50, 260, PARENT, 102),
                   w(178, 260, "16,101.00"), w(266, 260, "8,850.25"),
                   w(363, 260, "9,950.88"), w(447, 260, "11,100.14")]
    item, = page_cells({1: page}, 1, "20160630")
    assert item["pattern"] == "split" and item["token"] == amount(1610100)
    for idx in range(8):
        assert not page_cells({1: page[:idx] + page[idx + 1:]}, 1, "20160630")


def test_parent_label_split_over_the_page_turn():
    before = statement()[:5] + [w(55, 701, PARENT[:-3], 98), w(251, 701, "4,525.60"), w(400, 701, "4,741.01")]
    after = [w(200, 36, "\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a"), w(55, 69, PARENT[-3:]), w(55, 85, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")]
    assert not page_cells({1: before}, 1, "20170331")
    assert not page_cells({1: before, 2: after}, 1, "20170331")
    current = [replace(after[0], value="\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a")] + after[1:]
    assert page_cells({1: before, 2: current}, 1, "20170331")[0]["continuation"] == after[1].box()
    assert not page_cells({1: before, 2: current[:-1]}, 1, "20170331")
    assert not page_cells({1: before, 2: current + [w(185, 69, "5,161.99")]}, 1, "20170331")


def test_only_separate_common_pages_with_one_firm_column_count():
    record = dict(token="a", raw=[[2, [6]], [6, [9]]], grade="one_column")
    prior = dict(locations=[[2, 14, "label", "summary", 0, "a", [[0, "a"]]]])
    cell = dict(page=6, token="a", role="consolidated")
    assert runner.combine(record, prior, [cell])["checked"] == "dual"
    assert runner.combine(record, prior, [dict(cell, page=2)])["checked"] == "insufficient"
    assert runner.combine(record, prior, [dict(cell, page=5)])["checked"] == "insufficient"
    assert runner.combine(record, prior, [dict(cell, role="summary")])["checked"] == "label"
    assert runner.combine(record, prior, [cell, dict(cell, token="b")])["checked"] == "conflict"
    assert runner.combine(dict(record, grade="column_conflict"), prior, [cell])["checked"] == "conflict"
    assert not runner.combine(record, prior, [cell])["separate"]


def test_a_malformed_page_cannot_become_evidence_or_disappear(monkeypatch):
    def render(file, first, last):
        assert last - first <= 2
        if first <= 2 <= last:
            raise ParseError()
        return {i: [w(40, 95, "ok")] for i in range(first, last + 1)}

    monkeypatch.setattr(runner, "geometry", render)
    pages, failures = runner.extract_pages("file", dict(selected=[4], pages=5), True)
    assert set(pages) == {1, 2, 3, 4, 5} and not pages[2] and failures == [2]
    selected, failed = runner.extract_pages("file", dict(selected=[4], pages=5), False)
    assert set(selected) == {2, 3, 4} and failed == [2]
    with pytest.raises(DataQualityError):
        runner.extract_pages("file", dict(selected=[2], pages=5), True)
