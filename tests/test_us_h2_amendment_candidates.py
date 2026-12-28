"""Separate original associations, exact filing cues and acceptance order."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import us_h2_amendment_candidates as candidate


def test_explicit_and_expanded_grammar():
    links = candidate.dates("We amended the original Form 8-K filed on April 3, 2024.")
    assert links["2024-04-03"] == [dict(explicit=True, prior=True, extended=True)]
    links = candidate.dates("On April 3, 2024, Example Group filed the original Form 8-K.")
    assert links["2024-04-03"] == [dict(explicit=False, prior=True, extended=True)]
    assert candidate.expanded("Form 8-K filed with the Securities Exchange Commission (the SEC) on ", "")
    assert not candidate.expanded("On ", ", Example resigned on May 2, 2024, and filed its Form 8-K.")
    assert not candidate.expanded("On ", ", Example Group filed its policy.")
    assert not candidate.dates("She resigned on April 3, 2024.")


def test_competing_without_item_is_still_a_candidate():
    rows = [dict(origin=True, item=True, tests=dict(period=True, day=False, clause=False)),
            dict(origin=False, item=False, tests=dict(period=True, day=True, clause=False))]
    assert candidate.decision(rows, "period") == "multiple_with"
    assert candidate.decision(rows, "period", with_item=True) == "origin"
    assert candidate.decision(rows, "day") == "different"
    assert candidate.decision(rows, "day", with_item=True) == "none"
    with pytest.raises(DataQualityError):
        candidate.decision(rows, "score")


def test_earlier_identity_and_equal_clocks(monkeypatch):
    day = "2024-04-03"
    first = "0000000001-24-000001"
    base = dict(cik=1, filing_date=day, report_date=day, accession=first, form="8-K",
                primary_document="doc.htm", acceptance_bulk=day+"T13:30:00Z", items_raw="5.02")
    second = dict(base, accession="0000000001-24-000002", acceptance_bulk=day+"T15:30:00Z")
    request = dict(cik=1, form="8-K/A", reported=day, filed=day, accepted=day+"T15:30:00+00:00",
                   accession="0000000001-24-000003", url="https://example.org/filing")
    evidence = dict(same_report=True, cover={"flag": False}, same_day=True)
    monkeypatch.setattr(candidate, "tagged", lambda *a: {"flag": False})
    monkeypatch.setattr(candidate, "evidence", lambda *a: ({}, {}, set()))
    args = [("1", first, day), request, "utc", evidence, ""]
    result = candidate.candidates(dict(cik=1, rows=[base, second]), *args)
    assert result["total"] == 1 and result["order"] == {"before": 1, "same": 1}
    for archive in [dict(cik=2, rows=[base]), dict(cik=1, rows=[base, base]), dict(cik=1, rows=[second])]:
        with pytest.raises(DataQualityError):
            candidate.candidates(archive, *args)
