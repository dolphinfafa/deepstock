import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_shanghai_code import (
    BREAK, DAILY, INITIAL, NEW, OLD, ORG, TRANS_DAY, disclosure, name_record, pin, quoted, session,
)


@pytest.mark.parametrize("day,symbol", [(INITIAL, OLD), ("20180214", OLD), (TRANS_DAY, NEW), ("20201231", NEW)])
def test_public_code_is_separate_from_master(day, symbol):
    assert quoted(NEW, day, True) == symbol and disclosure(NEW, day, ORG) == symbol
    assert quoted(NEW, day, False) is None


@pytest.mark.parametrize("day", BREAK)
def test_halt_does_not_create_a_quote(day):
    assert quoted(NEW, day, False) is None
    with pytest.raises(DataQualityError):
        quoted(NEW, day, True)


@pytest.mark.parametrize("new,old,day,change", [("001872.SZ", "000022.SZ", "20181225", "20181226"),
                                               ("001914.SZ", "000043.SZ", "20191213", "20191216")])
def test_unchanged_shenzhen_boundary(new, old, day, change):
    assert quoted(new, day, True) == old and quoted(new, change, True) == new


def test_prelisting_paper_and_nontradable_day():
    assert disclosure(NEW, "20120113", ORG) == OLD
    with pytest.raises(DataQualityError):
        quoted(NEW, "20120113", True)
    with pytest.raises(DataQualityError):
        disclosure(NEW, "20120113", "other")


def feed(day, status):
    item = dict(ts_code=NEW, trade_date=day)
    result = {f: [dict(item)] for f in DAILY}
    if status == "S":
        result["daily"] = []
        result["daily_basic"] = []
    result["suspend_d"] = [dict(item, suspend_type=status)] if status else []
    return result


def test_return_day_and_preceding_halt():
    row = session(TRANS_DAY, "month_end", feed(TRANS_DAY, "R"))
    assert row["symbol"] == NEW and not row["changed_values"]
    assert session(BREAK[0], "other", feed(BREAK[0], "S"))["symbol"] is None


@pytest.mark.parametrize("api", DAILY)
def test_reject_duplicate_or_wrong_provider_rows(api):
    rows = feed(TRANS_DAY, "R")
    rows[api][0]["ts_code"] = OLD
    with pytest.raises(DataQualityError):
        session(TRANS_DAY, "month_end", rows)
    rows[api][0]["ts_code"] = NEW
    rows[api] *= 2
    with pytest.raises(DataQualityError):
        session(TRANS_DAY, "month_end", rows)


def test_no_current_name_backfill():
    values = [dict(ts_code=NEW, name="\u6c5f\u5357\u5609\u6377", start_date=INITIAL, end_date="20180227", ann_date=INITIAL),
              dict(ts_code=NEW, name="\u4e09\u516d\u96f6", start_date=TRANS_DAY, end_date=None, ann_date="20180202")]
    meta = dict(history=pin(values), name=pin(values[0]["name"]), titles=[], stated=INITIAL, original="unknown")
    assert name_record(values, meta) == meta["history"]
    values[0]["name"] = values[1]["name"]
    with pytest.raises(DataQualityError):
        name_record(values, dict(meta, history=pin(values)))
