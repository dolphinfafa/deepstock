from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from deepstock.data.store import DataQualityError
from scripts import capture_sec_periodic_other_issuers as batch


def test_form_then_issuer_prefix_in_key_order():
    table = {"a": (11, "10-K"), "b": (11, "10-Q"), "c": (12, "10-Q"), "d": (12, "10-Q"),
             "e": (14, "10-K"), "f": (12, "10-K")}
    tasks = {k: dict(cik=c, form=f) for k, (c, f) in reversed(table.items())}
    keys, count = batch.order(tasks)
    assert keys == ["b", "a", "c", "e", "f", "d"] and count == 10
    with pytest.raises(DataQualityError):
        batch.order({"a": tasks["a"]})


def test_pin_and_gate_are_checked_before_collection(monkeypatch):
    queue = dict(prefix=batch.STEPS[3], order=[str(i) for i in range(122)])
    monkeypatch.setattr(batch, "QUEUE", batch.pin(queue))
    assert batch.targets(queue, 2) == ["0", "1", "2", "3"]
    for stage in (True, None, 0, 5):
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


def sample():
    item = dict(report="a", older=["b"], linked=False, linked_issuer=False, first=1, cik=1, form="10-K")
    earlier = dict(cik=1, first=1, form="10-K", history=batch.pin(item), status="neither")
    event = dict(cik=1, first=1, form="10-K", group="other_issuer", outside_linked=True, review_needed=False,
                 mapping=dict(state="unique", identity="verified"), keys=["a", "b"], missing=["a", "b"],
                 receipts=[None, None], status="missing_both", source=batch.pin(item), earlier=batch.pin(earlier))
    return item, earlier, event


def test_no_repeat_of_a_prior_original():
    item, old, event = sample()
    assert batch.select(item, old, event, {})["keys"] == ["a", "b"]
    for known in ("a", "b"):
        with pytest.raises(DataQualityError):
            batch.select(item, old, event, {known: "exists"})


@pytest.mark.parametrize("fields", [
    dict(cik=2), dict(form="10-Q"), dict(first=11), dict(keys=["b", "a"]), dict(review_needed=True),
    dict(mapping={"state": "unmapped"}), dict(status="no_prior"), dict(group="same_issuer"),
    dict(receipts=["prior", None]), dict(earlier="mismatch"),
])
def test_exclude_changed_issuer_or_prior(fields):
    item, old, event = sample()
    with pytest.raises(DataQualityError):
        batch.select(item, old, dict(event, **fields), {})
