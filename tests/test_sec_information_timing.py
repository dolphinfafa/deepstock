"""Boundary checks for necessary timing conditions on separate filing and issuer evidence."""
from datetime import date, datetime, timedelta, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_information_timing as clocks


def utc(day, hour, minute, second=0):
    return datetime.combine(day, datetime.min.time()).replace(
        hour=hour, minute=minute, second=second, tzinfo=timezone.utc)


def test_first_possible_session_is_strict_and_respects_a_filing_delay():
    # 08:30 New York plus 30 minutes touches the cutoff. July 4 was a holiday.
    d, nxt = date(2024, 7, 3), date(2024, 7, 5)
    assert clocks.lower_bound(utc(d, 12, 29, 59), d) == d
    assert clocks.lower_bound(utc(d, 12, 30), d) == nxt
    assert clocks.lower_bound(utc(d, 12, 29, 59), nxt) == nxt
    assert clocks.spacing(nxt, d) == "one"
    assert clocks.spacing(d, nxt) == "by_original"
    assert clocks.spacing(date(2024, 7, 8), d) == "two_to_five"
    assert clocks.spacing(date(2024, 7, 12), d) == "six_to_twenty"
    assert clocks.spacing(date(2024, 8, 6), d) == "over_twenty"
    with pytest.raises(DataQualityError):
        clocks.lower_bound(utc(d, 12, 28), d - timedelta(days=1))


def test_questions_coverage_requires_an_answer_source_and_a_separate_end_clock():
    day = date(2024, 2, 1)
    start = dict(call_day="2024-02-01", clock_et="08:00", scheduled_end_et="", coverage="qa")
    assert clocks.questions(start, day) == "not_excluded"
    assert clocks.questions(dict(start, scheduled_end_et="08:30"), day) == "too_late"
    assert clocks.questions(dict(start, coverage="prepared"), day) == "not_verified"
    assert clocks.questions(None, day) == "not_verified"


def test_all_four_fields_must_match_and_the_older_report_must_exist():
    x = dict(cik=1, form="10-Q", period="2023-06-30", filed="2023-07-24", accepted="2023-07-24T11:00Z", url="old")
    y = dict(x, period="2024-06-30", filed="2024-07-23", accepted="2024-07-23T12:00Z", url="new")
    e = dict(current=y, candidates=[x])
    sec = {u: {"identity": "single", "risk": {"status": "long"}, "mdna": {"status": "long"}} for u in ("old", "new")}
    nav = {u: {"risk": {"status": "both"}, "mdna": {"status": "both"}} for u in ("old", "new")}
    assert clocks.pair_evidence(e, sec, nav)["corroborated"]
    nav["old"]["mdna"]["status"] = "start_disagreement"
    a = clocks.pair_evidence(e, sec, nav)
    assert a["both_fields"] and not a["corroborated"]
    assert not clocks.pair_evidence(dict(e, candidates=[]), sec, nav)["pair"]
    with pytest.raises(DataQualityError):
        clocks.pair_evidence(dict(e, candidates=[dict(x, cik=4)]), sec, nav)
