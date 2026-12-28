import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_listing_events import (
    ABSENT, HALT, POSITIVE, ListingEvent, active, counts, session, supplement,
)


def fixture():
    symbol = "000033.SZ"
    day = "20100401"
    codes = [symbol, "000012.SZ", "600003.SH"]
    status = np.array([ABSENT, HALT, POSITIVE], np.uint8)
    support = ListingEvent(symbol, "20070302", "20081212", "start", "2"*64)
    ledger = dict(expected=3, quoted=1, confirmed_halt=1, unexplained_absence=1)
    record = dict(day=day, slot="month_end", old=ledger, new=ledger.copy())
    return day, codes, status, {}, {symbol: support}, {symbol: (0, day, "20081212", [])}, record


def test_strict_clock_and_issuer_clock_are_distinct():
    args = fixture()
    day, names, _, _, extra, _, _ = args
    assert active(list(extra.values()), day) == extra
    row = session(*args)
    assert row["gaps"] == row["supplemented"] == 1 and not row["strict"]
    assert row["dated"][names[0]]["published"] == "20081212"
    assert counts({"records": [row]})["month_end"]["supplemented"] == 1


@pytest.mark.parametrize("key", ["expected", "quoted", "confirmed_halt", "unexplained_absence", "withheld_opens"])
def test_another_daily_change_blocks_the_overlay(key):
    args = fixture()
    args[-1]["new"][key] = 7
    with pytest.raises(DataQualityError):
        session(*args)


def test_late_story_cannot_clear_primary():
    args = list(fixture())
    args[3] = args[4]
    with pytest.raises(DataQualityError):
        session(*args)
    with pytest.raises(DataQualityError):
        supplement([])
