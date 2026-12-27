"""Isolate historical publication sensitivities from listing observations."""
from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_listing_clock import references
from scripts.report_cn_listing_dates import SLOTS
from scripts.report_cn_listing_press import EXTRA, local_time, press_by_start, resolve, sensitivity


def case():
    day, symbol = "20180713", "000693.SZ"
    key = (symbol, day)
    starts = [dict(symbol=symbol, effective=day, day_state="missing", position=None, press="same_before_0930")]
    detail = dict(intervals=[[0, symbol, day, "20200101"]], calendar={day: ["other", 0, 1, 0]},
                  gaps=[[day, symbol, "other", "same_day", False]])
    dates = [dict(published=day, strict=day, supplemented=day)]
    return detail, dates, {}, {key: press_by_start(references(), EXTRA)[key]}, starts


def test_matched_records_retain_time_precision_and_version():
    both = press_by_start(references(), EXTRA)
    assert len(both) == 5
    assert both["000693.SZ", "20180713"] == dict(original="20180713", yicai="20180712", nbd="20180712")
    assert local_time(EXTRA["yicai"]["published"], "seconds").second == 15
    assert EXTRA["nbd"]["updated"] == "2019-01-23T01:17+08:00"
    assert EXTRA["yicai"]["updated"] is None
    assert all(not r["contemporaneous_copy"] for r in EXTRA.values())


@pytest.mark.parametrize("stamp", ["2018-07-12T18:35", "2018-07-12T18:35:15+08:00", "2018-07-12T18:35+01:00"])
def test_clock(stamp):
    with pytest.raises(DataQualityError):
        local_time(stamp, "minutes")


@pytest.mark.parametrize(("field", "value"), [
    ("symbol", "000545.SZ"), ("effective", "20180712"), ("event", "possible_halt"),
    ("contemporaneous_copy", True), ("updated", "2018-07-12T18:35+08:00"),
])
def test_wrong_notice(field, value):
    extra = deepcopy(EXTRA)
    extra["nbd"][field] = value
    with pytest.raises(DataQualityError):
        press_by_start(references(), extra)


def test_two_press_records_one_absence_and_no_change_in_base():
    data = case()
    old = deepcopy(data)
    rows = resolve(*data)
    assert data == old
    assert rows[0]["prior_media"] == ["nbd", "yicai"]
    assert rows[0]["issuer_note"] is None and rows[0]["strict"] == "20180713"
    timing = {k: dict(total=int(k in {"other", "all"}), prior=0, with_notes=0, sessions=1)
              for k in (*SLOTS, "all")}
    summary = sensitivity(timing, rows)
    assert summary["month_end"]["both"] == 0
    assert summary["all"] == dict(total=1, sessions=1, strict=0, original_press=0,
                                  issuer_only=0, plus_yicai=1, plus_nbd=1, both=1, supplement_only=1)


def test_issuer_note_and_timestamp_conflict():
    dates = [dict(published="20091201", strict="20100106", supplemented="20080430")]
    day = "20100104"
    detail = dict(intervals=[[0, "000156.SZ", "20060413", "20110101"]], calendar={day: ["other", 0, 0, 1]},
                  gaps=[[day, "000156.SZ", "other", "unpublished", True]])
    rows = resolve(detail, dates, {"000156.SZ": ["20060413", "20080430"]}, {}, [])
    assert rows[0]["issuer_note"] == "20080430" and rows[0]["prior_media"] == []
    assert rows[0]["status"] == "unpublished" and rows[0]["original"] < day < rows[0]["strict"]


@pytest.mark.parametrize("kind", ["duplicate", "ambiguous", "empty", "timing", "position", "trade", "changed"])
def test_reject_changed_history(kind):
    data = case()
    detail, dates, _, _, clocks = data
    if kind == "duplicate":
        detail["gaps"] *= 2
    if kind == "ambiguous":
        detail["intervals"] *= 2
    if kind == "empty":
        detail["gaps"].clear()
    if kind == "timing":
        dates[0]["strict"] = "20180712"
    if kind == "position":
        detail["gaps"][0][2] = detail["calendar"]["20180713"][0] = "sessions_2_to_5"
        clocks[0]["position"] = 1
    if kind == "trade":
        clocks[0]["day_state"] = "traded"
    if kind == "changed":
        clocks[0]["press"] = "prior_day"
    with pytest.raises(DataQualityError):
        resolve(*data)
