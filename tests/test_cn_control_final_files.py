"""Require both the original title list and all supporting receipts."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_final_files as files


def test_only_registered_three(monkeypatch):
    choices = {str(i): dict(day="20150926", kind=["option"]) for i in range(3)}
    monkeypatch.setattr(files, "FIRST", files.pin(choices))
    assert files.initial(dict(choices, extra=dict(day="20150925", kind=["option"]))) == choices
    choices["0"]["kind"] = []
    with pytest.raises(DataQualityError):
        files.initial(choices)


def test_missing_offline_or_previous_refusal(tmp_path, monkeypatch):
    monkeypatch.setattr(files, "REQUESTS", files.pin({"p": {}}))
    monkeypatch.setattr(files, "initial", lambda keys: keys)
    monkeypatch.setattr(files, "resolve", lambda *a: None)
    monkeypatch.setattr(files, "account", lambda *a, **kw: (0, []))
    with pytest.raises(DataQualityError, match="Missing"):
        files.inspect(tmp_path, {"p": {}}, first=True)
    root = tmp_path / files.ROOT / "additional"
    root.mkdir(parents=True, exist_ok=True)
    (root / "refused.json").touch()
    with pytest.raises(DataQualityError, match="Refusal"):
        files.inspect(tmp_path, {"p": {}}, first=True, client=object())


def test_no_alternate_download_scope(tmp_path):
    with pytest.raises(DataQualityError):
        files.acquire(tmp_path, first=1, authorization=(files.PLAN, files.REQUESTS, files.FIRST))
    assert not list(tmp_path.iterdir())
