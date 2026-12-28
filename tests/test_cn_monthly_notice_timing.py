import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_monthly_notice_timing import (
    HISTORICAL, HOUR, NOTED, RESUME, clock, compare_grid, evidence, language, printed, regime,
)


@pytest.mark.parametrize("symbol,day,policy", [
    ("000001.SZ", "20120401", "sz_12_5"), ("000001.SZ", "20120802", "sz_transition"),
    ("600001.SH", "20120620", "sh_12_8"),
])
def test_policy_is_bounded_by_review(symbol, day, policy):
    assert regime(symbol, day) == policy


@pytest.mark.parametrize("symbol,day", [
    ("000001.SZ", "20120228"), ("000001.SZ", "20120804"), ("000001.SZ", "20120712"),
    ("600001.SH", "20120801"), ("000001.XZ", "20120320"),
])
def test_no_rule_extension(symbol, day):
    with pytest.raises(DataQualityError):
        regime(symbol, day)


def sentence(day):
    return "\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8,\u8fde\u7eed\u505c\u724c,\u505c\u724c\u8d77\u59cb\u65e5:"+day+",\u6062\u590d\u4ea4\u6613\u65e5:"+day+","+HOUR


def test_duplicated_notice_and_parallel_headings_are_one_event():
    dated = sentence("2012-06-01")
    group = [[dated, "\u66f4\u6b63\u516c\u544a,"+HOUR], [dated, "\u52df\u96c6\u8d44\u91d1\u8865\u5145\u6d41\u52a8\u8d44\u91d1\u5f52\u8fd8\u8fdb\u5c55,"+HOUR]]
    assert language(group, "20120601") == dict(dates=True, correction=True, concurrent=2, unique=3)


@pytest.mark.parametrize("words", [
    [["\u590d\u724c"]], [[HOUR]], [[sentence("2012-04-23")]], [[sentence("2012-06-01"), "\u5176\u4ed6,"+HOUR]],
])
def test_missing_or_contradictory_evidence(words):
    with pytest.raises(DataQualityError):
        language(words, "20120601")


def test_printed_event_and_code_are_on_first_page():
    first = "*ST\u7d22\u8299 000662 \u80a1\u7968\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8"
    assert printed("000662.SZ", [first, RESUME]) == dict(code=True, event=True, historical_name=True, restart=True)
    with pytest.raises(DataQualityError):
        printed("000662.SZ", ["\u5c01\u9762", first])
    with pytest.raises(DataQualityError):
        printed("000663.SZ", [first])


def proposal(symbol="002070.SZ", day="20120801", dates=True, historical=False, parallel=False, conflict=False):
    memo = dict(page_day=day, dates=dates, correction=parallel)
    views = dict(code=True, event=True, historical_name=historical, restart=False)
    old = dict(day=day, symbol=symbol, notice=dict(conflict=conflict, headline=False), opening_withheld=True)
    return evidence(symbol, day, memo, dict(issued=day, views=views), old)


def test_duration_never_establishes_second_precision():
    row = proposal()
    assert row["period"] == dict(start=34200, end=37800, start_seconds=False, end_seconds=False)
    assert row["supplemental"] == NOTED and not row["issuer_restart"]
    assert proposal("000662.SZ", "20120802", False, True)["supplemental"] == HISTORICAL
    assert proposal("000594.SZ", "20120601", parallel=True)["basis"] == "concurrent"


@pytest.mark.parametrize("fields", [
    dict(dates=False), dict(conflict=True), dict(parallel=True),
    dict(symbol="000662.SZ", day="20120802", dates=False),
])
def test_an_exception_is_specific_to_one_record(fields):
    with pytest.raises(DataQualityError):
        proposal(**fields)


@pytest.mark.parametrize("minute,prior,conflict", [(630, 0, False), (631, 0, False), (601, 1, True)])
def test_volume_compared_only_after_proposal(minute, prior, conflict):
    receipt = dict(positive=hex(1 << (minute-570)))
    old = clock([], receipt, minute)
    result = compare_grid(old, receipt, proposal())
    assert result["before"] == prior and result["conflict"] is conflict
    assert old["points"] == []


def test_absent_and_changed_grid():
    assert compare_grid(None, None, proposal()) is None
    with pytest.raises(DataQualityError):
        compare_grid(None, {}, proposal())
    with pytest.raises(DataQualityError):
        compare_grid(clock([], {}, None), dict(positive="0x1"), proposal())
