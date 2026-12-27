"""Check the boundary between monthly observations and subsequent executions."""
import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_component_grid as grid


@pytest.mark.parametrize("kind,status,withheld,band,risk", [
    (1, grid.POSITIVE, False, 1, 1), (1, grid.BASIC, False, 0, 2),
    (2, grid.HALT, False, 0, 0), (3, grid.ABSENT, False, 0, 2),
    (4, grid.ZERO, True, 0, 0), (5, grid.POSITIVE, True, 0, 1), (6, grid.POSITIVE, True, 0, 1),
])
def test_boundary(kind, status, withheld, band, risk):
    assert grid.boundary(kind, status, withheld, band, risk) == [kind, status, band, risk]


@pytest.mark.parametrize("args", [
    (1, grid.HALT, False, 0, 0), (1, grid.ABSENT, False, 0, 2), (4, grid.POSITIVE, False, 0, 0),
    (3, grid.ABSENT, False, 1, 1), (6, grid.POSITIVE, True, 0, 3), (2, grid.HALT, True, 0, 0),
    (0, grid.ZERO, False, 0, 1), (7, grid.ZERO, True, 0, 0),
])
def test_mixed_market_evidence_rejected(args):
    with pytest.raises(DataQualityError):
        grid.boundary(*args)


def test_unchanged_order_is_required(monkeypatch):
    rows = [["000001.SZ", "20121130"], ["000002.SZ", "20121130"]]
    packet = dict(original=grid.ORIGINAL, daily=grid.DAILY_PIN, activity=grid.REGISTER, entries=rows,
                  population=grid.pin(rows))
    monkeypatch.setattr(grid, "POPULATION", packet["population"])
    monkeypatch.setattr(grid, "GRID", grid.pin(packet))
    assert grid.verify(packet) is packet
    rows.reverse()
    monkeypatch.setattr(grid, "GRID", grid.pin(packet))
    with pytest.raises(DataQualityError):
        grid.verify(packet)
