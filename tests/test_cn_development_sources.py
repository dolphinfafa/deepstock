"""Evidence agrees on amount and calendar before attribution. It never fills a dated stream."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_development_sources as review


def test_documentary_annual_is_not_a_provider_calculation():
    term = dict(period="20191231", published="20200402", token="d"*64, citations=[dict(issued="20200402")])
    docs = dict(cutoff="20200430", status="documentary_only", terms=dict(current=term), signed="b"*64)
    note = dict(normal_quoted=True, cautions=["scope"])
    assert review.gap(docs, note, docs["signed"], docs["cutoff"], True) == "documentary_caution"
    term["citations"].append(dict(issued=docs["cutoff"]))
    with pytest.raises(DataQualityError):
        review.gap(docs, note, docs["signed"], docs["cutoff"], True)
    missing = dict(cutoff="20200430", status="annual_unavailable", terms={})
    with pytest.raises(DataQualityError):
        review.gap(missing, dict(note, mode="annual_later"), "b"*64, docs["cutoff"], True)


def test_advanced_period_can_be_documented_without_both_sides_clear():
    signed = {"1": "a", "joined": "b"}
    state = ["issuer", {"1": [["current", "20190930"]], "joined": [["current", "20191231"]]}, signed, None]
    pair = dict(version="v", signed=signed, periods=["20190930", "20191231"], exact=[True, True],
                unmarked=[False, True], history="advanced_period", difference="opposite")
    fresh = dict(version="v", exact=True, unmarked=True, degree="all_sole", history="advanced_period")
    assert review.transition(pair, fresh, None, "v", state, "advanced_period") == (
        "advanced_clear", ["both_exact", "period_sign"])
    with pytest.raises(DataQualityError):
        review.transition(pair, fresh, None, "wrong", state, "advanced_period")
    with pytest.raises(DataQualityError):
        review.transition(pair, dict(fresh, degree="no_exact"), None, "v", state, "advanced_period")


def test_tied_same_day_sources_have_a_distinct_class():
    before = dict(total="x", normal=False, terms=dict(current=dict(period="p", publication="d", amount="x")))
    field = dict(match="tie_same", marked=False, direct=True, exact=["a", "b"])
    later = dict(normal=False, proof=review.pin(before), terms=dict(current=field))
    state = ["a", {"joined": [["current", "p", "d", "x"]]}, {"joined": "x"}]
    level, flags = review.supplemental(before, later, None, None, state, False)
    assert level == "same_day_tie" and "multiple" in flags
    field["match"] = "unknown"
    field["supplemental"] = "none"
    with pytest.raises(DataQualityError, match="alternative"):
        review.supplemental(before, later, None, None, state, False)
