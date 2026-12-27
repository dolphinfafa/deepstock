"""The same filing can have widely separated words. Keep direct grammar controls unchanged."""
import pytest

from scripts.us_h2_literal_context import examine, flags, segments, spans


@pytest.mark.parametrize("suffix,family", [
    ("resigned", "resignation"), ("termination", "termination"), ("departure", "departure"),
    ("steps down", "step_down"), ("separation", "separation"), ("dismissal", "dismissal"),
])
def test_original_families_are_exhaustive_for_common_forms(suffix, family):
    assert spans("CFO " + suffix)["pairs"] == ["cfo/" + family]


def test_punctuation_limits_and_line_wrapping_are_reported_separately():
    text = "Mr. A. Example, chief financial\nofficer has resigned. The CEO was appointed."
    info = examine(text)
    assert not info["split"]["pairs"] and info["joined"]["pairs"] == ["cfo/resignation"]
    assert "different_pairs" in flags(info) and info["explicit"] == ["cfo"]
    assert list(segments("5.02 Dr. A. Example; C.F.O. steps down: Bye!")) == [
        "5.02 Dr. A. Example", "C.F.O. steps down", "Bye"]
    assert not spans("CEO appointed; director resigns.")["pairs"]
    assert not spans("CFO named. A different chair resigns.")["pairs"]


def test_same_token_does_not_supply_a_separate_abrupt_marker():
    if_only = examine("If the CEO is terminated, a payment is due.")
    assert {"shared_token", "contingency"} <= set(if_only["split"]["warnings"])
    assert "separate_marker" not in if_only["split"]["warnings"]
    marked = examine("The CFO has resigned effective immediately.")
    assert "separate_marker" in marked["split"]["direct"]
    assert "shared_token" not in marked["split"]["direct"]


def test_other_contexts_remain_warnings():
    words = spans("The CEO noted no disagreement about the termination of the merger agreement.")
    assert {"contract", "negation"} <= set(words["warnings"])
    assert "business" in spans("The CFO explained the separation of the two businesses.")["warnings"]
    assert not examine("")["words"]
