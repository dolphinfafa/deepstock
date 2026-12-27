"""Tied-day checks require an issuer bridge and both ownership rows."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_tied_correction as proof


def test_ownership_reallocation_keeps_both_totals_and_both_comparatives():
    before = proof.balanced([100, 20], [90, 12], [10, 8])
    after = proof.balanced([100, 20], [110, 12], [-10, 8])
    bridge = [90, 20, 110, 10, -20, -10]
    change = proof.verify_change(before, after, bridge)
    assert change["parent_increased"] and change["minority_switch"] and not change["parent_switch"]
    with pytest.raises(DataQualityError):
        proof.balanced([100, 20], [110, 12], [10, 8])
    with pytest.raises(DataQualityError):
        proof.verify_change(before, after, [90, 20, 110, 10, 20, -10])
    with pytest.raises(DataQualityError):
        proof.verify_change(before, proof.balanced([100, 20], [110, 11], [-10, 9]), bridge)


def test_cannot_take_the_value_on_another_owners_line():
    first, second = proof.OWNER, proof.MINORITY
    assert proof.row([first, "1,032.11 2,932.76"], first, allow_wrap=True) == (1, [103211, 293276])
    with pytest.raises(DataQualityError):
        proof.row([first, second + " 1,032.11 2,932.76"], first, allow_wrap=True)
    with pytest.raises(DataQualityError):
        proof.row([first, first + " 1,032.11 2,932.76"], first)
