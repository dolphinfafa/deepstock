"""Development samples only. No xtquant import or credentials needed."""
import hashlib
import json

import pandas as pd
import pytest

from deepstock.data import qmt_status as status
from deepstock.data.qmt_runtime import verify_receipt
from deepstock.data.store import DataQualityError, digest, write_json
from scripts.probe_cn_status import report


DAY = "20120131"
SYMBOLS = ["600001.SH", "600002.SH", "600003.SH"]
CASES = {DAY: {"a": SYMBOLS[:1], "b": SYMBOLS[1:2], "reference": SYMBOLS[2:]}}


def pin(monkeypatch):
    value = json.dumps(CASES, sort_keys=True, separators=(",", ":")).encode()
    monkeypatch.setattr(status, "CASES_SHA256", hashlib.sha256(value).hexdigest())


def frame(day=DAY, flag=1):
    stamp = int(pd.Timestamp(day, tz="Asia/Shanghai").timestamp() * 1000)
    return pd.DataFrame({"time": [stamp], "suspendFlag": [flag], "close": [4321]})


class Feed:
    def __init__(self):
        self.calls = []

    def download_his_st_data(self):
        self.calls.append("history")

    def get_his_st_data(self, code):
        return {"*ST": [["20111231", "20120501"]]} if code == SYMBOLS[0] else {}

    def download_history_data2(self, codes, period, start_time, end_time, callback, incrementally):
        assert codes == SYMBOLS and period == "1d" and start_time == end_time == DAY
        assert incrementally is False
        callback({"finished": len(codes)})
        self.calls.append("daily")

    def get_market_data_ex(self, fields, codes, period, start, end, count, adjustment, fill):
        assert fields == ["time", "suspendFlag"] and codes == SYMBOLS
        assert period == "1d" and start == end == DAY and count == -1 and adjustment == "none" and not fill
        return {SYMBOLS[0]: frame(), SYMBOLS[1]: frame(flag=-1)}


def test_unpinned_samples_fail_before_any_call(tmp_path):
    feed = Feed()
    with pytest.raises(DataQualityError, match="exact"):
        status.collect_status(feed, CASES, tmp_path)
    assert not feed.calls and not list(tmp_path.iterdir())


def test_minimal_evidence_replays_and_is_hash_bound(tmp_path, monkeypatch):
    pin(monkeypatch)
    feed = Feed()
    summary = status.collect_status(feed, CASES, tmp_path)
    assert feed.calls == ["history", "daily"]
    assert summary["groups"] == {"a": {"cases": 1, "suspended": 1, "st_interior": 1},
                                 "b": {"cases": 1, "resumed": 1, "no_ranges": 1},
                                 "reference": {"cases": 1, "no_row": 1, "no_ranges": 1}}
    assert not summary["announcement_timestamps"] and not summary["strategy_input_approved"]
    assert not summary["returns_evaluated"] and not any(s in json.dumps(summary) for s in SYMBOLS)
    evidence = tmp_path / "status-evidence.json"
    assert "close" not in evidence.read_text() and "4321" not in evidence.read_text()
    request = tmp_path / "request.json"
    write_json(request, {"schema": status.SCHEMA, "symbols": SYMBOLS, "cases": CASES})
    receipt = {"status": "complete", "request_sha256": digest(request), "finished_at_utc": "2026-12-24T10:00:00Z",
               "files": [{"path": evidence.name, "bytes": evidence.stat().st_size, "sha256": digest(evidence)}],
               "strategy_input_approved": False, "operations": [{"name": "status_coverage", "result": summary}]}
    write_json(tmp_path / "receipt.json", receipt)
    result = {"receipt": receipt, "status": "complete", "worker_returncode": 1, "local_port_released": True}
    assert report(tmp_path, result, CASES)["groups"] == summary["groups"]
    with pytest.raises(DataQualityError, match="cleanup"):
        report(tmp_path, {**result, "local_port_released": False}, CASES)
    write_json(evidence, {})
    with pytest.raises(DataQualityError, match="checksum"):
        report(tmp_path, result, CASES)
    write_json(request, {"schema": "other"})
    with pytest.raises(DataQualityError, match="requested"):
        verify_receipt(tmp_path, receipt["request_sha256"])


def test_no_unknown_or_boundary_is_treated_as_a_clear_negative():
    assert status._interval_label(DAY, {}) == "no_ranges"
    assert status._interval_label(DAY, {"ST": [["20120101", DAY]]}) == "ambiguous_interval"
    assert status._interval_label(DAY, {"PT": [["20120101", "20130101"]]}) == "pt_interior"
    assert status._interval_label(DAY, {"ST": [["20130101", "20140101"]]}) == "outside_returned_ranges"
    overlap = {"ST": [["20110101", "20130101"]], "*ST": [["20110101", "20130101"]]}
    assert status._interval_label(DAY, overlap) == "ambiguous_interval"
    for invalid in ({"ST": [["20120100", DAY]]}, {"ST": [[DAY, "20110101"]]}, {"X": []}, {"ST": [[""]]}):
        with pytest.raises(DataQualityError):
            status._interval_label(DAY, invalid)


def test_daily_timestamp_scope_and_missing_flags():
    assert status._daily_flag(DAY, None) == "no_row"
    assert status._daily_flag(DAY, frame().drop(columns="suspendFlag")) == "no_flag"
    assert status._daily_flag(DAY, frame(flag=float("nan"))) == "no_flag"
    assert status._daily_flag(DAY, frame(flag=2)) == "unknown_flag"
    assert status._daily_flag(DAY, frame(flag=0)) == "normal"
    for invalid in (frame("20120130"), pd.concat([frame(), frame()]), frame().drop(columns="time")):
        with pytest.raises(DataQualityError):
            status._daily_flag(DAY, invalid)


def test_incomplete_download_does_not_retry_or_save_a_summary(monkeypatch, tmp_path):
    pin(monkeypatch)
    feed = Feed()
    feed.download_history_data2 = lambda *a, **kwargs: feed.calls.append("incomplete")
    with pytest.raises(DataQualityError, match="Incomplete"):
        status.collect_status(feed, CASES, tmp_path)
    assert feed.calls == ["history", "incomplete"] and not list(tmp_path.iterdir())
