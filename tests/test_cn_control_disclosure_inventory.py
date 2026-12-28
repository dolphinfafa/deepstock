"""Protect the identity and history of the selected control."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import cn_control_disclosure_inventory as mod


def test_source_identity_and_order(monkeypatch):
    monkeypatch.setattr(mod, "ORG", mod.pin("confirmed"))
    assert mod.assignments("confirmed") == [["002564", "confirmed", f"{y}0101", f"{y}1231"]
                                             for y in (2015, 2014, 2013)]
    with pytest.raises(DataQualityError):
        mod.assignments("other")


def test_inventory_must_exist_on_proper_host(tmp_path):
    assert mod.earlier(tmp_path, "quantitative") == (None, {})
    for role in ("server", "other"):
        with pytest.raises(DataQualityError):
            mod.earlier(tmp_path, role)


def test_scan_excludes_later_directory_only(monkeypatch, tmp_path):
    old, added = tmp_path / "earlier", tmp_path / mod.ROOT / "additional"
    monkeypatch.setattr(mod, "stores", lambda _: [old, added])

    def resolve(path, roots):
        assert roots == [old]
        return ("file", "version") if path == "a" else None

    monkeypatch.setattr(mod, "resolve", resolve)
    monkeypatch.setattr(mod, "observation", lambda *v: list(v))
    assert mod.files(tmp_path, ["a", "b"]) == {"a": ["file", "version"]}


def test_require_original_days(monkeypatch, tmp_path):
    monkeypatch.setattr(mod, "load", lambda *_: {"controls": [dict(code="002565.SZ", different=True)]*53})
    with pytest.raises(DataQualityError, match="Changed control"):
        mod.server(tmp_path)
