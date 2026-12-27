"""Only five approved C1 files are eligible for retrieval. Earlier receipts are immutable."""
import json
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_dated_excerpts as reader


def test_fixed_paths_and_total_reserve():
    assert reader.pin([reader.CONFIRMED, reader.SELECTION, reader.EXCERPTS, reader.LISTINGS]) == reader.REQUEST
    assert len(reader.EXCERPTS) == 5 and len(reader.LISTINGS) == 2
    assert reader.quota(reader.RESERVE + reader.BUDGET, 0) == reader.MAXIMUM
    assert reader.quota(reader.RESERVE + reader.BUDGET, reader.BUDGET-19) == 19
    for free, total in ((reader.RESERVE, 0), (10**14, reader.BUDGET)):
        with pytest.raises(DataQualityError):
            reader.quota(free, total)


def test_offline_missing_closed_and_refused_excerpts_do_not_request(tmp_path, monkeypatch):
    monkeypatch.setattr(reader, "retrieve", lambda *_: pytest.fail("network"))
    with pytest.raises(DataQualityError, match="Missing"):
        reader.read(tmp_path)
    (tmp_path / "receipts.json").write_text("{}")
    with pytest.raises(DataQualityError, match="Missing"):
        reader.read(tmp_path, object())
    (tmp_path / "refused.json").write_text("{}")
    with pytest.raises(DataQualityError, match="refusal"):
        reader.read(tmp_path, object())


def test_excerpts_require_every_digest_and_receipt(tmp_path, monkeypatch):
    ledger = {p: [reader.pin(p), "2026-12-27T17:54:24+00:00", 120] for p in reader.EXCERPTS}
    monkeypatch.setattr(reader, "resolve", lambda p, roots: [p, p])
    monkeypatch.setattr(reader, "observation", lambda p, _v: ledger[p])
    (tmp_path / "receipts.json").write_text(json.dumps(ledger))
    assert reader.read(tmp_path) == ledger
    ledger[next(iter(ledger))][0] = "wrong"
    with pytest.raises(DataQualityError, match="Different"):
        reader.read(tmp_path)
