"""The activity audit uses no price fields and cannot infer a halt from absent data."""
from datetime import date, timedelta
from types import SimpleNamespace

import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_activity as capture
from scripts import report_cn_activity_plan as plan


def test_immediate_controls_require_an_ordinary_quote_under_the_same_code():
    days = ["20181224", "20181225", "20181226", "20181227"]
    names = [dict(ts_code="001872.SZ", list_date="20000101"), dict(ts_code="000001.SZ", list_date=days[0])]
    state = np.array([[1, 6], [1, 1], [4, 1], [4, 5]])
    records = plan.select(days, names, state, np.zeros_like(state, dtype=bool), {2: "month_end"})
    assert records[0, 1]["first"] and records[0, 1]["prior"] is None
    assert records[2, 0]["prior"] is None and records[2, 0]["slot"] == "month_end"
    assert records[3, 0]["prior"] is None and records[3, 1]["prior"] == days[2]
    assert records[2, 1]["paired"] == days[3]
    bands = np.zeros_like(state, dtype=bool)
    bands[2, 1] = True
    result = plan.select(days, names, state, bands, {})
    assert result[2, 1]["band"] and result[3, 1]["prior"] is None
    assert result[1, 1]["kind"] == "control"


def test_request_runs_respect_gaps_and_caps():
    rows = [dict(symbol="000001.SZ", session=i, day=(date(2018, 1, 1) + timedelta(days=i)).strftime("%Y%m%d"))
            for i in range(14) if i != 11]
    groups = plan.sequences(rows[::-1])
    assert [len(t) for _, t in groups] == [10, 1, 2]
    with pytest.raises(DataQualityError):
        plan.sequences(rows + [rows[0]])
    with pytest.raises(DataQualityError):
        capture.request("000001.SZ", ["2021-01-01"])


def response(req, rows):
    return dict(request=req, status="0", sdk_sha256=capture.CLIENT, received_at="2026-12-26T15:00:00+00:00",
                columns=capture.FIELDS, rows=rows)


def test_activity_does_not_request_data_at_reserve(tmp_path, monkeypatch):
    fake = SimpleNamespace(disk_usage=lambda path: SimpleNamespace(free=12 * 2**30))
    monkeypatch.setattr(capture, "shutil", fake)
    with pytest.raises(DataQualityError, match="insufficient disk"):
        capture.read_one(tmp_path, "600000.SH", ["2012-01-04"], fetch=lambda req: pytest.fail("Unexpected request"))
    assert not (tmp_path / "native").exists()


def test_intraday_grid_and_blank_volume_are_checked_separately(tmp_path, monkeypatch):
    fake = SimpleNamespace(disk_usage=lambda path: SimpleNamespace(free=12 * 2**30 + 1))
    monkeypatch.setattr(capture, "shutil", fake)
    days = ["2011-12-30", "2012-01-04"]
    code = "600000.SH"
    req = capture.request(code, days)
    assert req["fields"] == "date,time,code,volume" and req["adjustflag"] == "3"
    assert len(capture.STAMPS) == 48 and capture.STAMPS[23:25] == ("1130", "1305")
    t = days[1]
    grid = [[t, "20120104" + h + "00000", "sh.600000", v]
            for h, v in [("0935", "0"), ("0940", ""), ("1500", "1000.00")]]
    data, sha = capture.read_one(tmp_path, code, days, fetch=lambda req: response(req, grid))
    assert data == {days[0]: {}, t: {"0935": 0, "0940": None, "1500": 1000}}
    assert capture.read_one(tmp_path, code, days, sha)[0] == data
    with pytest.raises(DataQualityError):
        capture.read_one(tmp_path, code, days, "b" * 64)
    for bad in [grid[::-1], [grid[0]] * 2, [[days[0], *grid[0][1:]]], [[t, "20120104121500000", req["code"], "0"]],
                [[t, grid[0][1], "sh.600001", "0"]], [[*grid[0][:-1], "-100"]], [[*grid[0][:-1], "0.5"]]]:
        with pytest.raises(DataQualityError):
            capture.validate(response(req, bad), req, days)
    with pytest.raises(DataQualityError):
        capture.validate(dict(response(req, grid), columns=["date", "time", "code", "close"]), req, days)
