"""The reading hosts must receive only their own public document metadata."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_sign_readings as r


def tiny(monkeypatch):
    files = {"finalpage/2019-08-12/100.PDF": ["000012", "20190630", "20190812", "a"*64]}
    monkeypatch.setattr(r, "ORIGINALS", {"server": r.pin(files), "quantitative": r.pin({})})
    return files


def test_signed_public_request_uses_own_host(tmp_path, monkeypatch):
    files = tiny(monkeypatch)
    packet = r.validate("server", files)
    with pytest.raises(DataQualityError):
        r.validate("quantitative", files)
    r.persist(tmp_path / r.FOLDER / "requests", packet)
    assert r.obtain(tmp_path, "server") == packet
    with pytest.raises(DataQualityError):
        r.obtain(tmp_path, "quantitative")
    with pytest.raises(DataQualityError):
        r.audit(tmp_path, "server", dict(packet, other="value"))


@pytest.mark.parametrize("i,value", [(0, "123"), (1, "20190930"), (2, "20190811"), (3, "not-a-hash")])
def test_scope_check_independent_of_manifest_digest(monkeypatch, i, value):
    files = tiny(monkeypatch)
    next(iter(files.values()))[i] = value
    monkeypatch.setitem(r.ORIGINALS, "server", r.pin(files))
    with pytest.raises(DataQualityError):
        r.validate("server", files)


def test_no_text_fallback_or_public_refetch(tmp_path, monkeypatch):
    packet = r.validate("server", tiny(monkeypatch))
    with pytest.raises(DataQualityError, match="Unverified"):
        r.audit(tmp_path, "server", packet)
    monkeypatch.setattr(r, "resolve", lambda *args: ("missing", "a"*64))
    with pytest.raises(DataQualityError, match="native"):
        r.audit(tmp_path, "server", packet)
