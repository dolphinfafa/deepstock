"""Scanned number leads never become exact, native C1 witnesses."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_original_scans as scan


def boxes(*raw):
    return [[0, j, word] for j, word in enumerate(raw)]


def test_signed_ocr_candidates_include_duplicate_positions_and_no_plaintext():
    row = boxes("1,000.10", "-2,000.25", "1,000.10")
    lines = [boxes("1.00"), row, boxes("1,000.1")]
    assert scan.hits(lines, scan.amount(100010)) == [
        dict(line=2, positions=[0, 2], count=3, proof=scan.pin(row))]
    assert scan.hits(lines, scan.amount(-200025))[0]["positions"] == [1]
    assert not scan.hits(lines, scan.amount(200025))


def test_profiles_replay_without_capture_and_fail_on_low_space(tmp_path, monkeypatch):
    saved = []
    monkeypatch.setattr(scan, "verify", lambda base: {})
    monkeypatch.setattr(scan, "register", lambda *args, **kwargs: saved.append((args[4], kwargs["capture"])))
    monkeypatch.setattr(scan, "RESERVE", 0)
    scan.profiles(tmp_path)
    assert saved == [(scan.RECEIPTS[p], False) for p in scan.PROFILES]
    assert not (tmp_path / scan.SUBDIR).exists()
    monkeypatch.setattr(scan, "RESERVE", 10**30)
    with pytest.raises(DataQualityError, match="space"):
        scan.profiles(tmp_path)


def test_repeated_hits_cannot_replace_a_supplier_field(tmp_path, monkeypatch):
    path = next(iter(scan.TARGET))
    issuer, period, _, sha = scan.TARGET[path]
    monkeypatch.setattr(scan, "TARGET", {path: (issuer, period, 1, sha)})
    monkeypatch.setattr(scan, "page_rows", lambda root, key, page: [boxes("1,000.10", "1,000.20")])
    t = dict(exact=[path], amount=scan.amount(100010))
    raw = dict(records=[dict(terms=dict(annual=t))], documents={path: dict(issuer=issuer, period=period)})
    checked = dict(documents={path: dict(current=None, displayed=None)})
    r = scan.inspect(tmp_path, raw, checked)[path]
    assert not r["substitute"] and not r["native"] and all(r["occurrences"].values())
    checked["documents"][path]["current"] = t["amount"]
    with pytest.raises(DataQualityError, match="native"):
        scan.inspect(tmp_path, raw, checked)
