"""Keep earlier documents on their original archive hosts."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_next_readings as readings


def test_assignment_keeps_host_and_missing_separate(tmp_path, monkeypatch):
    held = {"a": "prior"}
    allocation = dict(source=readings.PUBLICATIONS, retained=held)
    earlier = {str(i): "earlier" for i in range(8)}
    titles = dict(retained=earlier, documents=held | earlier | {"z": "new"})
    selected = dict(ledger={"z": "new"})
    registry = {readings.PUBLICATIONS: titles, readings.PLAN: allocation, readings.COMPLETE: selected}
    monkeypatch.setattr(readings, "load", lambda _, key: registry[key])
    monkeypatch.setattr(readings, "dispatch", lambda _: allocation)
    monkeypatch.setattr(readings, "requests", lambda _: [])
    monkeypatch.setattr(readings, "inspect", lambda *args: selected)
    assert readings.assignments(tmp_path, "server") == held
    assert readings.assignments(tmp_path, "quantitative") == earlier | {"z": "new"}
    selected["ledger"].update(held)
    with pytest.raises(DataQualityError):
        readings.assignments(tmp_path, "quantitative")


def test_missing_source_stops_before_reading(tmp_path, monkeypatch):
    monkeypatch.setattr(readings, "resolve", lambda *_: None)
    with pytest.raises(DataQualityError):
        readings.local(tmp_path, "missing", [], [])
