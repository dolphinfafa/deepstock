"""Counterpart assignment and byte limits apply to the entire archived prefix."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_printed_counterparts as extra


def test_full_selection_and_no_probe_on_wrong_plan(monkeypatch, tmp_path):
    records = extra.assignment()
    assert len(records) == 6 and sum(x["kb"] for x in records.values()) == 1693
    with pytest.raises(DataQualityError):
        extra.acquire(tmp_path, extra.SCOPE, "unregistered")
    monkeypatch.setattr(extra, "IDS", set())
    with pytest.raises(DataQualityError):
        extra.assignment()


def test_complete_prefix_counts_for_the_budget_and_default_is_offline(tmp_path):
    prefix = {p: [extra.EACH] for p in ("a", "b", "c")}
    assert extra.size(prefix) == extra.LIMIT
    for bad in ({"a": [extra.EACH + 1]}, {"a": [0]}, prefix | {"d": [1]}):
        with pytest.raises(DataQualityError):
            extra.size(bad)
    with pytest.raises(DataQualityError):
        extra.receipts(tmp_path, extra.assignment())
