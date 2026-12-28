"""Limit additional public documents to a validated exact inventory."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_control_disclosure_files as mod


def test_initial_set_is_not_only_a_count(monkeypatch):
    records = {str(i): dict(kind=["release" if i < 6 else "other"]) for i in range(7)}
    wanted = {k: v for k, v in records.items() if k != "6"}
    monkeypatch.setattr(mod, "FIRST", mod.pin(wanted))
    assert mod.initial(records) == wanted
    records["0"]["kind"].append("other")
    with pytest.raises(DataQualityError):
        mod.initial(records)


def test_no_implicit_fetch(tmp_path):
    with pytest.raises(DataQualityError):
        mod.acquire(tmp_path, first=True, authorization=None)
    with pytest.raises(DataQualityError):
        mod.inspect(tmp_path, {})
    assert not list(tmp_path.iterdir())


def test_require_verified_server_scope(monkeypatch, tmp_path):
    document = dict(documents={}, retained={})
    monkeypatch.setattr(mod, "manifest", lambda _: document)
    monkeypatch.setattr(mod, "load", lambda p, _: document if p.name == "titles" else
                        dict(host="quantitative", source=mod.PUBLICATIONS))
    with pytest.raises(DataQualityError, match="assignment"):
        mod.requests(tmp_path)
