"""Integer rates at recorded endpoints and after the separate closing-volume comparison."""
from decimal import Decimal
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.capture_cn_turnover_auction import API, COLUMNS, ClosingRequest, parse
from scripts.capture_cn_turnover_intraday import STAMPS
from scripts.report_cn_indicator_controls import rate_match
from scripts.report_cn_turnover_auction import position, separate, volume_test
from scripts.report_cn_turnover_intraday import common, compare, locate, profile, shares
from scripts.report_cn_turnover_precision import amount_check, controls, digits, distance


@pytest.mark.parametrize("denominator", [1, 99, 25000, 1000000, 2000000, 833333303, 7000000000])
@pytest.mark.parametrize("rate", [0, 1, 101, 1234, 50000])
def test_rate_interval_exact_at_both_boundaries(denominator, rate):
    interval = shares(rate, denominator)
    for q in {q for b in interval for q in range(max(0, b - 2), b + 3)}:
        assert digits(q, denominator, rate)["inside"] == rate_match(q, rate, denominator)
        assert (interval[0] <= q <= interval[1]) == rate_match(q, rate, denominator)


def test_distinguish_inclusive_and_nearest_rounding():
    assert digits(1, 2000000, 0) == dict(tie=True, even=True, inside=True, half_up=False)
    assert digits(1, 2000000, 1) == dict(tie=True, even=False, inside=True, half_up=True)
    assert digits(3, 2000000, 2) == dict(tie=True, even=True, inside=True, half_up=True)
    assert common((1, 0), (0, 4)) is None
    assert common((13, 27), (27, 40)) == (27, 27)
    with pytest.raises(DataQualityError):
        shares(-1, 1)


@pytest.mark.parametrize(("bounds", "expected"), [
    (None, "no_common_quantity"), ((0, 9), "below_1455"), ((1, 10), "at_1455"),
    ((11, 12), "inside_last_bar"), ((20, 23), "at_1500"), ((22, 23), "above_1500"),
    ((9, 24), "both_endpoints"),
])
def test_interval_labels(bounds, expected):
    assert locate(bounds, 10, 20) == expected


def test_flat_final_and_negative():
    assert locate((10, 10), 10, 10) == "both_endpoints"
    with pytest.raises(DataQualityError):
        locate(None, 20, 10)


def example():
    row = ["20201023", "both", "600000.SH", "case", 1, 300, 1000000, 2000000, 111, 200, 1100000, 2200000]
    info = dict(trade_date=row[0], ts_code=row[2], close="1.10", free_share="50", turnover_rate_f="0.0400")
    secondary = ["1.11", "300", "0.030000"]
    series = {k: [110, 0] for k in STAMPS}
    series["1000"] = [110, 175]
    series["1500"] = [111, 125]
    closing = dict(trade_date=row[0], ts_code=row[2], close="1.11", vol=100, amount="111.00")
    return row, secondary, info, series, closing


def test_wrong_price_is_distinct_from_a_matching_turnover():
    row, daily, info, bars, auction = example()
    observed = compare(row, daily, info, bars)
    assert observed["bound"] == "inside_last_bar"
    assert observed["hits"]["close"] == list(STAMPS[:-1])
    assert not observed["hits"]["both"] and not observed["hits"]["complete"]
    assert profile([observed])["close"]["once"] == 0
    checked = separate(row, daily, info, bars, auction)
    assert checked["clean"] and checked["different"] and not checked["indicator_price"]
    assert checked["primary"]["remainder"]["both"] and not checked["secondary"]["total"]["both"]
    assert checked["secondary"]["remainder"]["position"] == "inside"


def test_missing_bars_and_auction_do_not_enter_complete_denominators():
    row, daily, info, bars, auction = example()
    del bars["1010"]
    observed = compare(row, daily, info, bars)
    assert not observed["grid"] and profile([observed])["complete_grids"] == 0
    assert "primary" not in separate(row, daily, info, bars, auction)
    assert separate(row, daily, info, bars, None)["absent"]
    auction["amount"] = None
    assert separate(row, daily, info, bars, auction)["partial"]


