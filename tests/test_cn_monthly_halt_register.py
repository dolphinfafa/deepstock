import pytest

from deepstock.data.store import DataQualityError


from scripts import report_cn_monthly_halt_register as record


@pytest.mark.parametrize("code,day", [("001914.SZ", "20120131"), ("000043.SZ", "20191216"),
                                      ("000022.SZ", "20181226")])
def test_reject_wrong_date_for_code(code, day):
    with pytest.raises(DataQualityError):
        record.identity(code, day)


def test_listed_between_cutoff_and_dispute():
    weeks = {"20120405": ("20120330", 1, 501)}
    old = dict(symbol="000043.SZ", day="20120405", session=501, slot="first_session")
    item = record.schedule(old, weeks, {"001914.SZ": (501, 728, "20120405")})
    assert item["age"] == "future_listing" and item["first_listing"] and item["issuer"] == "001914.SZ"
    with pytest.raises(DataQualityError):
        record.schedule(old, weeks, {"001914.SZ": (500, 728, "20120405")})


@pytest.mark.parametrize("start,label", [("20130101", "mature"), ("20130102", "young"), ("20140102", "future_listing")])
def test_calendar_age(start, label):
    assert record.age_at(start, "20140101") == label


@pytest.mark.parametrize("minute,group", [(None, "unavailable"), (570, "early"), (629, "early"), (630, "at"),
                                          (631, "later"), (900, "later")])
def test_literal_start(minute, group):
    assert record.time_group(minute) == group


def test_closed_session_or_repeated_key():
    row = dict(symbol="002266.SZ", day="20130731")
    with pytest.raises(DataQualityError):
        record.keyed([row, row])
    with pytest.raises(DataQualityError):
        record.time_group(720)


def test_query_requires_exact_historical_keys(tmp_path):
    with pytest.raises(DataQualityError):
        record.report(tmp_path, symbol="001914.SZ")
    with pytest.raises(DataQualityError):
        record.report(tmp_path, symbol="000043.SZ", day="20120131", save=True)
