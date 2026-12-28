"""A literal primary, a date in a filing clause and a mere role are different questions."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError

from scripts.us_h2_development_references import document_url, metadata, other_forms, references


ORIGIN = [1, "0000000001-24-000001", "2024-01-02"]
BASIS = ["source.htm", ORIGIN[2], "2024-01-02T12:00:00Z", "2024-01-01"]
AMENDMENT = dict(accession="0000000001-24-000002", cik=1, form="8-K/A", items_raw="5.02",
                 primary_document="amend.htm", report_date=BASIS[3], filing_date=ORIGIN[2],
                 acceptance_bulk="2024-01-02T12:00:01Z")


@pytest.mark.parametrize("time,order", [("11:00:03", "before"), ("12:00:00", "on"), ("12:00:01", "after")])
def test_same_date_order(time, order):
    _, flags = metadata(dict(AMENDMENT, acceptance_bulk="2024-01-02T"+time+"Z"),
                        date(2024, 1, 2), ORIGIN, BASIS, "utc")
    assert flags["order"] == order and flags["same_day"] and flags["same_report"]


@pytest.mark.parametrize("change", [dict(cik=2), dict(accession=ORIGIN[1]), dict(form="10-K"), dict(items_raw="2.02"),
                                    dict(filing_date="2024-04-02"), dict(filing_date="2025-01-02")])
def test_guarded_metadata(change):
    with pytest.raises(DataQualityError):
        metadata(dict(AMENDMENT, **change), date(2024, 1, 2), ORIGIN, BASIS, "utc")


def test_link_without_text_and_unrelated_item():
    previous = document_url(1, ORIGIN[1], BASIS[0])
    current = document_url(1, AMENDMENT["accession"], AMENDMENT["primary_document"])
    text = "As previously filed on Form 8-K on January 2, 2024 by the CFO."
    answer = references(f'<html><a href="{previous}#part">item</a></html>', text, "CEO appointment",
                        current, ORIGIN, BASIS)
    assert answer["primary"] and answer["folder"] and answer["accession_in_html"]
    assert not answer["section"]["accession"] and not answer["section"]["references"]
    clause, = answer["full"]["references"]
    assert clause["earlier"] and clause["filing"] and clause["filed"] and clause["roles"] == ["cfo"]
    extra = dict(AMENDMENT, items_raw="2.02")
    assert other_forms(dict(rows=[extra, AMENDMENT, dict(extra, filing_date="2025-01-02")]),
                       ORIGIN[1], ORIGIN[2], "2024-04-01") == [extra]
