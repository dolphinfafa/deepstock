"""Test a same-day disagreement and an independent reading of a formerly empty cell."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_advance_positions as review

V, W = "c" * 64, "d" * 64


def test_only_one_version_agrees():
    papers = {review.A: dict(digest=review.PREVIOUS[review.A], value=V, label="cancelled"),
              review.D: dict(digest=review.PREVIOUS[review.D], value=W, label="revised")}
    proof = dict(before=V, after=W, same_shift=True, same_adjusted_shift=True)
    assert review.tied(list(reversed(papers)), papers, proof, W) == [False, True]
    assert review.compare(list(papers), papers, {}, W) == "conflict"
    assert review.compare(list(papers), papers, {}, V) == "conflict"
    with pytest.raises(DataQualityError):
        review.tied([review.D], papers, proof, V)
    with pytest.raises(DataQualityError):
        review.tied(list(papers), papers, dict(proof, after=V), W)
    papers[review.A]["label"] = "revised"
    with pytest.raises(DataQualityError):
        review.tied(list(papers), papers, proof, W)


def test_no_alternative_may_replace_a_present_value():
    papers = {"a": dict(value=None), "b": dict(value=V)}
    other = dict(supplemental=dict(routes={"two": [W, [3, 6]]}, value=W))
    assert review.compare([], papers, {}, V) == "absent"
    assert review.compare(["a", "b"], papers, {}, V) == "unknown"
    assert review.compare(["a"], papers, {"a": other}, W) == "equal"
    assert review.compare(["a"], papers, {"a": other}, V) == "different"
    assert review.compare(["b", "a"], papers, {"a": other}, V) == "conflict"
    assert papers["a"]["value"] is None
    with pytest.raises(DataQualityError):
        review.compare(["b"], papers, {"b": other}, V)
    with pytest.raises(DataQualityError):
        review.compare(["a", "a"], papers, {}, V)


def test_cli_and_function_start_at_the_research_root():
    from pathlib import Path
    from inspect import signature

    assert review.DEFAULT.parts[-2:] == ("artifacts", "research")
    assert signature(review.report).parameters["base"].default == review.DEFAULT
    assert review.DEFAULT / review.AREA != Path(review.PANEL) / review.AREA
