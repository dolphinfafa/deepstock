"""Missing source coverage, immutable observations and no network in default operation."""
import gzip
import json

import httpx
import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_us_departure_sources as audit

CK = "0000012345"
KEY = "0000012345-24-000012"
DAY = "2024-12-31"
STAMP = "2026-12-28T00:00:00+00:00"


def plan(i=0):
    path = audit.ENDPOINTS[i]
    return dict(path=path, params=audit.span(path, CK, DAY, "2025-01-01"), accession=KEY)


def row():
    return dict(cik=CK, filing_date=DAY, accession_number=KEY)


def test_exclusion_uses_complete_issuer_day_and_both_endpoints():
    keys = [[CK, KEY, DAY]]
    queue, old = audit.schedule(keys, [plan()])
    assert not audit.inside(plan(), [CK, KEY, "2025-01-01"])
    assert queue == [plan(1)] and len(old) == 1
    with pytest.raises(DataQualityError):
        audit.schedule(keys, [plan(), plan()])
    with pytest.raises(DataQualityError):
        audit.schedule(keys+keys, [])
    for bad in (("other", CK, DAY, "2025-01-01"), (audit.ENDPOINTS[0], CK, DAY, "2025-01-02")):
        with pytest.raises(DataQualityError):
            audit.span(*bad)


def test_verification_of_identity_empty_response_and_pagination():
    good = dict(status="OK", results=[])
    assert audit.unpack(json.dumps(good).encode(), STAMP, plan())["results"] == []
    for bad in (dict(next_url="url"), dict(status="FAILED"), dict(results=None),
                dict(results=[dict(row(), cik="0000000002")]), dict(results=[dict(row(), filing_date="2024-12-30")])):
        with pytest.raises(DataQualityError):
            audit.unpack(json.dumps(dict(good, **bad)).encode(), STAMP, plan())
    with pytest.raises(DataQualityError, match="Repeated"):
        audit.unpack(b'{"status":"OK","results":[],"results":[]}', STAMP, plan())


def test_secret_only_in_request_header_and_local_replay(tmp_path, monkeypatch):
    secret = "example-test-value-789"
    monkeypatch.setattr(audit, "load_env_value", lambda *_: secret)
    calls = []

    def handler(req):
        calls.append(str(req.url))
        assert secret not in str(req.url) and req.headers["authorization"] == "Bearer " + secret
        return httpx.Response(200, json=dict(status="OK", results=[row()]))

    with httpx.Client(transport=httpx.MockTransport(handler)) as c:
        audit.acquire(c, plan(), tmp_path, tmp_path, 4096)
        with pytest.raises(DataQualityError):
            audit.acquire(c, plan(), tmp_path, tmp_path, 4096)
    d, size = audit.open_record(tmp_path, plan())
    assert size and d["results"] == [row()] and len(calls) == 1
    path = audit.entry(tmp_path, plan())
    raw = gzip.decompress(path.read_bytes())
    assert secret.encode() not in raw
    path.write_bytes(gzip.compress(raw.replace(KEY.encode(), b"changed")))
    with pytest.raises(DataQualityError):
        audit.open_record(tmp_path, plan())


@pytest.mark.parametrize("status", [200, 302, 403, 429, 500])
def test_failure_saves_stop_once_and_never_retries(tmp_path, monkeypatch, status):
    monkeypatch.setattr(audit, "load_env_value", lambda *_: "fake-secret-000000")
    calls = []

    def handler(req):
        calls.append(str(req.url))
        return httpx.Response(status, json={"next_url": "more", "status": "OK", "results": []})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        for _ in range(2):
            with pytest.raises(DataQualityError):
                audit.acquire(client, plan(), tmp_path, tmp_path, 4096)
    event = (tmp_path / "blocked.json").read_text()
    assert len(calls) == 1 and "fake-secret" not in event and json.loads(event)["status"] == status
    assert (tmp_path / "review").exists() == (status == 200) and not audit.entry(tmp_path, plan()).exists()
