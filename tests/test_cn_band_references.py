"""Do not use a different price or another listing to fill missing evidence."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_band_references as r


def fixture():
    row = ["20180917", "000001.SZ", "unexplained", "inside", None, None, False, True, None]
    identity = dict(trade_date=row[0], ts_code=row[1])
    daily = dict(identity, open=10.5, pre_close=10.01)
    limits = dict(identity, up_limit=11, down_limit=9)
    before = dict(ts_code=row[1], close=10, trade_date="20180914")
    return row, daily, limits, before


def test_prior_match_does_not_replace_reported_basis():
    inputs = fixture()
    record = r.previous(*inputs, 1.1, 1.1)
    assert record["reference"] == "one_fen" and record["prior_method"] == "pct10"
    assert record["factor"] == "same" and record["method"] == "unexplained"
    assert r.previous(*inputs, 1.09, 1.1)["factor"] == "changed"
    assert r.previous(*inputs, 1.09, None)["factor"] == "absent"
    assert r.totals([record])["change_in_equality"] == 0
    assert inputs[1]["pre_close"] == 10.01


def test_no_substitute_for_a_gap_listing_or_other_ticker():
    row, daily, limits, before = fixture()
    assert r.previous(row, daily, limits, None, None, None)["reference"] == "unavailable"
    with pytest.raises(DataQualityError):
        r.previous(row, daily, limits, dict(before, ts_code="000002.SZ"), 1, 1)
    with pytest.raises(DataQualityError):
        r.previous(row, daily, limits, dict(before, trade_date=row[0]), 1, 1)
    row[6] = True
    assert r.previous(row, daily, limits, before, 1, 1)["reference"] == "listing"
    with pytest.raises(DataQualityError):
        r.previous(row, dict(daily, pre_close=10), limits, before, 1, 1)
