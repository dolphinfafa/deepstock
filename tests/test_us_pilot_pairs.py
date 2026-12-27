"""Check text evidence without inferring a link from a shared term or common filing period."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_pilot_pairs as audit


def test_reviewed_subject_pairs_only_export_offsets_and_digest():
    record = audit.reviewed_span("A Jane Doe", "Jane Doe x", 2, 0, 8)
    assert record == dict(source=2, target=0, characters=8, proof=audit.pin("Jane Doe"))
    for bad in (("Jane Doe", "Jane Roe", 0, 0, 8), ("debt", "debt", 0, 0, 4), ("X", "X", -1, 0, 1)):
        with pytest.raises(DataQualityError):
            audit.reviewed_span(*bad)


def test_topic_spans_exclude_cover_and_signatures():
    sample = "Board".ljust(1900) + "Results. Results. Signatures\nQuarter"
    assert audit.topic_spans(sample, ["results"]) == {"results": [1900, 1909]}
    for missing in ("board", "quarter", "result"):
        with pytest.raises(DataQualityError):
            audit.topic_spans(sample, [missing])


def test_debt_competitor_with_same_period_remains_different():
    left = " "*1900 + "Debt capital"
    right = " "*1900 + "Executive President Chief Officer"
    first = dict(items=["2.03"], period="a")
    later = dict(items=["5.02"], period="a")
    v = audit.corroborate(7, left, right, first, later, [])
    assert v["subject"] == "different_item" and not v["people"]
    for other in (dict(first, items=["5.02"]), dict(first, period="b")):
        with pytest.raises(DataQualityError, match="competing"):
            audit.corroborate(7, left, right, other, later, [])


def test_sealed_candidate_and_multiple_parents_have_separate_denominators():
    r = dict(cik=1, amendment="a", cited=True, same_period=False, items=["5.02"], direct=False,
             review=dict(subject="same_named_subject", people=[{}]), multiple=True)
    v = audit.count([r, r, dict(r, review=None, amendment="b", multiple=False, same_period=True)])
    assert (v["candidates"], v["amendments"], v["issuers"], v["people"]) == (3, 2, 1, 2)
    assert v["sealed"] == 1 and v["plural"] == v["topics"]["same_named_subject"] == 2
