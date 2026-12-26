"""Explicit supplemental requests must never weaken the base admission rules."""
from __future__ import annotations
import json
import pytest

from deepstock.data.cn_panel import Archive, FIELDS
from deepstock.data.store import DataQualityError
import scripts.capture_cn_statement_versions as c

CODES = ["000001.SZ", "600001.SH"]
REV = "c" * 40


def fetch(req):
    fields = FIELDS["income"].split(",")
    row = [req.params["ts_code"], "20140401", "20140501", "20131231", req.params["report_type"], 1200, "0"]
    return json.dumps({"code": 0, "data": {"fields": fields, "items": [row]}}).encode()


def test_separate_types_and_development_only():
    five, four = (c.request(CODES[0], k) for k in c.TYPES)
    assert five.key != four.key and five.params["report_type"] == "5"
    assert five.params["end_date"] == "20201231" and four.params["start_date"] == "20100101"
    for code, kind in [(CODES[0], "1"), ("300001.SZ", "4"), ("600001", "5")]:
        with pytest.raises(DataQualityError):
            c.request(code, kind)


def test_substitution_is_detected_before_admitting_a_manifest(tmp_path):
    def other(req):
        return fetch(c.request(CODES[0], "4"))

    with pytest.raises(DataQualityError):
        c.records(Archive(tmp_path, other), c.request(CODES[0], "5"), offline=False)
    assert not (tmp_path / "manifests").exists()


def test_resumable_phases_and_immutable_pins(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "SIZES", {"priority": 1, "development": 2})
    a = Archive(tmp_path, fetch)
    c.collect(a, CODES, REV, offline=False, scope="priority")
    path = tmp_path / "manifests/priority.json"
    saved = path.read_bytes()
    c.collect(a, CODES, REV, offline=False)
    assert a.downloaded == 4 and a.reused == 2 and path.read_bytes() == saved
    m = tmp_path / "manifests/development.json"
    packet = json.loads(m.read_bytes())
    assert packet["rows"] == {"4": 2, "5": 2} and not packet["strategy_input_approved"]
    assert packet["requests"] == 4
    reader = Archive(tmp_path)
    c.collect(reader, CODES, "d" * 40, offline=True)
    assert reader.reused == 4 and not reader.downloaded
    for codes in (CODES[::-1], CODES[:1], [CODES[0], CODES[0]]):
        with pytest.raises(DataQualityError):
            c.collect(reader, codes, REV, offline=True)
    m.write_text(json.dumps(dict(packet, rows={"4": 1})))
    with pytest.raises(DataQualityError):
        c.collect(reader, CODES, REV, offline=True)
    m.unlink()
    with pytest.raises(DataQualityError):
        c.collect(reader, CODES, REV, offline=True)
    assert not m.exists()


def test_missing_receipt_and_storage_boundaries(tmp_path):
    with pytest.raises(DataQualityError):
        c.records(Archive(tmp_path, fetch), c.request(CODES[0], "4"), offline=True)
    assert not list(tmp_path.iterdir())
    for a, b in [(tmp_path, tmp_path), (tmp_path, tmp_path / "new"), (tmp_path / "base", tmp_path)]:
        with pytest.raises(DataQualityError):
            c.run(a, b, False, "development")
