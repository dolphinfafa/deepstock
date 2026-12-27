"""Only the four authorized earlier filings are in scope."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_interval_additions import EACH, LIMIT, acquire, assignment, receipts, size


def test_combined_and_individual_limits_survive_replay(tmp_path):
    assert size({"one": [EACH], "two": [EACH]}) == LIMIT
    for entries in ({"one": [0]}, {"one": [EACH+1]}, {"one": [EACH], "two": [EACH], "three": [1]}):
        with pytest.raises(DataQualityError):
            size(entries)
    with pytest.raises(DataQualityError):
        receipts(tmp_path, assignment())
    with pytest.raises(DataQualityError):
        receipts(tmp_path, {}, client=object())
    with pytest.raises(DataQualityError):
        acquire(tmp_path, "server", "test")
    assert not list(tmp_path.iterdir())
