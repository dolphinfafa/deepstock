"""Test joined words as a parser diagnostic only and count provider tag overlap within filings."""
from scripts import report_us_departure_headings as headings

ACC = "0000012345-24-000001"


def test_spacing_is_bound_to_a_number_and_a_letter():
    body = "The recording secretary read an introduction at the start of the regular meeting."
    row = headings.diagnostic(ACC, "Item 5.02Departures\n" + body + "\nItem 8.01Next\n" + body)
    assert row["reason"] == "joined" and not row["original"] and row["extracted"]
    assert row["changed"] and row["alterations"] == 2
    assert headings.diagnostic(ACC, "Item 5.021Other\n" + body)["alterations"] == 0
    assert not headings.diagnostic(ACC, "Item 5.02 " + body)["changed"]
    assert not headings.diagnostic(ACC, "Prices 5.02EUR\n" + body)["alterations"]


def test_spacing_can_change_the_end_of_an_existing_section():
    body = "Details to accompany a separate business combination will be provided later."
    summary = headings.aggregate([headings.diagnostic(ACC, "Item 5.02 " + body + "\nItem 9.01Exhibits " + body)])
    assert summary["sections"]["changed_existing"] == 1
    assert not summary["sections"]["fresh"]


def test_do_not_count_nonrole_categories_or_filings_twice():
    def disclosure(tag):
        return dict(taxonomy=["a", "b", tag], checks=dict(ceo=False, cfo=True, departure=False, direct=False,
                    appointment=True, short=False, empty=False, in_section=False, in_text=True))

    rows = [disclosure(tag) for tag in ("ceo_departure", "cfo_departure", "director_departure", "ceo_departure")]
    record = dict(text={"direct": True}, section={"direct": False}, labels=rows)
    result = headings.categories([record, dict(record, labels=[disclosure("cfo_appointment")])])
    assert result["filings"]["filings"] == result["filings"]["both"] == 1
    assert result["intersections"]["ceo_departure"] == result["intersections"]["director_departure"] == 1
    assert not result["intersections"]["cfo_appointment"]
    assert result["cited_passages"]["ceo_departure"]["neither"] == 2
    assert result["cited_passages"]["cfo_departure"]["role"] == 1
