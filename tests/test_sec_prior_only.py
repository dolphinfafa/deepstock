"""Earlier filing eligibility must be established before opening any later accounting evidence."""
from datetime import date, datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_prior_control as control
from scripts import report_sec_prior_metadata as meta
from scripts import report_sec_prior_readings as read

EVENT = datetime(2024, 7, 18, 12, tzinfo=timezone.utc)
ORIGINAL = dict(cik=11, filing_date="2023-07-26", acceptance_bulk="2023-07-26T12:00:00Z",
                report_date="2023-06-30", form="10-Q", accession="0000000011-23-000001", primary_document="report.htm")


def search(rows):
    return meta.search(11, "10-Q", "2023-06-30", EVENT, rows, "utc")


def test_both_clocks_and_new_york_acceptance_date_are_strict():
    day = date(2024, 7, 17)
    event = datetime(2024, 7, 18, 4, 15, tzinfo=timezone.utc)
    assert not meta.eligible(event - meta.LAG, day, event)
    assert meta.eligible(event - meta.LAG - timedelta(seconds=1), day, event)
    assert not meta.eligible(event - timedelta(days=1), event.date(), event)
    just_before_midnight = event - timedelta(minutes=16)
    assert not meta.eligible(just_before_midnight - timedelta(hours=3), day, just_before_midnight)
    with pytest.raises(DataQualityError):
        meta.eligible(event, day, EVENT)
    with pytest.raises(DataQualityError):
        meta.eligible(event.replace(tzinfo=None), day, EVENT)


def test_same_duration_and_exact_earlier_end_only():
    others = [dict(ORIGINAL, report_date="2023-07-01"), dict(ORIGINAL, form="10-K"),
              dict(ORIGINAL, filing_date="2024-07-18"), dict(ORIGINAL, filing_date="2025-01-01")]
    assert search(others)["status"] == "missing"
    result = search(others + [ORIGINAL])
    assert result["status"] == "unique" and not result["amendments"]
    assert result["originals"][0]["accession"] == ORIGINAL["accession"]
    with pytest.raises(DataQualityError):
        search([ORIGINAL, ORIGINAL])
    with pytest.raises(DataQualityError):
        search([dict(ORIGINAL, cik=12)])


def test_preexisting_amendment_or_second_original_is_a_veto():
    other = dict(ORIGINAL, accession="0000000011-23-000002")
    assert search([ORIGINAL, other])["status"] == "multiple"
    amended = dict(other, form="10-Q/A")
    assert search([ORIGINAL, amended])["status"] == "amended"
    assert search([amended])["status"] == "missing"
    assert search([ORIGINAL, dict(amended, filing_date="2024-07-18")])["status"] == "unique"


def test_display_does_not_substitute_another_attachment_or_issuer():
    def pair(end):
        return [dict(end=end, form="10-Q", version="one", kind=k, amount="receipt") for k in meta.KINDS]
    table = dict(main=pair("2024-06-30"), prior=pair("2023-06-30"))
    data = meta.displayed(table, "10-Q")
    assert data["end"] == "2023-06-30" and data["values"] == {"basic": "receipt", "diluted": "receipt"}
    table["main"][1]["version"] = "two"
    with pytest.raises(DataQualityError):
        meta.displayed(table, "10-Q")
    with pytest.raises(DataQualityError):
        meta.displayed(dict(main=pair("2024-04-01"), prior=pair("2023-06-30")), "10-Q")
    with pytest.raises(DataQualityError):
        meta.displayed(dict(main=pair("2024-06-30"), prior=pair("2023-06-30")), "10-K")


def test_signed_amounts_and_identity_checks_have_independent_vetoes():
    amounts = dict(basic=read.token("-0.25"), diluted=read.token("-0.22"))
    entry = dict(visible=True, values=amounts)
    proof = dict(amounts=amounts, identity="single", start="2023-04-01", table=dict(common=[0]))
    assert read.verdict(entry, True, proof)["status"] == "verified"
    assert read.verdict(entry, False, proof)["status"] == "registrant"
    changed = dict(proof, amounts=dict(amounts, basic=read.token("0.25")))
    assert read.verdict(entry, True, changed)["status"] == "different"
    changed = dict(proof, amounts=dict(amounts, basic=None), start=None, table=dict(common=[]))
    assert read.verdict(entry, True, changed)["reasons"] == ["uncertain", "duration", "statement"]
    bad = read.verdict(dict(entry, visible=False), False, dict(proof, identity="multiple_registrants"))
    assert bad["reasons"] == ["registrant", "not_visible", "earlier_issuer"]


def test_prior_comparison_preserves_missing_duration_and_rejects_a_shifted_event():
    outcome = dict(i=4, cik=11, single=True)
    data = dict(form="10-Q", group="original", latest="2024-06-30", end="2023-06-30", status="missing")
    old = dict(outcome, comparisons=[data])
    source = dict(old, acceptance=EVENT.isoformat(), accession="original")
    later = dict(outcome, accession="original", durations=1, forms={"10-Q": {}}, eligible_39=False,
                 eligible_37=False, signed=False, timed=False, joint=False, sec=[600, 600], shared=None, three=None)
    check = control.reconcile(old, later, source)
    assert check["missing"] == ["10-Q"] and not check["matched"]
    for new in (dict(later, i=0), dict(later, accession="other"), dict(later, forms={"10-K": {}})):
        with pytest.raises(DataQualityError):
            control.reconcile(old, new, source)
