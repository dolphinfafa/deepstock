"""Synthetic control dates, separate filing durations and the original availability rule."""
from datetime import date, datetime, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_missing_dates as dates
from scripts import report_sec_missing_matches as matches


SESSION = date(2024, 5, 2)
CUTOFF = matches.sessions.decision_cutoff(SESSION)
EVENT = datetime.fromisoformat("2024-05-01T21:10:00+00:00")
ISSUER = "Sample, Inc."
PREFIX = "Results of Operations and Financial Condition. On May 1, 2024, Sample, Inc. "
QUARTER = "quarter ended March 31, 2024"


def date_read(text):
    return dates.explicit(PREFIX + text, ISSUER, SESSION)


@pytest.mark.parametrize("period", ["quarter", "quarterly period"])
def test_date_from_issuer_sentence_only(period):
    text = "issued a press release with results for the " + period + " ended March 31, 2024. Further details."
    seen = date_read(text)
    assert seen["end"] == "2024-03-31" and seen["form"] == "10-Q"
    assert (PREFIX + text)[seen["offset"]:].startswith(period + " ended March 31")
    assert seen["phrase"] == dates.pin(period + " ended March 31, 2024")


@pytest.mark.parametrize("description", [
    "announced first quarter 2024 results. Assets as of March 31, 2024.",
    "released results for the quarter ended March 2024.",
    "released March results. Other issuer announced results for the " + QUARTER,
    "announced results for the year ended March 31, 2024.",
    "issued a press release with capital ratios at March 31, 2024.",
])
def test_no_balance_sheet_inference_or_substitute_duration(description):
    assert date_read(description) is None


@pytest.mark.parametrize("status", ["preliminary", "prior", "expected", "subsidiary", "projected", "unauthorized"])
def test_no_forecasts_or_subsidiary_references(status):
    with pytest.raises(DataQualityError):
        date_read("announced " + status + " results for the " + QUARTER + ".")


def test_issuer_date_and_announcement_must_be_unambiguous():
    for sentence in ("issued results for the " + QUARTER + " or " + QUARTER,
                     "announced a call for the " + QUARTER, "announced results for the quarter ended May 2, 2024",
                     "announced results for the " + QUARTER + " from " + ISSUER):
        with pytest.raises(DataQualityError):
            date_read(sentence)
    with pytest.raises(DataQualityError):
        dates.explicit(PREFIX + "announced results for the " + QUARTER, "Other Company", SESSION)


def row(key=1, form="10-Q", accepted=CUTOFF - timedelta(seconds=1801), **kwargs):
    values = dict(cik=51, form=form, period="2024-03-31", accepted=accepted.isoformat(),
                  filed=accepted.date().isoformat(), accession=str(key))
    values.update(kwargs)
    return values


def seek(rows, role="current", form="10-Q"):
    return matches.query(rows, 51, "2024-03-31", form, EVENT, SESSION, role)


def test_day_and_lag_conditions_stay_separate():
    early = seek([row()])["observed"]
    assert early["clock"] == "same_day_possible" and early["lag_before_cutoff"] and early["order"] == "after"
    later = seek([row(accepted=CUTOFF - timedelta(minutes=30))])["observed"]
    assert later["clock"] == "missed_clock" and not later["lag_before_cutoff"]
    shifted = seek([row(filed="2024-05-03")])["observed"]
    assert shifted["clock"] == "later_day" and shifted["lag_before_cutoff"] and shifted["shifted_day"]


def test_amended_form_cannot_supply_original_or_different_duration():
    cases = [row(1, "10-Q/A"), row(2, "10-K"), row(3, period="2024-03-30")]
    gap = seek(cases)
    assert not gap["originals"] and gap["observed"] is None and gap["amendments"][0]["link"] == "missing"
    assert seek(cases, form="10-K")["originals"] == ["2"]
    original = row(4, accepted=EVENT - timedelta(days=1))
    matched = seek(cases + [original], role="prior")
    assert matched["originals"] == ["4"] and matched["amendments"][0]["preceding"] == ["4"]
    assert matched["observed"]["timing"] == "prior_eligible" and "clock" not in matched["observed"]


def test_never_pick_from_multiples_or_backdate_an_earlier_amendment():
    for candidates in ([row(), row(2)], [row(cik=52)], [row(), row(2, "10-Q/A", accepted=EVENT)]):
        with pytest.raises(DataQualityError):
            seek(candidates)
    with pytest.raises(DataQualityError):
        seek([], role="annual")


def test_independent_sources_must_agree_on_period_and_original_filing():
    original = dict(seek([row(form="10-K")], form="10-K"), source="frozen")
    annual = dict(original, source="spacing")
    quarter = dict(seek([]), source="original")
    assert matches.reconcile([original, annual, quarter], "current", original["end"]) == (quarter, annual)
    for changed in (dict(annual, end="2024-03-30"), dict(annual, originals=["other"])):
        with pytest.raises(DataQualityError):
            matches.reconcile([original, changed, quarter], "current", original["end"])
        with pytest.raises(DataQualityError):
            matches.check_reference(changed, original)
