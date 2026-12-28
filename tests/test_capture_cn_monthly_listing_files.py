from datetime import datetime
from hashlib import sha256
import json
from types import SimpleNamespace

import httpx
import pytest

from deepstock.data.store import DataQualityError


from scripts.capture_cn_monthly_listing_files import (
    ATTEMPT, FILE_LIMIT, INTERRUPTED, INTERRUPTED_AT, RESERVE, TOTAL, URL, body, capture, check_prefix,
    inspect, interruption, pin, safe_size, validate,
)


PATH = "finalpage/2014-06-25/1200005490.PDF"


@pytest.mark.parametrize("size,used,free", [
    (-1, 0, RESERVE), (1, TOTAL, RESERVE+100), (FILE_LIMIT+1, 0, RESERVE+FILE_LIMIT+20),
    (100, TOTAL-100, RESERVE+99), (True, 0, RESERVE+2),
])
def test_resource_limits(size, used, free):
    with pytest.raises(DataQualityError):
        safe_size(size, used, free)


def test_budget_boundary():
    safe_size(FILE_LIMIT, TOTAL-FILE_LIMIT, RESERVE+FILE_LIMIT)


def test_single_request_exact_receipt(tmp_path, monkeypatch):
    calls = []
    def serve(request):
        calls.append(str(request.url))
        return httpx.Response(200, content=b"%PDF-1.4\n%%EOF")
    monkeypatch.setattr("scripts.capture_cn_monthly_listing_files.time.sleep", lambda _: None)
    monkeypatch.setattr("scripts.capture_cn_monthly_listing_files.shutil.disk_usage",
                        lambda _: SimpleNamespace(free=RESERVE+TOTAL))
    ledger = tmp_path / "attempts" / (pin(PATH)+".json")
    target = tmp_path / "pdf" / "1200005490.pdf"
    with httpx.Client(transport=httpx.MockTransport(serve)) as client:
        args = tmp_path, PATH, 0, client, 0, ledger, target
        capture(*args)
        entry = json.loads(target.with_suffix(".json").read_bytes())
        assert entry["sha256"] == sha256(target.read_bytes()).hexdigest()
        assert validate(json.loads(ledger.read_bytes()), entry, PATH, 0, 0, None)
        with pytest.raises(DataQualityError):
            capture(*args)
        assert calls == [URL+PATH]


@pytest.mark.parametrize("status", [301, 403, 429, 500])
def test_refusal_prevents_later_capture(tmp_path, status):
    calls = []
    def refuse(request):
        calls.append(request)
        return httpx.Response(status, headers={"Location": "https://example.org/"})
    with httpx.Client(transport=httpx.MockTransport(refuse)) as client:
        with pytest.raises(DataQualityError):
            body(client, PATH, tmp_path, 0)
        assert json.loads((tmp_path / "refused.json").read_bytes())["status"] == status
        with pytest.raises(DataQualityError):
            capture(tmp_path, PATH, 0, client, 0, tmp_path/"ledger", tmp_path/"target")
        assert len(calls) == 1


@pytest.mark.parametrize("content", [b"bad", b"%PDF-1.4", b"other%%EOF"])
def test_incomplete_payload(tmp_path, content, monkeypatch):
    monkeypatch.setattr("scripts.capture_cn_monthly_listing_files.shutil.disk_usage",
                        lambda _: SimpleNamespace(free=RESERVE+TOTAL))
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, content=content))) as client:
        with pytest.raises(DataQualityError):
            body(client, PATH, tmp_path, 0)


@pytest.mark.parametrize("path,index,start", [("other", 0, "01"), (PATH, 1, "01"), (PATH, 0, "03")])
def test_clock_and_identity(path, index, start):
    attempt = dict(start="2026-12-28T08:00:"+start+"+00:00", path=path, index=index)
    with pytest.raises(DataQualityError):
        validate(attempt, dict(path=PATH, nbytes=1, received_at="2026-12-28T08:00:02+00:00"), PATH, 0, 0, None)


def test_no_live_capture_in_offline_mode(tmp_path):
    with pytest.raises(DataQualityError):
        capture(tmp_path, PATH, 0, None, 0, tmp_path/"ledger", tmp_path/"target")
    with pytest.raises(DataQualityError):
        inspect(tmp_path, 2)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("cap", [0, TOTAL+1, True, 7])
def test_subcollection_has_a_smaller_limit(cap):
    with pytest.raises(DataQualityError):
        safe_size(8, 0, RESERVE+20, cap=cap)


def test_lost_headers_exception_is_bound_to_one_path_and_attempt(tmp_path):
    earlier = datetime.fromisoformat("2026-12-28T09:16:43.528246+00:00")
    original = dict(path=INTERRUPTED, index=655, start=INTERRUPTED_AT)
    assert interruption(tmp_path, INTERRUPTED, 655, original, earlier) == tmp_path/"reconnect"/(ATTEMPT+".json")
    for changed in (dict(original, path=PATH), dict(original, start=earlier.isoformat()), dict(original, index=656)):
        with pytest.raises(DataQualityError):
            interruption(tmp_path, INTERRUPTED, 655, changed, earlier)
    with pytest.raises(DataQualityError):
        check_prefix([{}]*655, 1279785144)
    (tmp_path/"refused.json").write_bytes(b"{}")
    with pytest.raises(DataQualityError):
        interruption(tmp_path, INTERRUPTED, 655, original, earlier)


def test_no_generic_second_attempt(tmp_path):
    with pytest.raises(DataQualityError):
        capture(tmp_path, PATH, 655, object(), 0, tmp_path/"ledger", tmp_path/"target", reconnect=True)
