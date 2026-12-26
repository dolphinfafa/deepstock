"""Historical identities, missing flags and dated listing controls."""
from collections import Counter

import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_status_crosscheck as review


def test_historical_alias_and_changed_risk_do_not_fall_back():
    counts = Counter()
    old = ("1", "1")
    new = ("0", "0")
    assert review.choose("001872.SZ", "20181225", new, old, counts) == old
    assert review.choose("001872.SZ", "20181226", new, old, counts) == new
    assert review.choose("001914.SZ", "20191213", new, None, counts) is None
    assert counts["overlap"] == counts["different"] == 2
    assert counts["strict_missing_alternative_present"] == 1
    with pytest.raises(DataQualityError):
        review.choose("601399.SH", "20130502", new, old, counts)


def test_daily_cross_preserves_absence_blanks_and_disagreement_directions():
    original = np.array([0, 0, 1, 2, 0, 0, 2], dtype=np.uint8)
    second = np.array([0, 1, 3, 2, 2, 3, 3], dtype=np.uint8)
    assert review.cross(original, second) == dict(unknown_absent=1, unknown_blank=1, normal_warning=1,
                                                 warning_normal=1, unknown_normal=1, unknown_warning=1,
                                                 warning_warning=1)
    with pytest.raises(DataQualityError):
        review.cross(original, second[:-1])


def test_half_open_lifetime_and_month_end_anniversary(monkeypatch):
    days = ["20190103", "20200102", "20200103"]
    names = [{"list_date": "20190103"}, {"list_date": "20181201"}]
    first, stop = np.array([0, 0]), np.array([3, 1])
    monkeypatch.setattr(review, "calendar_slots", lambda _: {0: "month_end", 1: "month_end", 2: "month_end"})
    baseline = np.array([[0, 1], [2, 1], [1, 0]], dtype=np.uint8)
    risk = np.array([[2, 3], [0, 3], [2, 3]], dtype=np.uint8)
    trade = np.array([[3, 2], [0, 3], [3, 3]], dtype=np.uint8)
    masks, flags, market, diffs, controls = review.timeline(days, names, first, stop, baseline, risk, trade)
    assert masks["listed"].sum() == 4 and masks["listing_day"].sum() == 1
    assert masks["mature_month_end"].sum() == 1 and not masks["unknown_other"].any()
    assert flags["unknown_listing"] == {"unknown_normal": 1}
    assert market["listed"] == {"trade": 2, "absent": 1, "halt": 1}
    assert diffs.sum() == controls["disputed_days"] == controls["issuers"] == 1


def test_missing_response_and_alias_lifetime_are_counted(monkeypatch):
    days = ["20181224", "20181225", "20181226"]
    rows = {"000022.SZ": {"20181224": ("1", "0"), "20181225": ("0", ""), "20181227": ("0", "1")},
            "001872.SZ": {"20181225": ("1", "0"), "20181226": ("1", "1")}}
    monkeypatch.setattr(review, "history", lambda target, code, saved, counts: rows[code])
    risk, trade, details = review.secondary(None, days, [{"ts_code": "001872.SZ"}], [1], [3],
                                           dict(responses={}, counts={}))
    assert risk.tolist() == [[0], [1], [3]] and trade.tolist() == [[0], [2], [3]]
    assert details["extra"] == {"outside_lifetime": 1, "outside_sessions": 1}
    assert details["aliases"]["different"] == 1

def test_spells_split_on_code_and_prevent_future_status_fill():
    days = ["20181224", "20181225", "20181226", "20181227", "20181228"]
    names = [dict(ts_code="001872.SZ")]
    shape = (len(days), 1)
    state = np.ones(shape, dtype=np.uint8)
    primary = np.ones_like(state)
    risk = np.zeros_like(state)
    trading = np.zeros_like(state)
    active = state.astype(bool)
    empty = ~active
    masks = dict(listed=active, mature_month_end=empty, listing_day=empty, unknown_other=empty)
    packet = review.timeline_checks(days, names, state, primary, risk, trading, masks, empty, {})
    assert [v["length"] for v in packet["spans"]] == [2, 3]
    assert review.outline(packet)["exceptions"]["all"]["days"] == 5
    assert review.outline(packet)["exceptions"]["trade_missing"]["alias_days"] == 2
    assert review.adjacent(days, names, state, primary, risk, trading, 1, 0, "001872.SZ") is None
    risk[3] = 2
    trading[3] = 3
    packet = review.timeline_checks(days, names, state, primary, risk, trading, masks, empty, {})
    assert [v["length"] for v in packet["spans"]] == [2, 1, 1]


def test_missing_is_separate_from_an_opposing_flag():
    days = ["20181224", "20181225", "20181226"]
    names = [dict(ts_code="000001.SZ")]
    state = np.array([[1], [2], [1]], dtype=np.uint8)
    primary = np.array([[1], [0], [2]], dtype=np.uint8)
    risk = np.array([[3], [3], [0]], dtype=np.uint8)
    trading = np.array([[2], [3], [1]], dtype=np.uint8)
    masks = dict(listed=state > 0, mature_month_end=primary == 0, listing_day=state == 0, unknown_other=primary == 0)
    notices = {("000001.SZ", days[1]): dict(assessment="new", document_sha256="x", later_effective="")}
    data = review.timeline_checks(days, names, state, primary, risk, trading, masks, primary == 1, notices)
    report = review.outline(data)
    assert report["mature"]["primary"] == {"normal_unknown_warning": 1}
    assert report["mature"]["provider"] == {"warning_warning_absent": 1}
    assert report["exceptions"]["all"]["days"] == 3
    for tag in ("unknown", "quoted_as_halt", "inactive_as_traded", "risk_missing", "trade_blank", "risk_disagreement"):
        assert report["exceptions"][tag]["days"] == 1
