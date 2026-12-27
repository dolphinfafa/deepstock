"""A live Item 2.02 heading is neither a unique issuer nor delivery evidence for an exhibit."""
from datetime import datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from deepstock.strategies.us.sec_events import sessions
from scripts import report_sec_pilot_delivery as pilot
from scripts import report_sec_results_delivery as delivery


def row(minute=30, first=60, details=90, source="stored", links=1):
    t = datetime(2026, 12, 23, 8, minute, tzinfo=sessions.NEW_YORK).astimezone(timezone.utc)
    x = pilot.clocks(t, t, t + timedelta(seconds=first), t + timedelta(seconds=details))
    return dict(x, reason="included", issuer_links=links, source=source, form="8-K")


def header(*items):
    return dict(items=list(items), form="8-K", replay_status="complete")


def test_exact_clock_boundaries_and_failures():
    assert [delivery.margin(i) for i in (-1, 0, 1, 60, 61, 300, 900, 1800, 1801)] == [
        "miss", "miss", "through_60", "through_60", "through_300", "through_300", "through_900", "through_1800",
        "above_1800"]
    clock = delivery.clocks(row(30, 160, 840))
    assert clock["earlier"] and clock["remaining"] == 960 and clock["missed"] == "none"
    assert clock["discovery"] == 160 and clock["header"] == 680
    assert delivery.clocks(row(59, 45, 60))["missed"] == "header"
    missed = delivery.clocks(row(59, 60, 61))
    assert missed["missed"] == "discovery" and missed["remaining"] == -1 and missed["observed"] > 0
    assert delivery.clocks(row(29, 1900, 1905))["later"]
    for change in (dict(lag=0), dict(reason="deferred"), dict(public_day="2026-12-24")):
        with pytest.raises(DataQualityError):
            delivery.clocks(dict(row(), **change))


def test_stored_across_issuers_and_priority_separate_from_any_mention():
    x = delivery.classify(row(links=2), header("9.01", "2.02"), [(delivery.RESULTS, "2.02")] * 2)
    y = delivery.classify(row(), header("2.02", "5.02"), [("officer_director_change", "5.02,2.02")])
    z = delivery.classify(row(source="replayed", links=0), header("2.02"), [])
    w = delivery.classify(dict(row(), reason="startup"), header("2.02"), [(delivery.RESULTS, "2.02")])
    r = delivery.compare([x, y, z, w], ["2026-12-22", "2026-12-23"])
    assert r["priority"] == {"results_of_operations": 1, "officer_director_change": 1}
    assert r["excluded_results"] == {"stored_startup": 1}
    assert r["groups"]["results"]["counts"] == [0, 1] and r["groups"]["results"]["links"] == 2
    assert r["groups"]["results"]["heading"] == 1 and r["groups"]["mentions"]["n"] == 2
    assert r["groups"]["replay_results"]["n"] == 1 and not r["groups"]["replay_results"]["links"]
    assert r["groups"]["amendments"]["n"] == 0 and not r["groups"]["amendments"]["slowest"]
    assert len(r["groups"]["stored"]["slowest"]) == 2
    with pytest.raises(DataQualityError):
        delivery.compare([x], ["2026-12-22"])


def test_stored_class_must_match_all_reparsed_items_and_issuer_count():
    for h, links in (
        (header("2.02"), []),
        (header("2.02", "4.02"), [(delivery.RESULTS, "2.02")]),
        (header("9.01"), [(delivery.RESULTS, "2.02")]),
        (header("2.02"), [(delivery.RESULTS, "2.02")] * 2),
        (dict(header("2.02"), form="8-K/A"), [(delivery.RESULTS, "2.02")]),
    ):
        with pytest.raises(DataQualityError):
            delivery.classify(row(), h, links)
