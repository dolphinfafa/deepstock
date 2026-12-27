"""Strict prior versions, revisions and overnight warning states."""
from datetime import date, datetime, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_halt_warning as review


def et(text):
    return datetime.fromisoformat("2026-12-10T" + text + "-05:00")


def change(n, clock, reason="T1", quote=None, trade=None):
    return [n, et(clock).isoformat(), reason, "12/10/2026" if quote or trade else None, quote, trade,
            et(quote).isoformat() if quote else None, et(trade).isoformat() if trade else None, str(n)]


def history():
    return [change(1, "08:21:00"), change(2, "08:59:00", "T2", "09:05:00"),
            change(3, "09:00:00", "T3", "09:05:00", "10:10:00"),
            change(4, "09:15:00", "T3", "09:05:00", "09:30:00")]


def test_never_infer_a_trade_from_a_quote_or_final_reason():
    rows = history()
    assert review.available(rows, et("08:21:00"))["state"] == "unseen"
    assert review.available(rows, et("08:59:00"))["state"] == "no_schedule"
    view = review.available(rows, et("09:00:00"))
    assert (view["version"], view["state"], view["reason"]) == (2, "quote_only", "T2")
    assert review.available(rows, et("09:00:00.001"))["state"] == "future"
    assert review.available(rows, et("09:15:00"))["version"] == 3
    assert review.available(rows, et("09:30:00"))["state"] == "elapsed"
    with pytest.raises(DataQualityError):
        review.available(rows, datetime(2026, 12, 10))


def test_schedule_advanced_and_retracted():
    rows = history()
    series = review.version_check(rows, {v[0]: v[1] for v in rows})
    assert [r[2] for r in series["reasons"]] == ["T1", "T2", "T3"]
    assert series["trade"]["revisions"] == [[4, -2400000000, 3300000000, 900000000]]
    stats = review.changes([series], "trade")
    assert stats["revised"] == stats["before_new"] == 1 and not stats["extended"]
    rows.extend([change(5, "09:18:00"), change(6, "09:19:00", "T3", "09:15:00", "09:29:00")])
    report = review.first_announcement(rows, 7)
    assert report["removed"] == [5] and report["restored"] == [[6, 600000000]]
    assert review.available(rows, et("09:18:30"))["state"] == "no_schedule"


def test_prior_receipt_is_not_current_feed_membership():
    rows = history()
    polls = [et("08:21:00"), et("08:59:00"), et("09:00:00")]
    assert review.observed(rows, et("08:58:59"), [[0, 0]], polls)["recent"] is False
    result = review.observed(rows[:1], et("09:00:00"), [[0, 0]], polls)
    assert result["prior_poll"] == 1 and result["recent"] and not result["present"]
    assert result["reason"] == "T1"
    with pytest.raises(DataQualityError):
        review.observed(rows[1:], et("08:22:00"), [[0, 0]], polls)


def test_clock_consistency():
    rows = history()
    ok = {r[0]: r[1] for r in rows}
    with pytest.raises(DataQualityError):
        review.version_check(list(reversed(rows)), ok)
    rows[-1][3] = "12/11/2026"
    with pytest.raises(DataQualityError):
        review.version_check(rows, ok)


def test_symmetric_coverage_can_include_a_later_poll():
    times = [et("04:00:30"), et("04:01:10"), et("04:03:01")]
    attempts = [[i, v.isoformat(), v.isoformat(), "timeout" if i == 1 else "ok"] for i, v in enumerate(times)]
    polls, data = review.poll_review(attempts, {"clocks": [[0, attempts[0][2]], [2, attempts[2][2]]]},
                                     [times[0].date()])
    result = data["2026-12-10"]
    assert polls == [times[0], times[2]]
    for minute in ("04:00:00", "04:03:00"):
        assert et(minute).isoformat() in result["no_recent_earlier"]
        assert et(minute).isoformat() not in result["symmetric"]
    assert et("04:06:00").isoformat() in result["symmetric"]


def test_missing_end_never_creates_a_window():
    row = dict(stamp=et("09:26:22").isoformat(), end=et("09:50:00").isoformat(), kind="given")
    day = date(2026, 12, 10)
    clocks = review.clocks(day)
    points = review.positions(row, clocks)
    assert [points[k][1] for k in review.STEPS] == ["before", "inside", "inside", "inside", "after", "after"]
    with pytest.raises(DataQualityError):
        review.positions(dict(row, kind="empty"), clocks)
    with pytest.raises(DataQualityError):
        review.positions(dict(row, end=row["stamp"]), clocks)


def test_overnight_does_not_change_earlier_version():
    after = et("10:00:00")
    start = after - timedelta(days=1)
    event = dict(kind="strict", row=1, key="K",
                 points=dict(start=dict(at=start.isoformat()), end=dict(at=after.isoformat())))
    session = review.clocks(after.date())
    first = change(1, "08:00:00", "H11")
    first[1] = (start + timedelta(minutes=3)).isoformat()
    feed = dict(changes={"K": [first, change(2, "11:00:00", "D", "09:45:00", "10:00:00")]},
                states={"K": [None] * 4 + [start.isoformat()]})
    dates = {start.date(): review.clocks(start.date()), after.date(): session}
    stamps = [review.DT(first[1]), et("08:59:00"), et("09:29:00")]
    examples = review.overnights([event], feed, stamps, {"K": [[0, 2]]}, dates)
    assert len(examples) == 2 and all(v["present"] and v["state"] == "no_schedule" for v in examples)
    carried, _ = review.prior_days(feed, stamps, {"K": [[0, 1]]}, dates)
    assert [v["reason"] for v in carried] == ["H11", "H11"]
    assert [v["present"] for v in carried] == [True, False]
