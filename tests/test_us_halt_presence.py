"""Membership is deduced from actual broadcasts only."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_halt_presence as record


def test_inclusive_successful_runs():
    spans = []
    for i in [0, 1, 2, 4, 8, 9]:
        record.append(spans, i)
    assert spans == [[0, 2], [4, 4], [8, 9]]
    for wrong in (9, 6, -1, True):
        with pytest.raises(DataQualityError):
            record.append(spans, wrong)


def test_raw_hash_and_failed_poll_are_both_checked(monkeypatch):
    attempt = [1, "then", "now", "timeout", None, 0, None, "id", "proof"]
    monkeypatch.setattr(record, "receipt", lambda store, r: (dict(error="timeout"), "proof"))
    row, _ = record.unpack(attempt, object())
    assert row["error"] == "timeout" and row["http_status"] is None
    with pytest.raises(DataQualityError):
        record.unpack(attempt[:-1] + ["changed"], object())
