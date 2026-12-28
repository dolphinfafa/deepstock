"""Verify the public columns, immutable requests and exact decimal conventions."""
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError


from scripts.cn_monthly_third_feed import QUEUES, jobs, labels, mark, parse, path_for, pin, read, write


DAILY = jobs(3)[-1]
ROW = ["2014-03-11", "X", "10.20", "", "", "", "", "152", "", "1.10%"]
FIELDS = "\u65e5\u671f \u5f00\u76d8 \u6536\u76d8 \u6da8\u8dcc\u989d \u6da8\u8dcc\u5e45 \u6700\u4f4e \u6700\u9ad8 \u6210\u4ea4\u91cf(\u624b) \u6210\u4ea4\u91d1\u989d(\u4e07) \u6362\u624b\u7387".split()


def response(rows, **changed):
    packet = dict(code="cn_002564", status=0, hq=rows)
    return json.dumps([dict(packet, **changed)]).encode()


@pytest.mark.parametrize("stage,count", [(1, 4), (2, 16), (3, 18)])
def test_fixed_stages(stage, count):
    queue = jobs(stage)
    assert pin(queue) == QUEUES[stage] and queue == jobs(3)[:count] and len(queue) == count
    assert all(x[4].startswith("https://q.stock.sohu.com/") for x in queue)
    assert len({x[4] for x in queue}) == len(queue)


@pytest.mark.parametrize("wrong", [0, 4, "1", True, 1.0])
def test_no_extra_stages(wrong):
    with pytest.raises(DataQualityError):
        jobs(wrong)


def test_heading_verifies_code_and_units():
    def page(fields):
        text = "<title>ABC(002564)</title><table><tr>"+"".join("<td>"+f+"</td>" for f in fields)+"</tr></table>"
        return text.encode("gb18030")
    assert labels(page(FIELDS), "002564") == {}
    with pytest.raises(DataQualityError):
        labels(page(FIELDS), "000000")
    with pytest.raises(DataQualityError):
        labels(page(FIELDS[:-1]+["other"]), "002564")


def test_unknown_and_explicit_zero_rate_are_different():
    data = parse(response([ROW, ["2014-03-12", *ROW[1:9], "0.00%"], ["2014-03-13", *ROW[1:9], "-"]]), DAILY)
    assert data["20140311"]["close"] == mark("002564", "20140311", "close", 1020)
    assert data["20140311"]["rate"] == mark("002564", "20140311", "turnover", 110)
    assert data["20140312"]["printed_zero"] and data["20140312"]["rate"]
    assert data["20140313"]["rate"] is None and not data["20140313"]["printed_zero"]


@pytest.mark.parametrize("column,value", [(0, "2014-07-01"), (2, "10.2"), (2, "0.00"), (7, "-1"), (7, "0"),
                                          (7, "10.00"), (9, "1.1%"), (9, 1.10), (9, "1.10")])
def test_outside_range_or_wrong_quantity(column, value):
    row = list(ROW)
    row[column] = value
    with pytest.raises(DataQualityError):
        parse(response([row]), DAILY)


@pytest.mark.parametrize("change", [dict(status=False), dict(code="cn_000000"), dict(hq=[]), dict(hq=[ROW, ROW]),
                                    dict(hq=[ROW, ["2014-01-02", *ROW[1:]]]), dict(hq=[ROW[:9]])])
def test_invalid_or_duplicated_response(change):
    with pytest.raises(DataQualityError):
        parse(response([ROW], **change), DAILY)


def test_reopen_request_and_reject_drift(tmp_path):
    path = path_for(tmp_path, DAILY)
    raw = response([ROW])
    key = sha256(raw).hexdigest()
    stamp = "2026-12-28T01:15:00+00:00"
    path.mkdir(parents=True)
    write(path / "attempt.json", dict(job=DAILY, started=stamp))
    write(path / "receipt.json", dict(status=200, url=DAILY[-1], received=stamp, size=len(raw), body=key,
                                     mime="application/x-javascript"))
    source = path / (key+".bin")
    source.write_bytes(raw)
    assert read(tmp_path, DAILY)[0] == raw
    source.write_bytes(raw+b" ")
    with pytest.raises(DataQualityError):
        read(tmp_path, DAILY)
    with pytest.raises(DataQualityError):
        path_for(tmp_path, [*DAILY[:-1], "https://example.com"])
