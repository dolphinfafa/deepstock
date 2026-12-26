"""The quality of the weakest of the three components binds a company-month."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_revised_amounts import classify, profile


def evidence(*labels):
    return {role: dict(link=link, shared=True) for role, link in zip(("annual", "current", "interim"), labels)}


@pytest.mark.parametrize("choice,expected", [
    ("direct", "direct"), ("earlier", "prior"), ("same_day", "same_day"),
    ("subsequent", "subsequent"), ("conflict", "unresolved"), ("after_cutoff", "unresolved"),
    ("period", "unresolved"),
])
def test_signed_term_evidence_stays_in_separate_cohorts(choice, expected):
    group = evidence("direct", choice, "direct")
    assert classify(group, True) == expected
    assert classify(group, False) == "arithmetic"
    group["current"]["shared"] = False
    assert classify(group, True) == "insufficient_common_pages"
    with pytest.raises(DataQualityError):
        classify(evidence(choice, "direct"), True)


def test_levels_do_not_count_later_reports_or_duplicate_issuers():
    rows = [dict(layer=x, code="000111.SZ", columns=(i == 0), previous=(i < 2), arithmetic=True)
            for i, x in enumerate(("prior", "same_day", "direct", "subsequent", "unresolved"))]
    result = profile(rows)
    assert result["direct_or_prior"] == 2 and result["issuers"] == result["all_columns"] == 1
    assert result["previous"] == 2 and result["added_levels"] == {"direct": 1, "subsequent": 1, "unresolved": 1}
