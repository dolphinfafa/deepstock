import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_closing_minutes as close


DAY, SYMBOL = close.ENTRIES[0]


def test_frozen_schedule_and_reuse():
    assert close.pin(close.ENTRIES) == close.DATES
    assert len(close.ENTRIES) == len({s for d, s in close.ENTRIES}) == 46
    assert close.REUSED == {s for d, s in close.ENTRIES[:3]}
    assert all(s.endswith(".SH") and d.startswith("2020") for d, s in close.ENTRIES)


def test_sums_are_anchored_to_five_minute_end():
    table = {t: 1 for t in close.CLOCK}
    table.update({570: 20, 780+1: 9, 898: 0, 899: 0, 900: 15})
    r = close.closing(SYMBOL, DAY, list(table.items()))
    h = lambda amount: close.quantity(SYMBOL, DAY, amount)
    assert r["five"]["0935"] == h(25) and r["without_auction"] == h(5)
    assert r["five"]["1305"] == h(13) and len(r["five"]) == 48
    assert r["positive"] == [895, 896, 897, 900]
    assert r["suffix"] == [h(x) for x in (17, 16, 15, 15, 15)]
    assert r["prefix"][-1] == r["total"] == h(sum(table.values()))
    assert r["single"][-1] == h(15) and r["five"]["1500"] == h(17)
    assert "volume" not in r and "close" not in r


def test_missing_disagreement_not_filled():
    values = [(t, 2) for t in close.CLOCK if t != 898]
    r = close.closing(SYMBOL, DAY, values)
    assert r["grid"] == "partial" and "positive" not in r
    assert close.closing(SYMBOL, DAY, values+[values[-1]])["grid"] == "duplicate"


@pytest.mark.parametrize("volume", [None, True, -1, 2.5, "100"])
def test_only_nonnegative_integer(volume):
    with pytest.raises(DataQualityError):
        close.quantity(SYMBOL, DAY, volume)


def test_plan_limit_before_read(tmp_path):
    with pytest.raises(DataQualityError):
        close.inventory(tmp_path, 3)
    with pytest.raises(DataQualityError):
        close.capture(tmp_path, 1, approval=None)
