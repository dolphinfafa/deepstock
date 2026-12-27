"""Keep form dates, filing verbs, dated reports, accession paths and actual links distinct."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_amendment_references as refs


def clause(text, verb="filed", date="December"):
    return refs.annotation(text, (text.index("Form"), text.index(verb), text.index(date)))


def test_introductory_date_and_second_report_date_are_distinct():
    a = clause("On December 4th, 2026, the Company filed a Current Report on Form 8-K about October 1, 2026.")
    b = clause("Form 8-K dated October 1, 2026 was filed with the SEC on December 4, 2026.")
    assert a["day"] == b["day"] == "2026-12-04" and a["business"]
    assert a["order"] == "before" and b["order"] == "after"
    with pytest.raises(DataQualityError):
        clause("Form 8-K filed on October 1, 2026 and modified on December 4, 2026.")
    with pytest.raises(DataQualityError):
        clause("As of December 4, 2026, the Company filed a Form 8-K.")
    with pytest.raises(DataQualityError):
        clause("Form 8-K/A filed on December 1, 2026.")


def test_two_filings_and_multiple_candidates_never_select_a_parent():
    text = "two Current Reports on Form 8-K filed with the Commission on November 1, 2026, and on December 7, 2026."
    a, b = clause(text, date="November"), clause(text)
    assert a["day"] != b["day"] and not a["business"]
    current = {"period": "2026-12-04"}
    other = dict(filed=b["day"], period="2026-12-03")
    raw = refs.compare(b, current, {"A": other, "B": dict(other, **current)})
    assert raw["matches"] == ["A", "B"] and raw["same_period"] == ["B"] and not raw["at_period"]
    for verb in ("dated", "reported", "reporting"):
        statement = clause(f"Form 8-K {verb} on December 7, 2026.", verb)
        seen = refs.compare(statement, current, {"A": other})
        assert not seen["matches"] and not seen["explicit"]


def test_only_referenced_sec_directories_of_a_filer():
    url = "https://www.sec.gov/Archives/edgar/data/1/000000000126000991/one.htm"
    record = "0000000001-26-000991"
    body = " ".join(f'<a href="{v}">ref</a>' for v in (
        url, url + "#part", url.replace("/1/", "/3/"), url.replace("www.sec.gov", "www.sec.gov.invalid"),
        url.replace("one.htm", "../foo.htm"), url.replace("https:", "ftp:")))
    assert refs.archive_links(body, {1}, "another") == {record: 2}
    assert not refs.archive_links(body, {1}, record)
    assert not refs.archive_links(body, {3, 5}, record)


def test_finite_review_and_secondary_amendments():
    assert len(refs.CLAUSES) == 45 and len(refs.EXTRA) == 2
    body = "8-K/A filed with the Commission on December 9, 2026"
    row = refs.annotation(body, (0, body.index("filed"), body.index("December")), amendment=True)
    assert row["day"] == "2026-12-09"
    with pytest.raises(DataQualityError):
        refs.annotation(body, (0, 6, 1200))
