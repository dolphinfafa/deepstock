"""Dated clauses cannot repair an earlier publication gap, even when the action is known today."""
from collections import Counter

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_listing_clauses as loc
from scripts import report_cn_listing_dates as dated


@pytest.mark.parametrize("event,term,text", [
    ("start", "suspension_order", "\u51b3\u5b9a\u516c\u53f8\u80a1\u7968\u81ea2010\u5e743\u67089\u65e5\u8d77\u6682\u505c\u4e0a\u5e02"),
    ("start", "start_label", "\u6682\u505c\u4e0a\u5e02\u8d77\u59cb\u65e5:2010\u5e743\u67089\u65e5"),
    ("start", "history", "\u516c\u53f8\u80a1\u7968\u4e8e2010\u5e743\u67089\u65e5\u88ab\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240\u5b9e\u65bd\u6682\u505c\u4e0a\u5e02"),
    ("resumption", "effective_return", "\u516c\u53f8A\u80a1\u80a1\u7968\u83b7\u51c6\u4e8e2010\u5e743\u67089\u65e5\u8d77\u5728\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240\u6062\u590d\u4e0a\u5e02\u4ea4\u6613"),
    ("resumption", "first_day", "\u516c\u53f8\u80a1\u7968\u6062\u590d\u4e0a\u5e02\u7684\u7b2c\u4e00\u4e2a\u4ea4\u6613\u65e5(2010\u5e743\u67089\u65e5)"),
    ("delisting_trading", "exit_trading", "\u4e0b\u4e00\u4e2a\u4ea4\u6613\u65e5(2010\u5e743\u67089\u65e5)\u8d77,\u516c\u53f8\u80a1\u7968\u8fdb\u5165\u9000\u5e02\u6574\u7406\u671f"),
    ("delisting_trading", "exit_trading", "\u516c\u53f8\u80a1\u7968\u8fdb\u5165\u9000\u5e02\u6574\u7406\u671f\u7684\u8d77\u59cb\u65e5:2010\u5e743\u67089\u65e5"),
    ("delisting", "removal_date", "\u6458\u724c\u65e5\u671f:2010\u5e743\u67089\u65e5"),
])
def test_reviewed_actions_require_the_full_effective_date_in_both_readings(event, term, text):
    rule = dict(event=event, clause=term, effective="20100309")
    assert loc.clause(rule, {"pdfium": text, "pypdf": text + "\u3002"})
    for variant in (text.replace("2010", "2011"), text.replace("2010\u5e74", ""), text + text.replace("9\u65e5", "19\u65e5")):
        with pytest.raises(DataQualityError):
            loc.clause(rule, {"pdfium": text, "pypdf": variant})
    with pytest.raises(DataQualityError):
        loc.clause({**rule, "event": "coverage_limit"}, {"pdfium": text, "pypdf": text})


@pytest.mark.parametrize("term,words", [
    ("suspension_order", "\u516c\u53f8\u80a1\u7968\u81ea2010\u5e743\u67089\u65e5\u8d77\u53ef\u80fd\u88ab\u6682\u505c\u4e0a\u5e02"),
    ("effective_return", "\u540c\u610f\u516c\u53f8\u63d0\u4ea4\u7684\u6062\u590d\u4e0a\u5e02\u7533\u8bf7,\u65e5\u671f\u4e3a2010\u5e743\u67089\u65e5"),
    ("exit_trading", "2010\u5e743\u67089\u65e5\u51b3\u5b9a\u7ec8\u6b62\u4e0a\u5e02,\u6700\u540e\u4ea4\u6613\u65e5\u9884\u8ba1\u8fdb\u5165\u9000\u5e02\u6574\u7406\u671f"),
    ("removal_date", "\u7ec8\u6b62\u4e0a\u5e02\u51b3\u5b9a\u65e5\u671f:2010\u5e743\u67089\u65e5"),
])
def test_word_and_day_alone_are_not_a_dated_clause(term, words):
    assert not loc.dates(words, term)


