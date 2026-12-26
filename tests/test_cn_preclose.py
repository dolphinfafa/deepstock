"""Dated exchange controls, daily reference capture and ambiguity."""
from decimal import Decimal
from datetime import datetime, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_preclose as secondary

DAY = "20141205"
CODE = "600182.SH"


def test_higher_code_then_wrap_inside_exchange_without_reusing_cases():
    subset = {"600041.SH", "600042.SH", "002035.SZ"}
    blocked = subset | {"600043.SH"}
    pool = blocked | {"600045.SH", "600032.SH", "002034.SZ", "002036.SZ"}
    assert secondary.allocate(subset, pool, blocked) == [
        ["002035.SZ", "002036.SZ"], ["600041.SH", "600045.SH"], ["600042.SH", "600032.SH"]]
    with pytest.raises(DataQualityError):
        secondary.allocate(subset, pool, blocked | {"600045.SH"})


def packet(value):
    req = secondary.task(DAY, CODE)
    data = dict(request=dict(req), columns=list(secondary.FIELDS), status="0", sdk_sha256=secondary.CLIENT,
                received_at=datetime.now(timezone.utc).isoformat(),
                rows=[[req["start_date"], "sh.600182", value, "1", "0"]])
    return req, data


@pytest.mark.parametrize("raw,expected,tag", [
    ("1.0000", 100, "integer"), ("1.005", Decimal("100.5"), "fractional"),
    ("0", 0, "nonpositive"), ("-1", -100, "nonpositive"), ("", None, "missing"), (None, None, "missing")])
def test_exact_daily_reference(raw, expected, tag):
    req, doc = packet(raw)
    assert req["start_date"] == req["end_date"] == "2014-12-05"
    assert req["adjustflag"] == "3" and req["fields"] == "date,code,preclose,tradestatus,isST"
    assert secondary.check(doc, req, ("1", "0")) == (expected, tag)
    doc["rows"] = []
    assert secondary.check(doc, req, ("1", "0")) == (None, "empty")


@pytest.mark.parametrize("index,value", [(0, "2014-12-04"), (1, "sz.600182"), (2, "NaN"), (2, 1.0), (3, "0"), (4, "1")])
def test_changed_day_key_or_reference(index, value):
    req, doc = packet("0.01")
    doc["rows"][0][index] = value
    with pytest.raises(DataQualityError):
        secondary.check(doc, req, ("1", "0"))


def test_no_extra_requests_after_refusal_or_existing_receipt(tmp_path, monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setattr(secondary.shutil, "disk_usage", lambda _: SimpleNamespace(free=16 * 2**30))
    req, doc = packet("9.00")
    calls = []

    def fetch(task):
        calls.append(task)
        return doc

    first = secondary.receipt(tmp_path, req, ("1", "0"), fetch)
    assert secondary.receipt(tmp_path, req, ("1", "0"), fetch) == first
    assert len(calls) == 1
    doc["status"] = "7"
    failed = secondary.task("20141204", CODE)
    with pytest.raises(DataQualityError):
        secondary.receipt(tmp_path, failed, ("1", "0"), fetch)
    with pytest.raises(DataQualityError):
        secondary.receipt(tmp_path, secondary.task("20141203", CODE), ("1", "0"), fetch)
    assert len(calls) == 2 and (tmp_path / "stopped.json").exists()
    with pytest.raises(DataQualityError):
        secondary.task("20210104", CODE)
