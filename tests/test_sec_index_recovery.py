"""Each clock must be supported by its own receipt. Count a filing once regardless of the item priority."""
from datetime import date, datetime, timedelta, timezone
import sqlite3

import pytest

from deepstock.data.store import DataQualityError
from deepstock.strategies.us.sec_events import sessions
from scripts import report_sec_index_recovery as study
from scripts.report_sec_pilot_delivery import clocks


def et(day, hour, minute=0, second=0):
    return datetime(2026, 12, day, hour, minute, second, tzinfo=sessions.NEW_YORK).astimezone(timezone.utc)


def event(heard, published, ready):
    return dict(clocks(published, published, heard, ready), channel="feed", source="stored", form="8-K")


def test_index_exactly_on_boundary_is_late_even_with_zero_download_latency():
    seen, released, details = et(23, 8, 20), et(23, 8, 19), et(23, 8, 21)
    row = event(seen, released, details)
    channels = {"feed": seen, "daily_index": et(23, 9)}
    items = ["5.02", "2.02", "9.01", "7.01"]
    rec = study.compare(row, items, channels)
    assert rec["primary"] == "officer_director_change" and rec["contains_results"]
    assert rec["exhibit_item"] and rec["triggers"] == ["5.02", "2.02"]
    assert rec["index_minus_live"] == rec["index_minus_archive"] == 1
    assert rec["index_seconds"] == 0 and rec["live_seconds"] == 39 * 60
    assert rec["earliest_index"] == "2026-12-24"
    channels["daily_index"] -= timedelta(microseconds=1)
    assert study.compare(row, items, channels)["index_minus_live"] == 0


def test_policy_live_and_index_are_three_different_decisions():
    published, observed = et(23, 8, 30), et(23, 8, 31)
    row = event(observed, published, et(23, 8, 31, 10))
    rec = study.compare(row, ["2.02"], {"feed": observed, "daily_index": et(24, 9)})
    assert rec["live"] == "2026-12-23" and rec["historical"] == "2026-12-24"
    assert rec["earliest_index"] == "2026-12-28" and rec["index_minus_live"] == 2
    assert rec["index_minus_archive"] == 1 and rec["actual_minus_archive"] == -1
    assert study.distance(date(2026, 12, 28), date(2026, 12, 23)) == -2
    with pytest.raises(DataQualityError):
        study.distance(date(2026, 12, 24), date(2026, 12, 25))


def test_header_clocks_and_deferred_dissemination():
    accepted, heard, available = et(23, 17, 31), et(23, 18), et(23, 18, 2)
    released = sessions.sec_public_at(accepted, "8-K")
    row = dict(clocks(released, accepted, heard, available), channel="feed", source="stored", form="8-K")
    result = study.compare(row, ["1.01"], {"feed": heard, "daily_index": et(24, 6)})
    assert result["earliest_index"] == result["live"] == "2026-12-28"
    assert result["live_seconds"] == result["index_seconds"] == 10800
    assert not result["contains_results"]
    before = et(22, 8, 58)
    late = event(et(22, 9), before, et(22, 9, 0, 10))
    measured = study.compare(late, ["2.02"], {"feed": et(22, 9), "daily_index": et(23, 8)})
    assert measured["public_seconds"] == -10 and measured["index_minus_live"] == 0
    assert study.profile([measured])["seconds"]["public_seconds"]["nonpositive"] == 1


def test_first_channels_are_unique_and_linked_to_the_same_accession():
    observed = et(17, 15)
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE sec_observation(accession,channel,first_observed_at_utc)")
    row = ("a", "daily_index", observed.isoformat())
    db.execute("INSERT INTO sec_observation VALUES (?,?,?)", row)
    with pytest.raises(DataQualityError):
        study.paired(db, {"a": (observed, "feed")})
    pair = study.paired(db, {"a": (observed, "daily_index")})
    assert pair["a"] == {"daily_index": observed}
    db.execute("INSERT INTO sec_observation VALUES (?,?,?)", row)
    with pytest.raises(DataQualityError):
        study.paired(db, {"a": (observed, "daily_index")})
    db.close()
    assert study.tail([])["p01"] is None and study.tail([0, 1])["nonpositive"] == 1


def test_receipt_batch_excludes_replays_and_keeps_two_session_losses():
    known = et(23, 8, 10)
    times = {"feed": known, "daily_index": et(24, 9)}
    rec = study.compare(event(known, et(23, 8, 9), known), ["2.02", "5.02"], times)
    result, = study.by_index({"x": rec, "y": dict(rec, source="replayed")}, {"x": times, "y": times})
    assert result["events"] == result["two"] == result["results_lag"] == result["results_two"] == 1
    assert study.profile([rec])["multiple_triggers"] == 1
    assert study.profile([rec])["sessions_affected"] == 1
    with pytest.raises(DataQualityError):
        study.compare(event(known, et(23, 8, 9), known), ["7.01"], times)
