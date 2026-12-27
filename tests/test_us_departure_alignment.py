"""Keep section support distinct from whole-passage support."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_departure_alignment as compare

A, B, C = [[41, c*64] for c in "abc"]


def test_section_diagnostic_preserves_every_direction():
    assert compare.difference(None, A, A) == "gain"
    assert compare.difference(A, None, A) == "loss"
    assert compare.difference(A, A, A) == "stable_match"
    assert compare.difference(None, None, A) == "stable_other"
    assert compare.difference(B, C, A) == "changed_other"
    with pytest.raises(DataQualityError):
        compare.difference([3, "a"*64], A, A)


def test_unlocated_citations_are_retained_even_with_a_matching_section():
    row = {"equal": True}
    for tokens, category in (([], "unclassified"), (["unverified"], "unverified"), (["body"], "located"),
                             (["section", "unverified"], "mixed")):
        assert compare.location(dict(row, passages=tokens)) == category
    with pytest.raises(DataQualityError):
        compare.location(dict(row, passages=["part"]))
