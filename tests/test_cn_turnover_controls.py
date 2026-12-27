from copy import deepcopy

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_turnover_controls as c


def test_exchange_controls_wrap_without_replacement():
    cases = {"600010.SH": "rate", "600015.SH": "both", "000008.SZ": "invalid"}
    pool = {"600008.SH", "600019.SH", "000010.SZ"}
    assert c.match(cases, pool) == [["invalid", "000008.SZ", "000010.SZ"], ["rate", "600010.SH", "600019.SH"],
                                    ["both", "600015.SH", "600008.SH"]]
    with pytest.raises(DataQualityError):
        c.match(cases, pool - {"600008.SH"})
    with pytest.raises(DataQualityError):
        c.match(cases, pool | {"600010.SH"})


def test_query_only_selected_sessions_without_crossing_gap():
    days = ["20190506", "20190507", "20190508", "20190509", "20190510"]
    rows = [[days[i], "rate", "000003.SZ", "000004.SZ"] for i in (0, 1, 3, 4)]
    first, later = c.schedule(days, rows)
    assert len(first) == 2 and len(later) == 4
    assert [v for k, v in later if k == "000004.SZ"] == [[days[1]], days[3:]]
    with pytest.raises(DataQualityError):
        c.schedule(days, rows + rows[:1])
    with pytest.raises(DataQualityError):
        c.task("000003.SZ", ["20201231", "20210104"])


def test_status_date_and_adjustment_always_cross_checked():
    days = ["20190506", "20190507"]
    req = c.task("000003.SZ", days)
    source = dict(status="0", sdk_sha256=c.CLIENT, columns=c.FIELDS, request=req,
                  received_at="2026-12-26T23:40:00+00:00",
                  rows=[["2019-05-06", "sz.000003", "1.020", "4525", "0.00000", "3", "1", "0"]])
    flags = {k: ("1", "0") for k in days}
    values = c.verified(source, req, days, flags)
    assert values[days[0]] == ["1.020", "4525", "0.00000"] and values[days[1]] is None
    for col, value in [(0, "2019-05-08"), (1, "sz.000002"), (3, "1e6"), (5, "2"), (6, "0"), (7, "1")]:
        error = deepcopy(source)
        error["rows"][0][col] = value
        with pytest.raises(DataQualityError):
            c.verified(error, req, days, flags)
    with pytest.raises(DataQualityError):
        c.verified(dict(source, rows=source["rows"] * 2), req, days, flags)


def test_contradiction_never_a_secondary_zero():
    assert c.kind(c.HALT_CONFLICT, 0) is c.kind(c.QUOTE_CONFLICT, 0) is None
    assert c.kind(c.ZERO, 0) == "zero"
    assert c.kind(c.POSITIVE, c.RATE | c.TOTAL) == "both"
    with pytest.raises(DataQualityError):
        c.kind(c.POSITIVE, 0)
