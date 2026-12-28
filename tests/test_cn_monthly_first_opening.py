import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_monthly_first_opening import activity, check_day, clocks, pin, previous


SYMBOL = "000001.SZ"
CUT = "20120731"
DAY = "20120801"


def source():
    state = dict(quote=True, open=True, volume=True, limit=True, halt=False)
    window = dict(cutoff=CUT, offset=1, previous_session=CUT, reason="mature_quoted", at_cutoff=state.copy(),
                  prior=state, date=dict(quote=True, open=False))
    master = dict(ts_code=SYMBOL, list_date="20110801")
    bar = dict(ts_code=SYMBOL, trade_date=CUT, vol=2, close=1)
    return window, master, bar


def test_previous_bar_uses_cutoff_clock():
    assert previous(DAY, CUT, *source())["listing_age"] == 365


@pytest.mark.parametrize("index,key,value", [
    (0, "previous_session", DAY), (0, "reason", "halted"), (0, "prior", dict(volume=False)),
    (1, "ts_code", "000002.SZ"), (1, "list_date", "20110802"),
    (2, "trade_date", DAY), (2, "vol", 0), (2, "close", 0),
])
def test_invalid_cutoff_date_age_volume_or_quote(index, key, value):
    items = source()
    items[index][key] = value
    with pytest.raises(DataQualityError):
        previous(DAY, CUT, *items)


def input_rows(delayed):
    kind = "delayed_open" if delayed else "halt_quote_conflict"
    item = dict(symbol=SYMBOL, day=DAY, window=source()[0], time=None if delayed else dict(bounded=True),
                kind=kind, timing=True, band=False)
    tag = dict(symbol=SYMBOL, issuer=SYMBOL, day=DAY, cutoff=CUT, offset=1, ordinary_at_cut=False,
               flags=["delay" if delayed else "dispute"])
    events = [dict(ts_code=SYMBOL, suspend_type="S", suspend_timing="09:30-10:30" if delayed else None)]
    now = dict(ts_code=SYMBOL, trade_date=DAY, open=12, vol=10)
    return item, tag, events, now


@pytest.mark.parametrize("delayed", [True, False])
def test_reported_and_inferred_times_remain_separate(delayed):
    rows = input_rows(delayed)
    value = check_day(*rows)
    assert bool(value["original_time"]) == delayed and not value["ordinary"]
    rows[2].append(rows[2][0])
    with pytest.raises(DataQualityError):
        check_day(*rows)


@pytest.mark.parametrize("delayed,text", [(True, None), (True, "09:30-10:00"), (False, "09:30-10:30")])
def test_changed_suspension_record(delayed, text):
    rows = input_rows(delayed)
    rows[2][0]["suspend_timing"] = text
    with pytest.raises(DataQualityError):
        check_day(*rows)


def example(periods):
    item, *_ = input_rows(False)
    info = dict(primary=dict(first=631, positive=10, interior=[], robust=False, receipt="a"),
                alternate=None, grid="partial", daily_equal=True, alternate_primary=False,
                alternate_secondary=False, cutoff=CUT, offset=1, age="mature")
    old = dict(symbol=SYMBOL, day=DAY, location="opening_minute" if periods else "unknown", periods=periods,
               opening_withheld=True, historical_delivery_verified=False, observations=info, basis="calendar_only")
    item["time"] = dict(source=pin(old), bounded=bool(periods), grid="partial")
    return old, item


def test_incomplete_grid_retains_proposed_minute():
    periods = [dict(start=34200, end=37800, start_seconds=False, end_seconds=False)]
    old, row = example(periods)
    result = clocks(old, row, None, None)
    assert result["periods"] == periods and result["alternate"] is activity(None) is None
    assert result["grid"] == "partial" and result["primary"]["first"] == 631
    with pytest.raises(DataQualityError):
        clocks(old, row, {}, None)


def test_unbounded_case_cannot_borrow_comparison():
    old, row = example([])
    with pytest.raises(DataQualityError):
        clocks(old, row, None, None)
    rule = dict(parent=pin(old), opening_withheld=True, input_approved=False, scenario=dict(start=34200))
    with pytest.raises(DataQualityError):
        clocks(old, row, rule, None)
