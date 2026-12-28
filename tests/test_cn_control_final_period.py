"""Original one-issuer public query boundary."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_final_period as tail


def prior(monkeypatch):
    monkeypatch.setitem(tail.IDENTITIES, tail.CODE, tail.pin("org"))
    row = [tail.CODE, "org", "20150326", "20150430"]
    heard = dict(queue=[row], original={})
    return (dict(heard, host="server"), dict(heard, host="quantitative"),
            dict(host="quantitative", inputs=tail.SCOPE[:2], windows=[row+["ok"]]))


def test_adjacent_interval(monkeypatch):
    server, local, completed = prior(monkeypatch)
    assert tail.assignment(server, local, completed) == [tail.CODE, "org", "20150501", "20160430"]
    local["original"] = {"key": [tail.CODE, "20150430", "20150501", 0, 0]}
    with pytest.raises(DataQualityError):
        tail.assignment(server, local, completed)


def test_incomplete_or_unsafe_capture(tmp_path, monkeypatch):
    server, local, completed = prior(monkeypatch)
    completed["windows"] = []
    with pytest.raises(DataQualityError):
        tail.assignment(server, local, completed)
    with pytest.raises(DataQualityError):
        tail.acquire(tmp_path, authorization=None)
    assert not list(tmp_path.iterdir())


def test_requires_half_and_full_year(monkeypatch):
    monkeypatch.setattr(tail, "check", lambda *a: None)
    monkeypatch.setattr(tail, "classify", lambda p: dict(standard=True, period=p, form="full"))
    rows = [[0, 0, p, 0, 0, 0, 0, "dated"] for p in ("20150630", "20151231")]
    tail.validate(rows, [])
    rows[0][-1] = "unknown"
    with pytest.raises(DataQualityError):
        tail.validate(rows, [])
