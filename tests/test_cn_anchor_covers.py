"""Synthetic checks for the supplementary public-cover budget."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_anchor_covers import EACH, LIMIT, recorded, verified_size, verify_scope


def test_original_budget_does_not_restart_on_resume():
    assert verified_size({}) == 0
    assert verified_size({i: ["v", "t", EACH] for i in range(3)}) == LIMIT
    for bad in (0, -1, EACH+1):
        with pytest.raises(DataQualityError):
            verified_size({"path": ["v", "t", bad]})
    with pytest.raises(DataQualityError):
        verified_size({i: ["v", "t", EACH] for i in range(4)})


def test_no_unregistered_request_or_empty_fallback(tmp_path):
    with pytest.raises(DataQualityError):
        recorded(tmp_path, {"other": 1}, object())
    with pytest.raises(DataQualityError):
        verify_scope(dict(scope={}, server={}, requests={}), dict(chosen=[]))
    assert not list(tmp_path.iterdir())
