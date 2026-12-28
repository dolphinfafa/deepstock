"""Do not widen previous publication scopes or hide retained copies."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_final_titles as last
from scripts import cn_control_next_titles as screen


def test_only_one_scope_and_dated(monkeypatch):
    item = [last.CODE, "p", "a", 1, 50, "org", last.START, "dated"]
    monkeypatch.setattr(screen, "selected", lambda item, end: {"end": end})
    bounds = [(last.CODE, last.START, last.END)]
    assert last.detail(item, scope=bounds)["end"] == last.END
    for scope in ([], bounds*2, [("002564", last.START, last.END)]):
        with pytest.raises(DataQualityError):
            last.detail(item, scope=scope)
    with pytest.raises(DataQualityError):
        last.detail(item)
    item[-1] = "missing"
    with pytest.raises(DataQualityError):
        last.detail(item, scope=bounds)


def test_other_archives_only(tmp_path, monkeypatch):
    folder = tmp_path / last.ROOT / "additional"
    monkeypatch.setattr(last, "stores", lambda base: [tmp_path, folder])
    monkeypatch.setattr(last, "resolve", lambda p, stores: ("old", stores) if p == "known" else None)
    monkeypatch.setattr(last, "observation", lambda *pair: pair)
    assert last.existing(tmp_path, {"new", "known"}) == {"known": ("old", [tmp_path])}
