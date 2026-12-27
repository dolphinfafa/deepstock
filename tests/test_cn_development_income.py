"""Every observed monthly key and signed version must agree with the original calendar."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_development_income as register


def example():
    term = ["current", "20191231", "20200325", "a"*64, ["1"], None, None]
    return ["a", {"1": [term], "joined": [list(term)]}, {"1": "a"*64, "joined": "a"*64}, None]


def test_order_preserved_and_mismatches_fail():
    rows = [["a", "20200331", "original_complete", "none"]]
    state = example()
    versions = [[register.pin(state), state]]
    original = {("a", "20200331"): 0}
    assert register.ordered(rows, versions, original.copy()) == [["a", "20200331", 0]]
    for broken in ([], rows*2, [["a", "20200331", "new_gap", "none"]]):
        with pytest.raises(DataQualityError):
            register.ordered(broken, versions, original.copy())
    with pytest.raises(DataQualityError, match="Orphaned"):
        register.ordered(rows, versions*2, original.copy())


def test_comparison_or_disclosure_on_cutoff_is_not_earlier():
    for i, value in [(2, "20200331"), (5, "20200331"), (1, "20200401"), (4, ["5"]), (3, "?")]:
        state = example()
        state[1]["1"][0][i] = value
        with pytest.raises(DataQualityError):
            register.verify_identity("a", "20200331", state)
    state = example()
    state[1]["joined"][0][4] = ["5"]
    register.verify_identity("a", "20200331", state)


def test_annual_wholly_unavailable_keeps_both_empty_histories():
    register.verify_identity("a", "20200331", ["a", {"1": [], "joined": []}, {"1": None, "joined": None}, None])
