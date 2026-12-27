"""One citation can describe two classes. Keep all original row uses and their own office flags."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_h2_quote_positions import ROLES, counts, join
from scripts.us_h2_quote_positions import evidence, examine, literal


def entry():
    key = ["0000000001", "first", "2024-06-01"]
    quote = "Our Chief Executive Officer\nhas resigned from the company"
    query = [[60, "q"]]
    offices = {n: evidence(examine(quote.replace("\n", " ")), n) for n in ROLES}
    uses = [dict(label=y, citation=query[0], location="section", offices=offices) for y in (None, "ceo")]
    readings = [dict(location="section", status="unique", occurrences=1, literal=literal(quote, [0, len(quote)]))]
    return ([key, None, query], dict(filing=key, passages=["section"]), dict(filing=key, readings=readings),
            dict(filing=key, rows=uses, offices={y: {} for y in ROLES}))


def test_shared_reference_and_native_line_break():
    row = join(*entry())
    assert [r["question"] for r in row["records"]] == [0, 0]
    result = counts(dict(records=[row]))["uses"]
    assert result["all"]["different"] == 2 and result["tagged"]["different"] == 1
    assert not result["tagged"]["span"] and result["tagged"]["joined"] == 1


def test_matching_office_or_occurrence_must_use_original_key():
    request, base, found, uses = entry()
    found["readings"][0]["occurrences"] = 2
    with pytest.raises(DataQualityError):
        join(request, base, found, uses)
    request, base, found, uses = entry()
    uses["filing"] = ["other"]
    with pytest.raises(DataQualityError):
        join(request, base, found, uses)
