from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_sec_periodic_one_sided as batch


def test_sample_each_side_and_form_before_extending():
    tasks = {}
    for g, n in batch.GROUPS.items():
        for i in reversed(range(n)):
            key = f"{g}_{i:02}"
            tasks[key] = dict(request=key, group=g)
    first = [g+"_00" for g in batch.GROUPS]
    assert batch.order(tasks) == first + sorted(tasks.keys()-set(first))
    tasks[first[0]]["request"] = "different"
    with pytest.raises(DataQualityError):
        batch.order(tasks)


def test_pin_and_gate_are_checked_before_collection(monkeypatch):
    queue = dict(order=[str(i) for i in range(21)])
    monkeypatch.setattr(batch, "QUEUE", batch.pin(queue))
    assert batch.targets(queue, 2) == ["0", "1", "2"]
    for stage in (True, None, 0, 4):
        with pytest.raises(DataQualityError):
            batch.targets(queue, stage)
    with pytest.raises(DataQualityError):
        batch.targets(dict(queue, extra=True), 3)
    monkeypatch.setattr(batch, "source_list", lambda: queue)
    with pytest.raises(DataQualityError):
        batch.capture(1, authorization=None)


def test_original_position_and_time_are_both_needed():
    row = dict(accepted="2024-02-12T14:00:00+00:00", form="10-K", url="https://example.invalid/a")
    attempt = dict(queue=batch.QUEUE, position=1, request=batch.pin(row), started=batch.START.isoformat())
    ref = dict(url=row["url"], observed_at=(batch.START+timedelta(seconds=2)).isoformat())
    assert batch.issued(row, attempt, 1, ref) > batch.START
    for v in (dict(attempt, position=2), dict(attempt, queue="other"), dict(attempt, request="new")):
        with pytest.raises(DataQualityError):
            batch.issued(row, v, 1, ref)
    for v in (dict(ref, url="other"), dict(ref, observed_at=batch.END.isoformat()),
              dict(ref, observed_at=(batch.START-timedelta(seconds=1)).isoformat())):
        with pytest.raises(DataQualityError):
            batch.issued(row, attempt, 1, v)


def test_partial_write_blocks_retry(tmp_path):
    q = dict(order=["first", "second"])
    assert not batch.files(tmp_path, q)
    for dest in ("attempts", "receipts", "responses"):
        folder = tmp_path / dest
        folder.mkdir()
        (folder / "second.json").write_text("{}", encoding="ascii")
        with pytest.raises(DataQualityError):
            batch.files(tmp_path, q)


def test_space_and_clock_stop_fetch(monkeypatch, tmp_path):
    monkeypatch.setattr(batch.shutil, "disk_usage", lambda path: SimpleNamespace(free=80*2**30))
    batch.reserve(tmp_path, 21, batch.START)
    for stamp in (batch.START-timedelta(seconds=1), batch.END-timedelta(seconds=65), batch.END,
                  datetime(2026, 12, 29, tzinfo=timezone.utc), batch.START.replace(tzinfo=None)):
        with pytest.raises(DataQualityError):
            batch.reserve(tmp_path, 1, stamp)
    monkeypatch.setattr(batch.shutil, "disk_usage", lambda path: SimpleNamespace(free=12*2**30))
    with pytest.raises(DataQualityError):
        batch.reserve(tmp_path, 1, batch.START)


def test_held_identity_must_match_same_review():
    item = dict(report="a", older=["b"], linked=False, first="2024-01", cik=1, form="10-K", status="one")
    ref = dict(receipt="ref")
    source = dict(cik=1, first="2024-01", form="10-K", history=batch.pin(item), status="only_current",
                  need=["b"], current=ref, earlier=None)
    summary = dict(input="a", receipt="ref", status="common", identity="single")
    event = dict(cik=1, first="2024-01", form="10-K", source=batch.pin(source), held="only_current",
                 missing=["b"], current=summary)
    held = {"a": ("where", "ref")}
    assert batch.selection(item, source, event, held)["group"] == "earlier_10-K"
    with pytest.raises(DataQualityError):
        batch.selection(item, source, event, dict(held, b=("where", "new")))
    with pytest.raises(DataQualityError):
        batch.selection(item, source, dict(event, current=dict(summary, identity="multiple_registrants")), held)
