"""Follow-up evidence has a bounded horizon and cannot convert plans to exits."""
from datetime import date

import pytest

from deepstock.data.store import DataQualityError

from scripts.us_h2_later_evidence import later, office, population, read_filing, roles


FIRST = date(2024, 1, 1)
REFERENCE = "0000000001-24-000001"


def row(n=2, day="2024-03-31", form="8-K", items="5.02,9.01", issuer=1):
    return dict(cik=issuer, accession=f"0000000001-24-{n:06d}", filing_date=day, form=form, items_raw=items)


def test_ninety_day_calendar_and_order():
    days, seen = later(dict(cik=1, rows=[row(), row(1), row(3, "2024-04-01"), row(4, "2024-01-01"),
                                        row(5, form="8-K/A"), row(6, items="1.01"), row(7, form="10-K")]),
                       1, REFERENCE, FIRST)
    assert days == 90 and seen == [(0, row(4, "2024-01-01")), (90, row()), (90, row(5, form="8-K/A"))]


def test_no_out_of_period_extension(tmp_path):
    days, seen = later(dict(cik=1, rows=[row(3, "2025-01-01"), row(2, "2024-12-31")]),
                       1, REFERENCE, date(2024, 12, 3))
    assert days == 28 and seen == [(28, row(2, "2024-12-31"))]
    assert read_filing(tmp_path, None, row()) is None
    with pytest.raises(DataQualityError):
        read_filing(tmp_path, None, row(3, "2025-01-01"))


@pytest.mark.parametrize("rows", [[row(), row()], [row(issuer=3)], [dict(row(), accession="x")]])
def test_invalid_identity(rows):
    with pytest.raises(DataQualityError):
        later(dict(cik="1", rows=rows), 1, REFERENCE, FIRST)


def test_same_office_and_calendar_are_separate():
    text = "The board appointed A as Chief Financial Officer on March 3, 2024. B will resign as CEO."
    target = [date(2024, 3, 3)]
    cfo = office(text, target, "cfo", FIRST)
    assert cfo["mentioned"] and cfo["paired"] and cfo["same_date"] and not cfo["past"] and not cfo["direct"]
    ceo = office(text, target, "ceo", FIRST)
    assert ceo["future"] and ceo["direct"] and not ceo["same_date"] and not ceo["paired"]
    assert ceo["timing"] == ["before"]


def test_count_origin_once_and_documents_separately():
    event = dict(amendment=False, days=1, id="a", accession="b", status="read",
                 role={"ceo": dict(mentioned=True, past=False, timing=["after"])})
    rows = [dict(days=90, later=[event, dict(event, days=0), dict(event, amendment=True)]),
            dict(days=4, later=[event, dict(event, days=0, amendment=True)])]
    stats = population(rows)
    assert stats["uses"] == 2 and stats["distinct"] == 1 and stats["full"] == 1
    assert stats["same_day"] == stats["same_day_amendment"] == stats["amendment"] == 1
    assert roles(rows, "ceo") == {"mentioned": 2, "office_after": 2, "document_after": 2}
