"""Exercise refusal, receipt and resource gates with synthetic calls."""
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_control_daily as mod


def test_request_requires_confirmation(tmp_path):
    for first, keys in [(True, (mod.REQUESTS, mod.INVENTORY)), (1, (mod.INVENTORY, mod.REQUESTS))]:
        with pytest.raises(DataQualityError):
            mod.acquire(tmp_path, first=first, authorization=keys)
    assert not list(tmp_path.iterdir())


def test_repeated_attempt_cannot_reach_service(tmp_path, monkeypatch):
    monkeypatch.setattr(mod.shutil, "disk_usage", lambda _: SimpleNamespace(free=30*2**30))
    monkeypatch.setattr(mod, "verified", lambda *args: None)
    calls = []

    def trial(arg):
        calls.append(arg)
        return {}

    req = dict(issuer="synthetic")
    assert mod.attempt(tmp_path, req, ["x"], {}, trial) == {}
    with pytest.raises(FileExistsError):
        mod.attempt(tmp_path, req, ["x"], {}, trial)
    (tmp_path / "stopped.json").touch()
    with pytest.raises(DataQualityError):
        mod.attempt(tmp_path, {}, ["x"], {}, trial)
    assert calls == [req]


def test_refuse_oversize_and_failed_response(tmp_path, monkeypatch):
    monkeypatch.setattr(mod.shutil, "disk_usage", lambda _: SimpleNamespace(free=30*2**30))
    with pytest.raises(DataQualityError, match="too large"):
        mod.attempt(tmp_path, {}, ["x"], {}, lambda _: "x"*mod.LIMIT)
    with pytest.raises(DataQualityError):
        mod.attempt(tmp_path, {}, ["x"]*175, {}, lambda _: pytest.fail("reached service"))
    monkeypatch.setattr(mod.shutil, "disk_usage", lambda _: SimpleNamespace(free=12*2**30))
    with pytest.raises(DataQualityError):
        mod.attempt(tmp_path, {}, ["x"], {}, lambda _: pytest.fail("reached service"))
