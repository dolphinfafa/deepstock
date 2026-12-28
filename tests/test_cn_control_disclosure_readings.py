"""Keep unreadable files and divergent text layers outside accepted comparisons."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_control_disclosure_readings as mod


def test_disagreeing_page_and_empty_layer_are_separate(monkeypatch):
    from scripts.cn_paired_share_readings import VERSIONS

    monkeypatch.setattr(mod, "regions", lambda data: {})
    monkeypatch.setattr(mod, "inspect_pages", lambda regions: {})
    a, b = mod.ENGINES
    data = dict(readers=VERSIONS, pages={a: ["x", "y", ""], b: ["x", "z", "q"]}, issues={a: [], b: []})
    result = mod.review(data)
    assert result["clean"] and result["identical"] == result["blank"] == 1
    data["issues"][b].append("failed")
    with pytest.raises(DataQualityError):
        mod.review(data)


def test_no_unverified_copy(monkeypatch, tmp_path):
    monkeypatch.setattr(mod, "resolve", lambda p, roots: None)
    with pytest.raises(DataQualityError):
        mod.local(tmp_path, "a", "missing", [])


def test_duplicate_cannot_become_a_new_file(monkeypatch, tmp_path):
    saved = dict(ledger={"a": 1})
    objects = dict(titles=dict(retained={"a": 1}), assignment=dict(retained={}), pdfs=saved)
    monkeypatch.setattr(mod, "load", lambda path, _: objects[path.name])
    monkeypatch.setattr(mod, "inspect", lambda *v, **kw: saved)
    monkeypatch.setattr(mod, "requests", lambda _: {})
    with pytest.raises(DataQualityError, match="Repeated"):
        mod.assignments(tmp_path, False)
