import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_multiple_halts import OPEN, assess, clock, parse


def test_order_and_precision_remain_distinct():
    physical = "10:00-14:57,9:30-10:00"
    p = parse(physical)
    assert p["raw"] == physical and p["order"] == [1, 0] and p["reordered"]
    assert p["touching"] == 1 and p["covers"] and p["first"] == "minute"
    assert p["literal"][1]["start"] == OPEN and p["literal"][1]["left"] == "minute"
    assert parse("09:30:00-10:01")["first"] == "second"
    assert clock("9:30:03") == (OPEN+3, "second")
    assert not parse("09:30:01-10:31,11:18-14:57")["covers"]
    assert not parse("09:00-09:30,11:18-14:57")["covers"]
    assert parse("09:00-09:30,9:30-10:00")["covers"]


@pytest.mark.parametrize("raw", [
    "", None, 0, "10:30:00-", "-10:30", "9:30-9:30", "13:00-09:30", "24:00-25:10", "9:60-13:00",
    "9:30-10:00:60", "9:1-10:30", "9:30-10:35,", "9:30-10:01,9:31-11:10", "10:01-11:00,9:59-10:02",
    "9:30-10:00,09:30-10:00", "9:30-10:00,,10:45-11:00", "9:30-10:00-10:02", "9:30-10:00 ",
    "9:30-10:01\n", "9:30-10:01,10:30-", "9:30-10:01;10:31-14:57", "\uff19:30-10:30",
])
def test_never_silently_keeps_a_prefix(raw):
    with pytest.raises(DataQualityError):
        parse(raw)


def test_original_alias_is_time_bounded():
    r = dict(symbol="000043.SZ", day="20120131", kind="delayed_open", slot="month_end")
    entry = dict(ts_code="001914.SZ", trade_date=r["day"], suspend_type="S", suspend_timing="9:30-10:00")
    assert assess(r, [entry])["archive"] == "001914.SZ"
    with pytest.raises(DataQualityError):
        assess(dict(r, day="20191216"), [dict(entry, trade_date="20191216")])
    with pytest.raises(DataQualityError):
        assess(r, [dict(entry, ts_code="000022.SZ")])


def test_three_distinct_intervals_stay_withheld():
    r = dict(symbol="002703.SZ", day="20121102", kind="unknown_halt_timing", slot="sessions_2_to_5")
    timing = "09:30-10:31,10:31-13:02,13:42-14:57"
    entry = dict(ts_code=r["symbol"], trade_date=r["day"], suspend_type="S", suspend_timing=timing)
    result = assess(r, [entry])
    assert result["opening_withheld"] and len(result["parsed"]["literal"]) == 3
    assert result["parsed"]["literal"][-1]["start"] == 49320
    for entries in ([], [entry, entry], [dict(entry, suspend_type="H")], [entry, dict(entry, suspend_type="R")]):
        with pytest.raises(DataQualityError):
            assess(r, entries)
    with pytest.raises(DataQualityError):
        assess(dict(r, kind="delayed_open"), [entry])


def test_missing_clocks_are_not_zero():
    r = dict(symbol="000078.SZ", day="20150320", kind="unknown_halt_timing", slot="other")
    e = dict(ts_code=r["symbol"], trade_date=r["day"], suspend_type="S", suspend_timing="10:30:00-")
    assert assess(r, [e])["group"] == "open_end"
    empty = dict(e, suspend_timing=None)
    assert assess(r, [empty, dict(empty, suspend_type="R")])["parsed"] is None
    assert assess(dict(r, kind="halt_quote_conflict"), [empty])["group"] == "blank_single"
    with pytest.raises(DataQualityError):
        assess(r, [dict(e, suspend_timing="09:30-")])
