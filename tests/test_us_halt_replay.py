"""The operational halt pilot is read-only. A later alert is a new observation, never an edit."""
from datetime import datetime, timezone
from hashlib import sha256
import json

import pytest

from deepstock.data.nasdaq_halts import NDAQ_NS
from deepstock.data.store import DataQualityError
from scripts import report_us_halt_replay as replay

DAY = "12/07/2026"


def response():
    body = (f'<rss xmlns:ndaq="{NDAQ_NS}"><channel><title>Halt</title>'
            "<pubDate>Mon, 07 Dec 2026 15:00:00 GMT</pubDate><item>"
            f"<ndaq:HaltDate>{DAY}</ndaq:HaltDate><ndaq:HaltTime>10:00:00.250</ndaq:HaltTime>"
            "<ndaq:IssueSymbol>EX</ndaq:IssueSymbol><ndaq:Market>NYSE</ndaq:Market>"
            "<ndaq:ReasonCode>T1</ndaq:ReasonCode></item></channel></rss>")
    t = datetime(2026, 12, 7, 15, 0, 0, tzinfo=timezone.utc).isoformat()
    later = "2026-12-07T15:00:02+00:00"
    capture = dict(body=body, requested_at=t, observed_at=later, url=replay.FEED_URL, http_status=200)
    state = dict(poll_id=1, status="ok", requested_at_utc=t, observed_at_utc=later, http_status=200,
                 feed_pub_date=t, content_sha256=sha256(body.encode()).hexdigest(), error=None,
                 item_count=1, unparsed_items=0)
    return capture, state


@pytest.mark.parametrize(("field", "value"), [
    ("http_status", 201), ("status", "stale"), ("content_sha256", "new"), ("error", "failed"),
    ("item_count", 2), ("unparsed_items", 1), ("feed_pub_date", None),
    ("requested_at_utc", "2026-12-07T15:00:01+00:00"), ("observed_at_utc", "2026-12-07T15:00:01+00:00"),
])
def test_wrong_status_or_metadata_rejected(field, value):
    cap, r = response()
    with pytest.raises(DataQualityError):
        replay.decode(cap, {**r, field: value}, [DAY])


def test_failed_request_is_not_a_valid_empty_feed():
    cap, r = response()
    cap.update(body=None, http_status=None, error="timeout")
    r.update(status="timeout", error="timeout", http_status=None, content_sha256=None, feed_pub_date=None, item_count=0)
    assert replay.decode(cap, r, [DAY]) == []
    with pytest.raises(DataQualityError):
        replay.decode(dict(cap, error=None), r, [DAY])
    with pytest.raises(DataQualityError):
        replay.decode(cap, dict(r, item_count=1), [DAY])


def test_receipt_day_freshness_and_source_checked():
    cap, r = response()
    item, = replay.decode(cap, r, [DAY])
    assert item["halt_at_et"] == "2026-12-07T10:00:00.250000-05:00"
    with pytest.raises(DataQualityError):
        replay.decode(cap, r, ["12/08/2026"])
    with pytest.raises(DataQualityError):
        replay.decode(dict(cap, url="https://example.org/"), r, [DAY])
    later = "2026-12-07T15:05:01+00:00"
    with pytest.raises(DataQualityError):
        replay.decode(dict(cap, observed_at=later), dict(r, observed_at_utc=later), [DAY])


def test_blank_and_reason_only_changes_leave_originals_untouched():
    cap, r = response()
    item, = replay.decode(cap, r, [DAY])
    key = item["halt_key"]
    originals, latest, changes, resumes = {}, {}, replay.defaultdict(list), []
    sample = dict(item, ReasonCode="T3", ResumptionDate=DAY, ResumptionTradeTime="10:15:00",
                  resumption_trade_at_et="2026-12-07T10:15:00-05:00")
    for i, v in enumerate([item, item, sample, sample, item, sample, dict(sample, ReasonCode="D")], 1):
        replay.observe(v, dict(r, poll_id=i), originals, latest, changes, resumes)
    assert originals[key][4] == "T1" and originals[key][-2:] == [1, 7]
    assert [v[2] for v in changes[key]] == ["T1", "T3", "T1", "T3", "D"]
    assert len(resumes) == 1 and resumes[0][-1] == 3
    with pytest.raises(DataQualityError):
        replay.observe(item, r, originals, latest, changes, resumes)


def test_verified_body_and_version(tmp_path):
    payload = json.dumps(response()[0]).encode()
    raw = tmp_path / "body"
    raw.write_bytes(payload)
    v = "1" * 64
    document = dict(provider="NasdaqTrader", origin="provider_response", id=v, market="US",
                    contract=dict(endpoint="tradehalts-rss"), raw_sha256=sha256(payload).hexdigest())

    class Store:
        def get(self, version):
            return document

        def verified_path(self, manifest, layer):
            assert layer == "raw"
            return raw

    store = Store()
    assert replay.receipt(store, {"capture_version": v})[0] == response()[0]
    with pytest.raises(DataQualityError):
        replay.receipt(store, {"capture_version": "2" * 64})
    raw.write_bytes(payload + b" ")
    with pytest.raises(DataQualityError):
        replay.receipt(store, {"capture_version": v})


def test_no_database_creation_on_missing_root(tmp_path):
    import sqlite3
    with pytest.raises(sqlite3.OperationalError):
        replay.snapshot(tmp_path)
    assert not list(tmp_path.iterdir())
