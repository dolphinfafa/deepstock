import pytest

from deepstock.data.store import DataQualityError

from scripts.report_cn_monthly_listing_names import dates, document, inspect_history, pin


def history():
    sym, d = "600001.SH", "20150302"
    row = dict(ts_code=sym, start_date=d, end_date=None, ann_date=d, name="\u793a\u4f8b")
    review = dict(code=sym, symbol=sym, first=d, last=d, listings=1, length=1, primary="unknown", other="normal")
    return sym, d, [row], review


def test_listing_name_is_dated_not_assumed_public():
    fields = history()
    value = inspect_history(*fields)
    assert value["original"] == "unknown" and value["stated"] == fields[1]
    assert value["history"] == pin(fields[2]) and value["comparison"] == pin(fields[3])


def test_earlier_warning_is_a_control():
    d = "20200608"
    row = dict(ts_code="601399.SH", name="ST\u793a\u4f8b", start_date=d, end_date=None, ann_date="20200530")
    assert inspect_history(row["ts_code"], d, [row], None)["original"] == "warning"
    row["name"] = "\u793a\u4f8b"
    with pytest.raises(DataQualityError):
        inspect_history(row["ts_code"], d, [row], None)


@pytest.mark.parametrize("field,value", [
    ("start_date", None), ("start_date", "20150201"), ("name", ""), ("end_date", "20150301"),
    ("ann_date", None), ("ann_date", "20150303"), ("ann_date", "20150301"), ("ts_code", "600099.SH"),
])
def test_initial_name_or_clock_changed(field, value):
    args = history()
    args[2][0][field] = value
    with pytest.raises(DataQualityError):
        inspect_history(*args)


def test_duplicate_or_missing_baseline_is_not_repaired():
    sym, day, records, review = history()
    with pytest.raises(DataQualityError):
        inspect_history(sym, day, records + records, review)
    with pytest.raises(DataQualityError):
        inspect_history(sym, day, records, None)


def test_month_and_leap_day_are_inclusive():
    assert dates("2016-02-28", "2016-03-01") == {"2016-02-28", "2016-02-29", "2016-03-01"}


@pytest.mark.parametrize("start,stop", [
    ("2009-12-31", "2010-01-02"), ("2012-01-01", "2012-01-17"),
    ("2012-02-02", "2012-02-01"), ("2020-12-25", "2021-01-01"),
])
def test_day_scope(start, stop):
    with pytest.raises(DataQualityError):
        dates(start, stop)


def test_notice_title_never_establishes_open_or_status():
    row = ["600001", "finalpage/2010-01-01/12345678.PDF", "\u4e0a\u5e02\u516c\u544a\u4e66(\u5df2\u53d6\u6d88)", 1262304000000, 10, "a"]
    earlier = document(row, "600001", "20100104", [], {})
    assert earlier["prior"] and earlier["cancelled"] and earlier["opening_class"] is None
    assert not document(row, "600001", "20100101", [], {})["prior"]
    with pytest.raises(DataQualityError):
        document(row, "600001", "20100118", [], {})
    with pytest.raises(DataQualityError):
        document(row, "600001", "20100104", [], {row[1]: row})
