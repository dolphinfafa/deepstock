"""Control intervals use inclusive calendar bounds and historical issuer identity."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_control_next_inventory as inventory


@pytest.mark.parametrize("code,day,expected", [
    ("002357", "20130715", False), ("002358", "20130716", True), ("002358", "20140101", True),
    ("002357", "20140501", False), ("002564", "20151231", False), ("002564", "20160430", True),
    ("002563", "20150325", False), ("002563", "20150326", True), ("002563", "20150430", True),
    ("002563", "20150501", False), ("002562", "20150326", False),
])
def test_edges(code, day, expected):
    assert inventory.overlap(code, day, day) == expected


def test_reversed_and_containing():
    assert inventory.overlap("002563", "20140101", "20160101")
    with pytest.raises(DataQualityError):
        inventory.overlap("002563", "20150326", "20150325")


def test_all_identities(monkeypatch):
    keys = {key: key+"-approved" for key in inventory.IDENTITIES}
    monkeypatch.setattr(inventory, "IDENTITIES", {k: inventory.pin(v) for k, v in keys.items()})
    assert [[c, a, b] for c, _, a, b in inventory.queue(keys)] == inventory.SCOPE
    keys["002357"] = keys["002358"]
    with pytest.raises(DataQualityError):
        inventory.queue(keys)
