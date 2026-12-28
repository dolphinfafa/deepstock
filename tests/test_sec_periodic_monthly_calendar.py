import pytest

from deepstock.data.store import DataQualityError

from datetime import date, datetime, timedelta

from scripts import report_sec_periodic_monthly_calendar as study


def test_xnys_2024_holidays_and_partial_session():
    cal = study.calendar()
    assert sum(v["sessions"] for v in cal) == 252
    assert cal[2]["day"] == "2024-03-28" and cal[2]["following"] == "2024-04-01T13:00:00+00:00"
    assert cal[10]["day"] == "2024-11-29" and cal[10]["close"] == "2024-11-29T18:00:00+00:00"
    assert cal[11]["following"] is None and cal[11]["day"] == "2024-12-31"


@pytest.mark.parametrize("unit,before,end,close,following", [
    ("cutoff", True, True, True, True),
    ("cutoff", False, False, True, True),
    ("close", True, False, True, True),
    ("close", False, False, False, True),
    ("following", True, False, False, True),
    ("following", False, False, False, False),
])
def test_equality_with_each_boundary_is_too_late(unit, before, end, close, following):
    cal = study.calendar()
    stamp = datetime.fromisoformat(cal[10][unit]) - timedelta(microseconds=int(before))
    row = study.classify(cal, stamp, 11)
    assert [row[k] for k in ("by_end", "by_close", "by_next")] == [end, close, following]
    assert row["first"] == (11 if end else 12)
    assert row["following"] == (11 if following else None)


def test_no_january_following_lookup_or_early_8k_artifact():
    cal = study.calendar()
    later = study.classify(cal, datetime.fromisoformat(cal[-1]["cutoff"]), 12)
    assert later["first"] is None and later["close"] == 12 and later["by_next"] is None
    assert later["relative"] == "outside"
    early = study.classify(cal, datetime.fromisoformat(cal[0]["cutoff"])-timedelta(seconds=1), 3)
    assert early["first"] == 1 and early["anchored"] == 3 and early["relative"] == "before"
    assert study.profile([dict(reports=0, cik="1", fiscal="no_current")])["current"] == 0


def test_bad_calendar_and_missing_zone():
    when = datetime(2024, 2, 1)
    with pytest.raises(DataQualityError):
        study.classify(study.calendar(), when, 2)
    with pytest.raises(DataQualityError):
        study.classify([], when, 2)


def test_rebuild_filing_floor():
    doc = dict(accepted="2024-05-01T11:00:29+00:00", filed="2024-05-01", form="10-Q")
    when = datetime.fromisoformat(doc["accepted"])
    state, floor = study.clock(when, date.fromisoformat(doc["filed"]))
    item = dict(identity=study.pin(doc), accepted=doc["accepted"], filing=doc["filed"], earliest=floor.isoformat(),
                state=state, observed="2024-05-05T11:00:29+00:00")
    assert study.stamp(doc, item, dict(form="10-Q")) == floor
    with pytest.raises(DataQualityError):
        study.stamp(doc, dict(item, earliest=doc["accepted"]), dict(form="10-Q"))
