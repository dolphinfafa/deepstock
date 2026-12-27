"""Preserve a bad font mapping for review without silently repairing the numeric cell."""
import gzip
import json

import pytest

from deepstock.data.store import DataQualityError, digest
from scripts import cn_prior_text as readings
from scripts.cn_prior_fields import document


def text(value):
    return dict(pages=dict(pdfium=["ok", "2.00"], pypdf=["ok", value]),
                issues=dict(pdfium=[], pypdf=[]), readers=readings.VERSIONS)


def test_ordinary_cache_bytes_unchanged():
    data = text("\u4e00\U00020004")
    body, raw = readings.encode_reading(data)
    assert body == dict(data=data, proof=readings.pin(data))
    assert raw == json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def test_lone_codepoint_retained_with_page_warning_and_no_two_reader_approval(monkeypatch, tmp_path):
    bad = "-2.\udbc000 \udec1"
    record = text(bad)
    monkeypatch.setattr(readings, "extract", lambda path: text(bad))
    source = tmp_path / "test.pdf"
    source.write_bytes(b"inert fixture")
    sha = digest(source)
    folder = tmp_path / "native"
    data, proof = readings.cached(source, sha, folder)
    assert data["issues"] == dict(pdfium=[], pypdf=[[2, "UnpairedSurrogate"]])
    assert data["pages"] == record["pages"]
    assert readings.encode_reading(data)[0]["proof"] == proof
    assert readings.cached(source, sha, folder, refresh=True) == (data, proof)
    assert readings.cached(source, sha, folder) == (data, proof)
    raw = gzip.decompress((folder / (sha + ".json.gz")).read_bytes())
    assert b"\\udbc0" in raw and b"\\udec1" in raw and b"\\ufffd" not in raw
    checked = document(data, "000950", "20110930", proof)
    assert not checked["complete"] and not checked["common"]


def test_combining_two_codepoints_in_a_roundtrip_is_rejected():
    with pytest.raises(DataQualityError, match="Lossy"):
        readings.encode_reading(text("\ud800\udc00"))