def test_occurrence_of_exactly_one_earlier_endpoint():
    row, daily, info, bars, auction = example()
    bars["1455"] = [110, 25]
    bars["1500"] = [111, 100]
    record = compare(row, daily, info, bars)
    assert record["hits"]["complete"] == ["1455"]
    assert profile([record])["complete"]["once"] == 1
    assert separate(row, daily, info, bars, auction)["same_last"]


def test_distinct_daily_volumes_and_invalid_remainders():
    row, daily, info, bars, auction = example()
    row[5] = 265
    checked = separate(row, daily, info, bars, auction)
    assert not checked["clean"] and checked["secondary"]["remainder"]["both"]
    assert checked["primary"]["remainder"]["position"] == "below"
    assert volume_test(100, 199, (0, 1), (0, 1))["remainder"] is None
    assert position(2, None) == "no_common"
    with pytest.raises(DataQualityError):
        separate(row, daily, info, bars, dict(auction, trade_date="20201022"))


def test_auction_request_does_not_use_minutes():
    req = ClosingRequest(API, dict(ts_code="600000.SH", trade_date="20201023"))
    assert req.body == dict(api_name="stk_auction_c", fields="ts_code,trade_date,close,vol,amount", params=req.params)
    data = dict(code=0, data=dict(fields=list(COLUMNS), items=[]))
    assert parse(json.dumps(data), req) is None
    data["data"]["items"] = [["600000.SH", "20201023", 1.01, 100, 101]]
    assert parse(json.dumps(data), req)["close"] == Decimal("1.01")
    for key, value in (("has_more", True), ("items", data["data"]["items"] * 2), ("fields", ["vol"])):
        with pytest.raises(DataQualityError):
            parse(json.dumps(dict(data, data=dict(data["data"], **{key: value}))), req)
    with pytest.raises(DataQualityError):
        parse(json.dumps(dict(code=2002)), req)
    with pytest.raises(DataQualityError):
        _ = ClosingRequest("stk_mins", req.params).body
    with pytest.raises(DataQualityError):
        _ = ClosingRequest(API, dict(req.params, trade_date="20210104")).body


@pytest.mark.parametrize(("field", "bad"), [(0, "600001.SH"), (1, "20201022"), (2, -1), (3, True), (4, "x")])
def test_unexpected_input(field, bad):
    req = ClosingRequest(API, dict(ts_code="600000.SH", trade_date="20201023"))
    row = ["600000.SH", "20201023", 1.01, 100, 101]
    row[field] = bad
    with pytest.raises(DataQualityError):
        parse(json.dumps(dict(code=0, data=dict(fields=COLUMNS, items=[row]))), req)


@pytest.mark.parametrize(("offset", "category"), [(0, "inside"), (1, "one"), (50, "half_lot"),
                                                  (51, "lot"), (100, "lot"), (101, "larger")])
def test_residual_magnitude(offset, category):
    assert distance(2000 + offset, (1990, 2000)) == category
    assert distance(1990 - offset, (1990, 2000)) == category


def test_alternate_same_day_issuer_may_fit():
    samples = dict(a=100, b=201, c=101)
    result = controls(400, (299, 300), "a", samples, "b")
    assert result == dict(own=True, alternatives=2, collisions=1, unique=False, peer=False)
    assert controls(400, (300, 300), "a", samples, "b")["unique"]
    with pytest.raises(DataQualityError):
        controls(400, (1, 2), "a", samples, "a")


def test_published_amount_and_rounded_share_count_are_distinct():
    flags = amount_check(1001, 105, 105100)
    assert flags["nearest_yuan"] and flags["back"] and not flags["exact"] and not flags["binary32"]
    assert flags["aligned"] and flags["band"] == "half_yuan"
    assert not amount_check(1001, 105, 105700)["back"]
    assert amount_check(100, 77, 7700)["binary32"]
    with pytest.raises(DataQualityError):
        amount_check(0, 1, 2)
