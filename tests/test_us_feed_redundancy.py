"""Test strict cutoffs and actual receipt opportunities without assigning hypothetical header times."""
from datetime import date, timedelta

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_us_feed_redundancy import (
    count_before, example, failures, group, missing, optimistic, parse_utc, sessions,
)

D = date(2026, 12, 11)
NEXT = date(2026, 12, 14)
BOUNDARY = sessions.decision_cutoff(D)
MIN = timedelta(minutes=1)
TIMES = [BOUNDARY + i * MIN for i in (-3, -2, -1, 0, 1)]


@pytest.mark.parametrize("span, count", [(None, 0), ([0, 2], 3), ([2, 4], 1), ([3, 3], 0), ([4, 4], 0)])
def test_strict_distinct_polls(span, count):
    assert count_before(TIMES, span, BOUNDARY) == count


def test_lost_last_appearance_is_unknown_without_index():
    assert missing(TIMES, [4, 4], None, 1) == (None, "unknown")
    assert missing(TIMES, [0, 1], None, 2) == (None, "unknown")
    assert missing(TIMES, None, TIMES[3], 2) == (TIMES[3], "daily_index")
    assert missing(TIMES, [2, 4], TIMES[0], 2) == (TIMES[0], "daily_index")
    with pytest.raises(DataQualityError):
        missing(TIMES, [2, 5], None, 1)
    with pytest.raises(DataQualityError):
        missing(TIMES, [2, 3], None, -1)


def test_exact_cutoff_rolls_across_weekend_but_not_later_than_floor():
    r = optimistic(TIMES, [1, 4], None, 2, TIMES[0], D, NEXT)
    assert r["day"] == NEXT.isoformat() and r["actual"] == 1 and r["historical"] == 0
    assert parse_utc(r["bound"]) == BOUNDARY
    r = optimistic(TIMES, [0, 2], None, 1, BOUNDARY, NEXT, NEXT)
    assert parse_utc(r["observed"]) < BOUNDARY == parse_utc(r["bound"])


def test_unparsed_header_has_no_derived_item_or_actual_session():
    header = dict(form="8-K", acceptance_raw="20261211085500", replay_status="unparsed",
                  captured_at_utc=TIMES[1].isoformat())
    source = dict(form="8-K", observed={"feed": TIMES[0].isoformat()}, first="feed", runs=[[0, 4]])
    note = dict(form="8-K", origin="feed", header="unparsed")
    edge = dict(indices=[0, 4], right_censored=True, ciks=[1, 2])
    item = example(None, header, source, note, edge, TIMES)
    assert item["technical"]["session"] == 3 and item["possible"] == 5
    assert "session" not in item and "losses" not in item and "tags" not in item
    result = group([item])
    assert result["measured"] == 0 and result["right_censored"] == 1 and result["first_broadcasts"] == 1


def test_batch_denominator_and_earlier_are_separate():
    assert failures([0, -1, 1, None]) == dict(same=1, earlier=1, later=1, unknown=1)
    fail = dict(origin="feed", actual=1, historical=0)
    base = dict(header="stored", session=D.isoformat(), possible=2, censored=False, span=[2, 3],
                counts=dict(public_day=1, session=1, historical=2), losses={"1": fail, "2": fail})
    stats = group([dict(base, tags=["2.02"]), dict(base, tags=["5.02"])])
    assert stats["filings"] == 2 and stats["appearances"] == 4 and stats["first_broadcasts"] == 1
    assert stats["losses"]["1"]["affected_starts"] == 1
    assert stats["losses"]["1"]["affected_days"] == {D.isoformat(): 2}
