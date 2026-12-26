"""The issuance check must not infer an auction limit from the first trade."""
from decimal import Decimal
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_first_listings as review


def test_both_ends_need_decimal_rounding():
    assert review.cents(Decimal("10.05")) == 1005
    assert review.labels(1106, 905, 1005) == "ordinary"
    assert review.labels(1105, 905, 1005) == "different"
    assert review.labels(1106, 904, 1005) == "different"
    assert review.residual(1106, 904, 1005) == "lower_half_fen"
    assert review.residual(10000000, 1, 1005) == "wide_pair"
    assert review.residual(10000000, 2, 1005) == "unexplained"
    assert review.labels(1206, 804, 1005) == "call"
    assert review.labels(1447, 643, 1005) == "full_day"
    assert review.labels(1447, 643, None) == "missing_reference"
    for v in (0, False, 12.345, "20", float("inf")):
        with pytest.raises(DataQualityError):
            review.cents(v)


def test_missing_or_repeated_issue_is_not_the_quote_reference():
    meta = dict(ts_code="000001.SZ", trade_date="20120420")
    bar = dict(meta, open=21, pre_close=10)
    limits = dict(meta, up_limit=11, down_limit=9)
    def compare(records):
        return review.comparison("000001.SZ", "20120420", bar, limits, records, "other")
    row = compare([])
    assert row["direction"] == "above" and row["from_quote"] == "ordinary" and row["issue_fen"] is None
    assert compare([("20120410", 1000)] * 2)["state"] == "multiple"
    out = compare([("20120410", 1100)])
    assert out["reference"] == "different" and out["from_issue"] == "different"
    assert not {"fill", "allowed", "order", "limit_known"}.intersection(out)
    limits["trade_date"] = "20120419"
    with pytest.raises(DataQualityError):
        compare([])


def test_subscription_day_and_listing_day_are_distinct():
    req = review.request(2020)
    assert req["params"]["end_date"] == "20201130"
    def parse(items, more=False):
        obj = dict(code=0, data=dict(fields=review.COLUMNS.split(","), items=items, has_more=more))
        return list(review.contents(json.dumps(obj).encode(), req))
    data = [["600001.SH", "20201008", "20201021", 11.15], ["300001.SZ", "20201008", "20201021", 1.2],
            ["600002.SH", "20201130", "20210104", 12.01], ["600003.SH", "20201130", None, 10]]
    assert parse(data) == [("600001.SH", "20201008", "20201021", 1115), None, None, None]
    with pytest.raises(DataQualityError):
        parse(data, more=True)
    with pytest.raises(DataQualityError):
        parse([["000002.SZ", "20201201", "20201215", 2.8]])
    with pytest.raises(DataQualityError):
        parse([["000002.SZ", "20201130", "20201015", 2.8]])
