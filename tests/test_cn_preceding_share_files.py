"""A similar-looking list may not substitute for the six actual notices."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_preceding_share_files as files


def test_first_group_must_have_identical_evidence(monkeypatch):
    selection = {str(j): {"kind": ["release"], "day": "20190315"} for j in range(6)}
    monkeypatch.setattr(files, "FIRST", files.pin(selection))
    assert files.initial(selection | {"other": {"kind": ["purchase"]}}) == selection
    selection["5"]["day"] = "20190316"
    with pytest.raises(DataQualityError):
        files.initial(selection)


def test_unconfirmed_or_modified_plan_cannot_use_a_network_path(tmp_path):
    with pytest.raises(DataQualityError):
        files.acquire(tmp_path, first=True, authorization=())
    with pytest.raises(DataQualityError):
        files.inspect(tmp_path, {}, first=True)
    assert not list(tmp_path.iterdir())
