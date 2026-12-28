"""Test history constraints, date ambiguity and tagged amendment information."""
import pytest

from deepstock.data.store import DataQualityError

from scripts.us_h2_amendment_links import other_dates, scope, specified, tagged


def cover(cik="1", flag="false"):
    fields = {"DocumentType": "8-K/A", "EntityCentralIndexKey": "0001",
              "DocumentPeriodEndDate": "March 5, 2024", "AmendmentFlag": flag}
    tags = "".join(f'<ix:nonNumeric name="dei:{k}" contextRef="c">{v}</ix:nonNumeric>' for k, v in fields.items())
    return f'<html><xbrli:context id="c"><xbrli:identifier>{cik}</xbrli:identifier></xbrli:context>{tags}</html>'


def test_document_type_and_flag_independent():
    request = dict(cik=1, form="8-K/A", reported="2024-03-05")
    assert tagged(cover(flag="true"), request)["flag"]
    assert not tagged(cover(), request)["flag"]
    for invalid in (cover("2"), cover(flag="unknown"), cover().replace("8-K/A", "8-K"), cover().replace("March", "July")):
        with pytest.raises(DataQualityError):
            tagged(invalid, request)


def test_reference_must_be_in_clause():
    text = "Compensation effective March 2, 2024. We amend our Form 8-K filed on March 1, 2024."
    candidate, = specified(text, "2024-03-01", "2024-03-02", {"2024-03-01": 2})
    assert candidate["original_filing"] and not candidate["original_report"] and candidate["others"] == 2
    assert candidate["prior"] and scope(text)["compensation"] and not scope(text)["agreement"]


def test_other_original_counts_only_through_own_day():
    row = dict(accession="b", form="8-K", filing_date="2024-03-01", cik=1, items_raw="5.02")
    rows = [row, dict(row, accession="a"), dict(row, form="8-K/A"), dict(row, filing_date="2025-01-01")]
    assert other_dates(dict(cik=1, rows=rows), [1, "a", "2024-03-01"], "2024-04-01") == {"2024-03-01": 1}
