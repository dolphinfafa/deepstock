import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_rule_boundaries as study


@pytest.mark.parametrize("stamp,result", [("20130419", "earlier"), ("20130426", "same"), ("20130427", "later")])
def test_announcement_date(stamp, result):
    assert study.relation(stamp, "20130426") == result


def test_precise_start_and_multiple_intervals():
    item = study.clocks("000820.SZ", ["09:30-10:31,11:18-14:57"])
    assert [r["seconds"] for r in item["periods"]] == [3, 10]
    assert [r["at_open"] for r in item["periods"]] == [True, False]
    for wrong in [["09:30-10:31"], ["09:31-10:31,11:18-14:57"], [None], ["09:30-09:30,11:18-14:57"]]:
        with pytest.raises(DataQualityError):
            study.clocks("000820.SZ", wrong)


def test_second_precision_does_not_release_a_recorded_delay():
    source = dict(symbol="000688.SZ", day="20130426", cutoff="20130426", offset=0)
    item = dict(source, publication="20130419", before_cut=True, on_cut=False,
                primary={"next_percent": 10}, later=dict(publication="20130426", terms="later_reminder", next_percent=10))
    calendar = dict(source, ordinary_at_cut=True, flags=["band", "delay"])
    rows = [dict(ts_code=source["symbol"], trade_date=source["day"], suspend_type="S", suspend_timing="09:30-10:31")]
    out = study.interpret(item, calendar, None, rows)
    assert out["issue"] == "delayed_open" and out["revision"]["day"] == "same"
    assert out["times"]["periods"][0]["seconds"] == 2 and not out["executable_change"]
    for wrong in [dict(calendar, offset=2), dict(calendar, flags=["band"]), dict(calendar, flags=["delay"])]:
        with pytest.raises(DataQualityError):
            study.interpret(item, wrong, None, rows)
    with pytest.raises(DataQualityError):
        study.interpret(dict(item, later=dict(item["later"], publication="20130427")), calendar, None, rows)


def test_following_day_percentage_requires_version_identity():
    base = dict(symbol="000672.SZ", day="20130426", cutoff="20130426", offset=0)
    item = dict(base, publication="20130419", before_cut=True, on_cut=False, primary={"next_percent": 5},
                later=dict(publication="20130426", terms="later_reminder", next_percent=10))
    entry = dict(base, ordinary_at_cut=True, flags=["band"])
    rows = [dict(ts_code=base["symbol"], trade_date=base["day"], suspend_type="S", suspend_timing="09:33-10:34")]
    out = study.interpret(item, entry, None, rows)
    assert out["revision"]["subsequent_change"] and out["issue"] is None
    assert item["primary"]["next_percent"] == 5 and out["at_cut"] == "earlier"
