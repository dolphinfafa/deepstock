"""Warnings, quoting schedules and trade updates are three different observations."""
from datetime import datetime, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_halt_timing as timing

T = datetime.fromisoformat("2026-12-07T10:00:00-05:00")
END = T + timedelta(minutes=5)
ITEM = dict(kind="given", stamp=T.isoformat(), end=END.isoformat())


def version(i, seen, trade=None, quote=None):
    return [i, seen.isoformat(), "M", "12/07/2026",
            quote.strftime("%H:%M:%S") if quote else None, trade.strftime("%H:%M:%S") if trade else None,
            quote.isoformat() if quote else None, trade.isoformat() if trade else None, "key"]


@pytest.mark.parametrize(("secs", "label"), [
    (-1, "before"), (0, "during"), (299.99, "during"), (300, "resume_second"), (300.999999, "resume_second"),
    (301, "after")
])
def test_resumption_second_is_not_a_warning(secs, label):
    assert timing.position(T + timedelta(seconds=secs), T, END) == label


@pytest.mark.parametrize(("lead", "result"), [
    (-2000001, "later"), (-2000000, "within_two"), (2000000, "within_two"), (2000001, "earlier"), (None, "missing")
])
def test_two_second_sensitivity_cannot_rewrite_receipts(lead, result):
    assert timing.relation(lead) == result


def test_changed_schedules_and_missing_quote():
    later = END + timedelta(seconds=6)
    first = T + timedelta(seconds=50)
    versions = [version(1, first), version(2, END, later), version(3, later, END)]
    result = timing.check(versions, ITEM, {1: T, 2: first, 3: END})
    assert result["first_trade"] == result["published"] == 0
    assert result["exact"] == -6000000 and result["quote_revisions"] == 0 and result["trade_revisions"] == 1
    assert result["first_quote"] is None
    assert timing.summary([result])["first_quote"]["bands"] == {"missing": 1}


def test_actual_receipt_distinct_from_feed_clock_and_earlier_alert():
    earlier = END - timedelta(seconds=3)
    later = END + timedelta(seconds=4)
    observations = [version(1, T), version(2, earlier, quote=T), version(3, later, END, T)]
    result = timing.check(observations, ITEM, {1: T, 2: T, 3: earlier})
    assert result["warning"] == "during" and result["warning_lead"] == 300000000
    assert result["first_quote"] == result["published"] == 3000000
    assert result["trades"][0]["lead_us"] == result["first_trade"] == -4000000
    assert result["quotes"][0]["schedule_lead_us"] < 0
    assert timing.summary([result])["first_quote_scheduled_earlier"] == 1


@pytest.mark.parametrize("mode", ["missing", "source", "blank", "time", "later", "reversed", "clock"])
def test_no_backfill_from_inconsistent_record(mode):
    versions, item = [version(1, END, END)], dict(ITEM)
    if mode == "source":
        versions[0][3] = "12/08/2026"
    if mode == "missing":
        versions[0][7] = None
    if mode == "blank":
        item["kind"] = "subsequent"
    if mode == "time":
        versions[0][5] = "10:09:00"
    if mode == "later":
        versions = [version(1, T, T + timedelta(minutes=2))]
    if mode == "reversed":
        item.update(end=T.isoformat())
    if mode == "clock":
        versions[0][1] = T.replace(tzinfo=None).isoformat()
    with pytest.raises(DataQualityError):
        timing.check(versions, item, {1: T})
