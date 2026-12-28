from datetime import timedelta
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_sec_periodic_linked_originals as capture


@pytest.mark.parametrize("index,size", list(capture.STEPS.items()))
def test_fixed_prefixes(monkeypatch, index, size):
    queue = dict(order=[str(i) for i in range(744)], prefix=400)
    monkeypatch.setattr(capture, "QUEUE", capture.pin(queue))
    assert capture.prefix(queue, index) == queue["order"][:size]
    with pytest.raises(DataQualityError):
        capture.prefix(dict(queue, order=list(reversed(queue["order"]))), index)
    with pytest.raises(DataQualityError):
        capture.prefix(queue, True)


def test_no_duplicates_even_if_inventory_is_replaced(monkeypatch):
    queue = dict(order=["same"]*744, prefix=400)
    monkeypatch.setattr(capture, "QUEUE", capture.pin(queue))
    with pytest.raises(DataQualityError):
        capture.prefix(queue, 1)


def test_pause_and_disk_reserve(tmp_path, monkeypatch):
    storage = SimpleNamespace(free=100*2**30)
    monkeypatch.setattr(capture.shutil, "disk_usage", lambda path: storage)
    assert capture.reserve(tmp_path, 744, capture.START)
    assert not capture.reserve(tmp_path, 200, capture.PAUSE)
    assert not capture.reserve(tmp_path, 200, capture.PAUSE+timedelta(minutes=1), continued=True)
    assert not capture.reserve(tmp_path, 200, capture.AFTER)
    assert capture.reserve(tmp_path, 200, capture.AFTER, continued=True)
    for now in (capture.START-timedelta(seconds=1), capture.END-timedelta(minutes=2), capture.END):
        with pytest.raises(DataQualityError):
            capture.reserve(tmp_path, 1, now)
    storage.free = 12*2**30 + 4*capture.MAX_BODY_BYTES
    with pytest.raises(DataQualityError):
        capture.reserve(tmp_path, 1, capture.START)


@pytest.mark.parametrize("form", ["10-K", "10-Q"])
def test_clock_attempt_and_receipt_are_bound(form):
    row = dict(form=form, url="https://example.org/original", accepted="2024-01-03T10:00:00-05:00")
    key = capture.pin(row)
    start = capture.START+timedelta(minutes=1)
    observed = start+timedelta(seconds=3)
    ref = dict(url=row["url"], observed_at=observed.isoformat())
    attempt = dict(started=start.isoformat(), key=key, position=1, queue=capture.QUEUE)
    assert capture.verify(row, 1, key, attempt, ref, capture.START) == observed
    for bad in (dict(key="x"), dict(position=2), dict(queue="another"),
                dict(started=observed.replace(tzinfo=None).isoformat()),
                dict(started=(observed+timedelta(seconds=1)).isoformat())):
        with pytest.raises(DataQualityError):
            capture.verify(row, 1, key, {**attempt, **bad}, ref, capture.START)
    for bad in (dict(url="other"), dict(observed_at=capture.START.isoformat()),
                dict(observed_at=capture.END.isoformat())):
        with pytest.raises(DataQualityError):
            capture.verify(row, 1, key, attempt, {**ref, **bad}, capture.START)
    with pytest.raises(DataQualityError):
        capture.verify(row, 1, key, attempt, ref, observed)
    with pytest.raises(DataQualityError):
        capture.verify(row, 1, key, dict(attempt, started=capture.PAUSE.isoformat()),
                       dict(ref, observed_at=capture.AFTER.isoformat()), capture.START)


def test_offline_cli_uses_verified_originals_only(monkeypatch):
    packet = dict(records=[dict(form="10-Q", ref=dict(body_sha256="body"))])
    monkeypatch.setattr(capture, "source_list", lambda: {})
    monkeypatch.setattr(capture, "inspect", lambda queue, stage: packet)
    monkeypatch.setattr(capture, "PROOFS", {1: capture.pin(packet)})
    monkeypatch.setattr(capture, "acquire", lambda *a, **k: pytest.fail("network attempt"))
    assert capture.report(1)["bodies"] == 1
    packet["records"][0]["form"] = "10-K"
    with pytest.raises(DataQualityError):
        capture.report(1)
