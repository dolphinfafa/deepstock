"""Cover exact clocks, failed attempts, joint outages, holiday separation and first discovery."""
from datetime import date, datetime, time, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_us_feed_clocks as study


NOW = datetime(2026, 12, 21, 14, tzinfo=timezone.utc)
S = timedelta(seconds=1)


@pytest.mark.parametrize("seconds,answer", [
    (-121, "no_receipt"), (-120, "earlier"), (-1, "earlier"), (0, "no_receipt_later_or_equal"),
    (120, "no_receipt_later_or_equal"), (121, "no_receipt"),
])
def test_strictly_earlier_window(seconds, answer):
    attempts = [NOW + seconds*S]
    assert study.prior(NOW, attempts, attempts) == answer


def test_later_success_does_not_erase_earlier_failed_attempt():
    attempts = [NOW-S, NOW+S]
    assert study.prior(NOW, attempts, attempts[1:]) == "failed_later_or_equal"
    assert study.prior(NOW, attempts, []) == "failed"


@pytest.mark.parametrize("value", [None, "2026-12-21T16:00:00", "2026-12-21T15:00:00+01:00"])
def test_missing_or_non_utc_receipt(value):
    with pytest.raises(DataQualityError):
        study.stream([[1, value, "ok"]], "sec")


def test_receipts_in_order():
    rows = [[1, NOW.isoformat(), "timeout"], [2, (NOW+S).isoformat(), "ok"]]
    assert study.stream(rows, "sec") == ([NOW, NOW+S], [NOW+S])
    with pytest.raises(DataQualityError):
        study.stream(rows[::-1], "sec")
    with pytest.raises(DataQualityError):
        study.stream([[1, (NOW+S).isoformat(), NOW.isoformat(), "ok"]], "nasdaq")


def test_gap_end_is_exclusive_and_timestamp_is_preserved():
    minute = 60*S
    buckets = study.intervals([NOW, NOW + minute, NOW+3*minute])
    assert [b["minutes"] for b in buckets] == [2, 1]
    times = [NOW-140*S, NOW-S, NOW+70*S]
    gap = study.bracket((times, times[::2]), buckets[0])
    assert gap["failed"] == gap["during"] == 1 and gap["gap_us"] == 210000000


def test_edgar_closed_on_early_stock_market_close():
    day = date(2026, 12, 24)
    stamp = datetime.combine(day, time(13), study.NEW_YORK)
    assert study.period(stamp) == "after_close" and study.period(stamp-S) == "regular"
    info = study.inspect_day(day, "sec", ([stamp], [stamp]), {"feed_coverage": None})
    assert info["scheduled"] is False
    assert study.when(stamp, {day.isoformat(): {"sec": info}}) == "outside"


def test_bucket_edges_do_not_change_day():
    minute = 60*S
    t = NOW.astimezone(study.NEW_YORK)
    calendar = {"2026-12-21": {"sec": {"scheduled": True, "misses": {t.isoformat(): "failed"}}}}
    assert study.when(t+59*S, calendar) == "during"
    assert study.when(t+minute, calendar) == "first_minute_after"
    assert study.when(t-S, calendar) == "last_minute_before"


@pytest.mark.parametrize("discovery,detail,missing", [(-1, -1, "none"), (0, 1, "discovery"), (-2, 0, "details")])
def test_cutoff_requires_completed_receipts(discovery, detail, missing):
    ticks = [NOW-30*S, NOW-3*S, NOW]
    public = NOW-90*S
    timing, item = study.delivery(public, public, NOW+discovery*S, NOW+detail*S, (ticks, ticks[1:]))
    assert item["successes"] == item["failures"] == 1
    assert item["missed"] == missing
    assert (timing["session"] == "2026-12-21") == (missing == "none")


def test_still_unparsed_receipt_is_counted_without_a_session():
    stamp = NOW.isoformat()
    item = {"form": "8-K", "first": "feed", "observed": {"feed": stamp}}
    header = {"captured_at_utc": stamp, "replay_status": "unparsed"}
    report = study.study({"discoveries": {"a": item}}, ([NOW], [NOW]), {}, {}, {"a": header}, {"a": "unparsed"})
    assert report["a"]["header"] == "unparsed" and "session" not in report["a"]
    with pytest.raises(DataQualityError):
        study.study({"discoveries": {"a": item}}, ([NOW], [NOW]), {}, {"a": {}}, {"a": header}, {"a": "unparsed"})
