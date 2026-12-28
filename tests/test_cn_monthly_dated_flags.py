import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_dated_flags as study


@pytest.mark.parametrize("state,held,risk,band,disputed,flags", [
    (study.POSITIVE, False, False, False, False, []),
    (study.ZERO, True, False, True, True, ["band", "dispute"]),
    (study.POSITIVE, True, False, True, False, ["band", "delay"]),
    (study.BASIC, False, True, False, False, ["risk", "shares"]),
    (study.HALT, False, True, False, False, ["halt", "risk"]),
    (study.ABSENT, False, False, False, False, ["listing"]),
    (study.OFF, False, False, False, False, ["off"]),
])
def test_day_categories(state, held, risk, band, disputed, flags):
    assert study.labels(state, held, risk, band, disputed) == flags


@pytest.mark.parametrize("fields", [
    (study.OFF, False, True, False, False), (study.ABSENT, True, False, False, False),
    (study.HALT, False, False, True, False), (study.POSITIVE, False, False, False, True),
    (7, False, False, False, False)])
def test_contradictions(fields):
    with pytest.raises(DataQualityError):
        study.labels(*fields)


def event(day, j):
    code = "000672.SZ"
    return study.date_record(code, "20130426", day, j, True, study.POSITIVE, True, {},
                             {(code, "20130426")}, {(code, "20130502"), (code, "20130503")})


def test_one_later_tag_multiple_dates_and_distinct_cutoff():
    current = event("20130426", 0)
    b = event("20130502", 1)
    c = event("20130503", 2)
    study.verify_window([current, b, c], ["cut_band", "cut_delay"], ["later_dispute"])
    assert study.profile([b, c])["months"] == 1 and study.profile([b, c])["issue_days"] == 2
    for inputs in [[current, b, b], [current], [c, b], [b, c]]:
        with pytest.raises(DataQualityError):
            study.verify_window(inputs, ["cut_band", "cut_delay"], ["later_dispute"])
    with pytest.raises(DataQualityError):
        event("20130426", 1)


def test_retrospective_record_never_exposed(monkeypatch):
    first = event("20130426", 0)
    dossier = dict(scope="cutoff", records=[first])
    monkeypatch.setattr(study, "CUT", study.pin(dossier))
    result = study.lookup(dossier, "000672.SZ", "20130426")
    assert result["flags"] == ["band", "delay"] and not result["strategy_input_approved"]
    assert study.lookup(dossier, "000688.SZ", "20130426")["flags"] is None
    for invalid in (dict(dossier, scope="retrospective"), dict(dossier, records=[first, event("20130502", 1)])):
        with pytest.raises(DataQualityError):
            study.lookup(invalid, "000672.SZ", "20130426")


def test_after_hours_not_resolved_by_date():
    source = dict(symbol="000936.SZ", day="20120105", offset=2, cutoff="20111230", ordinary_at_cut=True)
    row = dict(symbol=source["symbol"], session=source["day"], source="https://static.cninfo.com.cn/finalpage/2012-01-05/60404870.PDF",
               assessment="abbreviation_effective")
    proof = dict(symbol=source["symbol"], day=source["day"], status=row["assessment"], state="stable",
                 published_before_day=False, mature=False, controls=["normal"]*3, clock="00:00:01", duplicates=4)
    check = study.treatment(source, row, proof)
    assert check["near_midnight"] and not check["opening_proven"]
    assert not study.treatment(source, row, dict(proof, clock="06:30:00"))["opening_proven"]
    with pytest.raises(DataQualityError):
        study.treatment(source, row, dict(proof, mature=True))
