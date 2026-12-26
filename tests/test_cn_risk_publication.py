"""Separate a directory stamp, status change, public minute and actual quote."""
from datetime import datetime

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_risk_publication as risk


@pytest.mark.parametrize("publication,stamp,label", [
    ("20200629", "", "earlier"), ("20200630", "", "date_only"), ("20200701", "", "later"),
    ("20200630", "2020-06-30T09:29+08:00", "before_open"),
    ("20200630", "2020-06-30T09:30+08:00", "before_close"),
    ("20200630", "2020-06-30T14:59+08:00", "before_close"),
    ("20200630", "2020-06-30T15:00+08:00", "at_or_after_close"),
])
def test_precisions(publication, stamp, label):
    assert risk.timing("20200630", publication, stamp) == label


@pytest.mark.parametrize("stamp", [
    "2020-06-29T20:01+08:00", "2020-06-30T20:01", "2020-06-30T20:01+00:00", "2020-06-30T00:24:45+08:00",
])
def test_date_and_offset_are_required(stamp):
    with pytest.raises(DataQualityError):
        risk.timing("20200630", "20200630", stamp)


def test_no_promotion_of_a_midnight_stamp_or_abbreviation():
    entry = dict(day="20200630", symbol="000001.SZ", old="ABC", new="*STABC", mature=False,
                 selection={"on": dict(day="20200630", path="a")}, prior_time="20200330",
                 notice="warning", controls=["normal", "normal", "warning"])
    ms = int(datetime(2020, 6, 30, 0, 0, 1, tzinfo=risk.CHINA).timestamp()) * 1000
    events = [dict(announcementTime=ms, secCode="000001", adjunctUrl=x) for x in ("a", "b")]
    result = risk.daily(entry, events)
    assert result["state"] == "next" and result["duplicates"] == 2
    assert not result["published_before_day"] and result["clock"] == "00:00:01"
    entry["old"] = "STABC"
    with pytest.raises(DataQualityError):
        risk.daily(entry, events)
    entry["controls"] = ["warning"] * 3
    assert risk.daily(entry, events)["state"] == "stable"
    with pytest.raises(DataQualityError):
        risk.daily(entry, events + events)


def test_second_halt_overrides_no_source():
    dates = ["a", "b", "c", "d", "e"]
    observed = risk.observed(dates, 1, ["quote", "halt", "halt", "quote", "quote"].__getitem__)
    assert observed == [["a", "quote"], ["b", "halt"], ["c", "halt"], ["d", "quote"]]
    assert risk.observed(dates, 1, lambda _: "missing")[-1] == ["e", "missing"]
    with pytest.raises(DataQualityError):
        risk.observed(dates, 0, lambda _: "quote")


def test_fixed_press_sources_include_conditional_and_later_material():
    sources = risk.references()
    assert len(sources) == 11 and len(risk.CLAUSES) == 13
    assert [v["symbol"] for v in sources if v["relative"] == "before_open"] == ["600074.SH", "600090.SH"]
    assert {v["evidence"] for v in sources if v["relative"] == "earlier"} == {
        "conditional", "prior_halt", "previous_name"}
