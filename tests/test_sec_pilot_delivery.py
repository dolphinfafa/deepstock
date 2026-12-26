"""Operational receipt checks never grant historical event admission."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from deepstock.strategies.us.sec_events import sessions
from scripts import report_sec_pilot_delivery as delivery


def stamp(day, hour, minute, second=0):
    x = datetime(2026, 12, day, hour, minute, second, tzinfo=sessions.NEW_YORK)
    return x.astimezone(timezone.utc)


def test_exact_cutoff_and_exchange_holiday_are_respected():
    early = stamp(24, 8, 30)
    x = delivery.clocks(early, early, stamp(24, 8, 31), stamp(24, 8, 32))
    assert x["session"] == "2026-12-24" and x["historical"] == "2026-12-28"
    assert x["lag"] == 2 and x["day_comparison"] == "receipt_earlier"
    earlier = stamp(24, 8, 29, 59)
    y = delivery.clocks(earlier, earlier, stamp(24, 8, 59, 59), stamp(24, 9, 0))
    assert y["day_comparison"] == "receipt_later" and y["public_day"] == "2026-12-24"
    assert y["session"] == "2026-12-28"
    z = delivery.clocks(earlier, earlier, stamp(24, 9, 0), stamp(24, 9, 1))
    assert delivery.cutoff_changes([dict(row, form="8-K") for row in (x, y, z)]) == {
        "earlier_8-K": 1, "header_late": 1, "discovery_late": 1
    }
    with pytest.raises(DataQualityError):
        delivery.clocks(early, early, early.replace(tzinfo=None), early)


def test_after_hours_and_backfill_do_not_advance_public_release():
    late = stamp(23, 17, 30, 1)
    public = sessions.sec_public_at(late, "8-K")
    assert public == stamp(28, 6, 0)
    clocks = delivery.clocks(public, late, late, late + timedelta(seconds=20))
    assert clocks["ready"] == public.isoformat() and clocks["session"] == clocks["historical"] == "2026-12-28"
    assert clocks["day_comparison"] == "same"
    row = dict(session_date=clocks["session"], public_session_date=clocks["public_day"],
               first_channel="feed", timing=clocks["timing"], sec_public_at_utc=public.isoformat(),
               first_observed_at_utc=clocks["first"], details_available_at_utc=clocks["details"],
               availability_at_utc=clocks["ready"])
    delivery.verify_live([row], clocks, "feed")
    with pytest.raises(DataQualityError):
        delivery.verify_live([dict(row, first_observed_at_utc=public.isoformat())], clocks, "feed")


def test_percentile_positions_and_denominators():
    assert delivery.quantile([10, 0], 99) == 9.9
    assert delivery.quantile(list(range(101))[::-1], 95) == 95
    assert delivery.quantile([], 50) is None
    start = stamp(11, 12, 0)
    trial = [dict(delivery.clocks(start, start, start, start + timedelta(minutes=n)), channel="feed", form="8-K")
             for n in [0, 1, 30, 31]]
    counts = delivery.timing_summary(trial)
    assert counts["above_floor"] == 1 and counts["decision"] == {"same": 4}
    assert counts["ready_minutes"]["p50"] == 15.5


def test_receipt_verification_keeps_related_forms_distinct():
    from deepstock.data import sec_edgar
    payload = dict(http_status=200, url=sec_edgar.CURRENT_FEED_URL,
                   body='<feed xmlns="http://www.w3.org/2005/Atom"><title>Form</title><updated>2026</updated>'
                        '<entry><id>0000000000-26-123456</id><title>8-K12B - Firm (123)</title><updated>2026</updated>'
                        '<link href="https://www.sec.gov/"/><category term="8-K12B"/></entry></feed>')
    assert delivery.unpack(payload, "current-8k-atom", "feed") == {("0000000000-26-123456", "8-K12B")}
    for bad in (dict(payload, url="https://www.example.com/"), dict(payload, http_status=404)):
        with pytest.raises(DataQualityError):
            delivery.unpack(bad, "current-8k-atom", "feed")
