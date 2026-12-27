"""Recovery verifies the old receipts. The default entry point makes no requests."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_primary_excerpt_files as files


def test_existing_report_excluded_and_selection_remains_fixed(tmp_path):
    selected = files.sources(tmp_path)
    assert files.pin(selected) == files.REQUESTS and files.SERVER not in selected and len(selected) == 4
    with pytest.raises(DataQualityError):
        files.receipts(tmp_path, files.MANIFEST)
    with pytest.raises(DataQualityError, match="automatic"):
        files.receipts(tmp_path, selected)
    (tmp_path / "refused.json").write_text("{}")
    with pytest.raises(DataQualityError, match="refusal"):
        files.receipts(tmp_path, selected, object())


def test_budget_includes_files_already_captured():
    assert files.size({"a": [files.EACH], "b": [files.EACH]}) == files.LIMIT
    for bad in ({"a": [0]}, {"a": [files.EACH+1]}, {"a": [files.EACH], "b": [files.EACH], "c": [1]}):
        with pytest.raises(DataQualityError):
            files.size(bad)


def test_cannot_replay_on_another_scope(tmp_path):
    with pytest.raises(DataQualityError):
        files.acquire(tmp_path, files.INVENTORY, files.SELECTION)
    assert not list(tmp_path.iterdir())
