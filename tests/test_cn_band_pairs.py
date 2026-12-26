"""Pairing cannot assume the new field, coverage or availability."""
from decimal import Decimal
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_band_pairs as pair

DAY = "20141205"


def payload(*, new=True):
    fields = ["ts_code", "trade_date", "up_limit", "down_limit"]
    sample = ["000001.SZ", DAY, 15.0, 12.92]
    if new:
        fields.insert(2, "pre_close")
        sample.insert(2, 13.123)
    return dict(code=0, data=dict(fields=fields, items=[sample]))


def test_reordered_schema_preserves_original_and_duplicates():
    base = pair.parse(json.dumps(payload(new=False)), DAY, extended=False)
    more = pair.parse(json.dumps(payload()), DAY, extended=True)
    assert more[0]["pre_close"] == Decimal("13.123")
    assert pair.identity(more) == pair.identity(base) != pair.identity(more * 2)
    more[0]["down_limit"] = Decimal("12.921")
    assert pair.identity(more) != pair.identity(base)
    assert pair.request(DAY).body["fields"] == "ts_code,trade_date,up_limit,down_limit,pre_close"
    with pytest.raises(DataQualityError):
        pair.request("20210104")


@pytest.mark.parametrize("change", ["empty", "partial", "refusal", "truncated", "session", "extra", "invalid"])
def test_reject_partial_or_out_of_scope(change):
    doc = payload()
    data = doc["data"]
    if change == "empty":
        data["items"].clear()
    if change == "partial":
        data["items"][0].pop()
    if change == "refusal":
        doc["code"] = -1
    if change == "truncated":
        data["has_more"] = True
    if change == "session":
        data["items"][0][1] = "20141208"
    if change == "extra":
        data["fields"][1] = "pre_close"
    if change == "invalid":
        data["items"][0][2] = True
    with pytest.raises(DataQualityError):
        pair.parse(json.dumps(doc), DAY, extended=True)
