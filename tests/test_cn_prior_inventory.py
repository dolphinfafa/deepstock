"""Isolated public inventory, bounded response and cache checks."""
import gzip
from hashlib import sha256
import json

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_cn_prior_documents as capture
from scripts import cn_prior_text as text
from scripts import report_cn_prior_inventory as catalog

PART = "finalpage/2018-04-20/123.PDF"
URL = capture.URL + PART


def test_cache_requires_identical_original_and_readers(tmp_path, monkeypatch):
    path = tmp_path / "f.pdf"
    path.write_bytes(b"test")
    key = sha256(path.read_bytes()).hexdigest()
    item = dict(pages={"r": ["x"]}, issues={"r": []}, readers=text.VERSIONS)
    monkeypatch.setattr(text, "extract", lambda f: item)
    folder = tmp_path / "private"
    baseline = text.prepare({PART: (path, key)}, folder)
    assert text.prepare({PART: (path, key)}, folder, refresh=True) == baseline
    assert baseline["documents"] == baseline["pages"] == 1
    cache = next(folder.glob("*.gz"))
    record = json.loads(gzip.decompress(cache.read_bytes()))
    record["data"]["pages"]["r"].append("wrong")
    cache.write_bytes(gzip.compress(json.dumps(record).encode()))
    with pytest.raises(DataQualityError):
        text.cached(path, key, folder)
    with pytest.raises(DataQualityError):
        text.cached(path, "f" * 64, folder, refresh=True)


def test_hash_scope_includes_full_path_day_period_and_size(monkeypatch):
    items = {PART: ["20180331", "000001", 200]}
    monkeypatch.setattr(capture, "EXISTING", capture.pin(items))
    capture.check_inputs(items, capture.EXISTING)
    with pytest.raises(DataQualityError):
        capture.check_inputs(items)
    for bad in ({PART: ["20180630", "000001", 200]}, {PART: ["20180331", "000001", 0]},
                {PART: ["20180331", "abc", 200]}, {"../" + PART: items[PART]},
                {PART: items[PART], PART.replace("04-20", "04-25"): items[PART]}):
        monkeypatch.setattr(capture, "EXISTING", capture.pin(bad))
        with pytest.raises(DataQualityError):
            capture.check_inputs(bad, capture.EXISTING)


def test_only_original_response_under_budget():
    def answer(req):
        return httpx.Response(200, request=req, content=b"abcd")
    with httpx.Client(transport=httpx.MockTransport(answer)) as client:
        assert capture.Bounded(client, 4).get(URL).content == b"abcd"
        for address, limit in [(URL, 3), ("https://example.invalid/" + PART, 40), (URL + "?other", 4)]:
            with pytest.raises(DataQualityError):
                capture.Bounded(client, limit).get(address)
    with httpx.Client(transport=httpx.MockTransport(lambda q: httpx.Response(403))) as client:
        with pytest.raises(DataQualityError):
            capture.Bounded(client, 4).get(URL)


def test_same_date_and_later_versions_do_not_enter_earlier_request(monkeypatch):
    row = ["000001.SZ", "20180331", "20180420", "h", "20190420", "?", "20190430", "interim",
           "20190331", "20190420", "previously_available"]
    def entry(period, stamp):
        return ["000001", "finalpage/" + stamp + "/123.PDF", period, 0, 100, "EX"]
    entries = [entry("20180331", "2018-04-20"), entry("20190331", "2019-04-20"),
               entry("20190331", "2019-04-30"), entry("20190331", "2019-06-01")]
    monkeypatch.setattr(catalog, "metadata", lambda e: False)
    monkeypatch.setattr(catalog, "fits", lambda e, p: p == e[2])
    monkeypatch.setattr(catalog, "check_entry", lambda e, c: e[1][10:20].replace("-", ""))
    requests, lookup, related = catalog.selected([row], {"000001": entries})
    assert len(requests) == len(related) == len(lookup) == 2
    assert set(lookup) == {e[1] for e in entries[:2]}
    assert {role for role, *_ in requests["000001", "20190331"]} == {"comparison", "current"}
