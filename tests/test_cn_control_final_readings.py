"""Require both byte and text provenance on retained company documents."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_final_readings as check


def test_original_required(monkeypatch, tmp_path):
    monkeypatch.setattr(check, "resolve", lambda *a: None)
    with pytest.raises(DataQualityError):
        check.local(tmp_path, "absent", ["a"])
    monkeypatch.setattr(check, "resolve", lambda *a: ("sample", "v"))
    monkeypatch.setattr(check, "observation", lambda *a: ["different"])
    with pytest.raises(DataQualityError):
        check.local(tmp_path, "modified", ["a"])


def test_replay_needs_complete_receipts(monkeypatch, tmp_path):
    packet = dict(ledger={"x": ["v"]})
    monkeypatch.setattr(check, "load", lambda *a: packet)
    monkeypatch.setattr(check, "inspect", lambda *a: packet)
    monkeypatch.setattr(check, "requests", lambda *a: {})
    with pytest.raises(DataQualityError):
        check.audit(tmp_path)
    packet["ledger"] = {str(i): ["v"] for i in range(22)}
    monkeypatch.setattr(check, "local", lambda base, p, receipt: (True, p))
    monkeypatch.setattr(check, "review", lambda data: {"accepted": data})
    result = check.audit(tmp_path)
    assert len(result["records"]) == 22
    assert result["records"]["21"] == dict(text="21", source="v", accepted=True)
