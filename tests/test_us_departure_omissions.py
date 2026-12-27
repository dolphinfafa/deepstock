"""Synthetic citations with and without explicit interruptions."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_departure_omissions import describe, disposition, literal, ordering, sections

ACC = "0000000001-24-000001"
A, B = "w"*36, "v"*33


def test_literal_delimiters_and_edges_without_synthetic_splits():
    assert sections(A+"..."+B) == sections(A+"\u2026"+B) == (A, B)
    assert sections(A+" .. "+B) == sections(A+" -- "+B) == (A+B,)
    assert sections("..."+A+"...") == ("", A, "")
    assert sections(A+"...."+B) == (A, B)
    assert sections(A+". . ."+B) == (A+B,)


def test_omit_no_short_piece_or_disagreeing_layout():
    for layouts, expected in [({(A, B)}, "internal"), ({("", A, B, "")}, "internal"),
                              ({(A, "no", B)}, "short"), ({(A+B,), (A, B)}, "conflict"),
                              ({(A+B,)}, "none"), ({(A, "")}, "edge")]:
        stats = describe(ACC, layouts)
        assert disposition(stats) == expected
        assert bool(stats[-1]) == (expected == "internal")
    valid = describe(ACC, {(A, B)})
    with pytest.raises(DataQualityError):
        disposition([1, [len(A), 2, len(B)], valid[2]])
    with pytest.raises(DataQualityError):
        disposition([1, [len(A), len(B)], valid[2][::-1]])


def test_ordering_requires_every_piece_once_and_some_positive_space():
    assert literal(A+"omitted"+B, (A, B)) == "ordered"
    assert literal(A+B, (A, B)) == "adjacent"
    assert literal(B+"omitted"+A, (A, B)) == "reversed"
    assert literal(A+A+B, (A, B)) == "ambiguous"
    assert literal(A, (A, B)) == "absent"
    assert ordering([[[1, 50]], [[43, 98]]]) == "overlap"
    with pytest.raises(DataQualityError):
        ordering([[[1, 3]]])
    with pytest.raises(DataQualityError):
        ordering([[[1, 3]], [[23, 20]]])


def test_no_accidental_uniqueness_when_identical_matches_overlap():
    assert literal(A+"w"+B, (A, B)) == "ambiguous"
    with pytest.raises(DataQualityError):
        literal(A+"no"+B, (A, "no", B))
