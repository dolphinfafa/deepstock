"""Exact filing selection, heading boundaries, count semantics and privacy of passage receipts."""
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_departure_extracts as audit

A = "0000012345-24-000001"
KEY = ["0000012345", A, "2024-01-24"]
S = "Our chief financial officer resigned from her position today and a replacement was appointed."


def example():
    cat, body = audit.ENDPOINTS
    shared = dict(cik=KEY[0], accession_number=A, filing_date=KEY[2])
    tag = dict(shared, supporting_text=S, primary_category="example_tag",
               secondary_category="new_role", tertiary_category="appointment")
    original = dict(shared, form_type="8-K", items_text="Item 5.02 " + S)
    return {(cat, A): dict(path=cat, params=dict(cik=KEY[0]), results=[tag, tag]),
            (body, A): dict(path=body, params=dict(cik=KEY[0]), results=[original])}


def test_count_filings_rows_and_nonreversible_requests():
    public, private = audit.compare(KEY, example())
    assert public[0] == KEY and public[1] and len(public[2]) == 1
    assert all(word not in json.dumps(public) for word in (S, "resigned", "example_tag", "direct"))
    result = audit.checked([private])
    assert result["labels"]["rows"] == 2 and result["labels"]["filings"] == 1
    assert result["labels"]["repeated_paths"] == result["labels"]["repeated_passages"] == 1
    assert result["passages"]["in_section"] == 2 and result["passage_filings"]["in_section"] == 1
    assert result["text"]["direct"] == 1 and result["passages"]["appointment"] == 2
    assert result["taxonomy"]["primary_category"]["example_tag"] == 1
    assert result["rows_by_category"]["primary_category"]["example_tag"] == 2


def test_wrong_filing_never_supplies_support():
    rows = example()
    tags = rows[audit.ENDPOINTS[0], A]["results"]
    tags[0] = dict(tags[0], accession_number="0000012345-24-000002")
    tags[1] = dict(tags[0], filing_date="2024-01-23")
    public, private = audit.compare(KEY, rows)
    assert public[2] == [] and private["outside"]["labels"] == {"other_accession_on_day": 1, "other_day": 1}
    tags[1]["accession_number"] = A
    with pytest.raises(DataQualityError):
        audit.compare(KEY, rows)


def test_joined_words_and_no_duplicate_text_decision():
    row = dict(form_type="8-K", items_text="ITEM 5.02Departure " + S)
    body, section, summary = audit.body([row])
    assert body and not section and summary["joined"] and not summary["heading"]
    assert not audit.body([dict(row, items_text="Item 5.020 " + S)])[2]["joined"]
    assert audit.body([row, row])[2]["duplicate"] and not audit.body([row, row])[0]
    with pytest.raises(DataQualityError):
        audit.body([dict(row, form_type="8-K/A")])


def test_punctuation_and_short_passage_do_not_create_matching_requests():
    item = audit.disclosure(A, dict(supporting_text="!?"), "abc", "")
    assert item["checks"]["empty"] and not item["checks"]["in_text"] and item["proof"] is None
    item = audit.disclosure(A, dict(supporting_text="short report"), "shortreport", "")
    assert item["checks"]["short"] and item["checks"]["in_text"] and item["proof"] is None
    with pytest.raises(DataQualityError):
        audit.disclosure(A, dict(supporting_text=["sentence"]), "", "")
