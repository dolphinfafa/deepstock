"""Check each office and its matching citation before combining classifications."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_h2_disclosure_roles import ROLES, counts, evidence, examine, identify, labels


def example(sentence, location, tag="cfo"):
    return dict(label=tag, location=location, offices={k: evidence(examine(sentence), k) for k in ROLES})


def test_unlocated_direct_citation_cannot_borrow_another_quotes_location():
    docs = [example("CFO resigned", "unverified"), example("The CFO was appointed.", "section")]
    item = dict(rows=docs, offices={"cfo": dict(primary_direct=True, exhibit_direct=True)})
    result = counts([item])
    per_filing = result["filings"]
    assert per_filing["section"] == per_filing["explicit"] == 1
    assert result["per_row"]["cfo"]["tagged"] == 2
    assert result["tagged_offices"]["tagged"] == 1
    assert not per_filing["section_explicit"] and not per_filing["located_and_direct"]


def test_different_office_or_another_sentence_is_not_the_same_link():
    item = example("The CFO is appointed. CEO has resigned.", "section")
    observed = labels(item, "cfo")
    assert {"section_cooccurrence", "other_explicit"} <= observed
    assert not {"section_span", "explicit"} & observed
    assert "section_explicit" in labels(item, "ceo")
    assert identify(["title", "generic", "something else"]) is None
    with pytest.raises(DataQualityError):
        identify(["missing"])


def test_untagged_and_missing_are_still_in_the_denominator():
    result = counts([dict(rows=[], offices={"cfo": {"primary_direct": True}})])
    assert result["filings"] == {"filings": 1, "untagged_primary_direct": 1}
    assert result["office_filings"]["cfo"]["possible"] == 1
    assert not result["tagged_offices"]