def test_full_table_retains_the_intrinsic_conflict_and_distinct_confirmations():
    rows, keys = loc.choices(), loc.intervals()
    assert len(rows) == 139 and Counter(r["event"] for r in rows.values()) == {
        "start": 74, "resumption": 47, "delisting": 4, "delisting_trading": 14}
    assert rows[loc.CONFLICT]["clause"] == "suspension_order"
    extra = loc.related(keys)
    assert extra.keys().isdisjoint(rows)
    clocks = dated.clocks(keys, rows, extra)
    assert clocks[22] == {"published": "20070511", "strict": "20100105",
                          "supplemented": "20080425", "stop": "20100921"}
    assert sum(v["stop"] is None for v in clocks.values()) == 9
    with pytest.raises(DataQualityError):
        loc.validate(list(rows.values())[:-1], keys)
    with pytest.raises(DataQualityError):
        loc.validate([*rows.values(), rows[loc.CONFLICT]], keys)
    for field, value in (("source", "https://elsewhere.example/x.pdf"), ("event", "coverage_limit"),
                         ("effective", "20060511"), ("publication", "20060511"), ("page", "0")):
        copies = dict(rows)
        copies[loc.CONFLICT] = {**copies[loc.CONFLICT], field: value}
        with pytest.raises(DataQualityError):
            loc.validate(list(copies.values()), keys)


def test_publication_day_and_earlier_days_stay_open_and_zero_sessions_stay_visible():
    days = ["20100104", "20100105", "20100106", "20100107", "20100108"]
    keys = [["000123.SZ", "20100104", "20100107", "resumption"]]
    known = {0: dict(published="20100105", strict="20100105", supplemented="20091230", stop="20100104")}
    data = dated.explain(keys, known, days, {0: "first_session", 1: "sessions_2_to_5"}, {"000123.SZ": days[0]})
    assert data["timing"]["all"] == dict(sessions=5, unaffected=3, no_absence=2, total=3,
                                        prior=1, same_day=1, unpublished=1, with_notes=3)
    assert data["timing"]["month_end"]["total"] == 0
    assert data["gaps"] == [[days[0], "000123.SZ", "first_session", "unpublished", True],
                            [days[1], "000123.SZ", "sessions_2_to_5", "same_day", True]]
    assert data["calendar"][days[-2]] == ["other", 0, 0, 0]
    assert data["ends"] == {"resumption/before": 1}


def test_press_does_not_supply_an_earlier_official_publication():
    from scripts import report_cn_listing_clock as timing
    rows = timing.references()
    assert len(rows) == 5
    assert Counter(timing.press(r["press_minute"], r["effective"]) for r in rows) == {
        "prior_day": 4, "same_before_0930": 1}
    assert timing.press("2018-07-13T09:30+08:00", "20180713") == "same_later"
    for stamp in ("2018-07-13T06:56", "2018-07-13T06:56+00:00", "2018-07-14T06:56+08:00"):
        with pytest.raises(DataQualityError):
            timing.press(stamp, "20180713")
    s = "\u81ea2019\u5e744\u670829\u65e5\u81f3\u76ee\u524d\u4ecd\u5728\u505c\u724c\u4e2d,\u5c1a\u672a\u6536\u5230\u662f\u5426\u88ab\u5b9e\u65bd\u6682\u505c\u4e0a\u5e02\u7b49\u76f8\u5173\u901a\u77e5"
    timing.language({"pdfium": ["", s], "pypdf": ["", s]}, "000939.SZ")
    with pytest.raises(DataQualityError):
        timing.language({"pdfium": ["", s], "pypdf": [s, ""]}, "000939.SZ")


def test_prior_halt_and_calendar_control_are_different_sets_of_sessions():
    from scripts.report_cn_listing_clock import scope
    days = ["20120426", "20120427", "20120502", "20120503", "20120504", "20120507", "20120508"]
    slots = {1: "month_end", 2: "first_session", **dict.fromkeys(range(3, 7), "sessions_2_to_5")}
    lead, monthly = scope(days, slots, "20120426", "20120507")
    assert lead == [0, 1, 2, 3, 4] and monthly == [1, 2, 3, 4, 5, 6]
    with pytest.raises(DataQualityError):
        scope(days, slots, "20120507", "20120507")
