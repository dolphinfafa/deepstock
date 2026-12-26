"""Release minute, timezone and GAAP period tests independent of the private issuer archive."""
from datetime import date, datetime, timezone

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_sec_publisher_times as p


def timed(clock, **kw):
    return dict(dict(kind="syndicated", clock_et=clock, publication_day="2024-07-31", zone="EDT"), **kw)


def test_pinned_public_review_preserves_every_source_and_both_missing_tables():
    rows = p.public(p.DOCS / p.SOURCE)
    assert len(rows) == 37 and {k for k, r in rows.items() if not r["clock_et"]} == {73}
    assert {k for k, r in rows.items() if r["reading"] == "incomplete"} == {73, 140}
    assert rows[188]["columns"] == "last_two" and rows[188]["basic"] == "6.11"


def test_minute_interval_must_contain_acceptance_or_be_strictly_separate():
    day = date(2024, 7, 31)
    accepted = datetime(2024, 7, 31, 11, 15, 17, tzinfo=timezone.utc)
    for clock, status in (("07:14", "earlier"), ("07:15", "same_minute"), ("07:16", "later")):
        outcome = p.interval(timed(clock), accepted, day)
        assert outcome["relation"] == status and outcome["decision"] == "same"
        assert outcome["bounds"] == ["2024-07-31"] * 2
    assert p.interval(timed("07:15"), accepted.replace(second=0), day)["relation"] == "same_minute"
    assert p.interval(timed("07:14"), accepted.replace(second=0), day)["relation"] == "earlier"


def test_cutoff_is_strict_and_a_late_periodic_cannot_shift_it():
    accepted = datetime(2024, 7, 31, 12, 45, tzinfo=timezone.utc)
    day = date(2024, 8, 1)
    before = p.interval(timed("08:29"), accepted, day)
    after = p.interval(timed("08:30"), accepted, day)
    assert before["bounds"] == ["2024-07-31"] * 2 and before["decision"] == "earlier"
    assert after["bounds"] == ["2024-08-01"] * 2 and after["decision"] == "same"
    with pytest.raises(DataQualityError):
        p.interval(timed("08:29"), accepted, date(2024, 7, 31))


def test_timezone_day_and_unknown_time():
    day = date(2024, 7, 31)
    accepted = datetime(2024, 7, 31, 11, 16, tzinfo=timezone.utc)
    for r in (timed("07:15", zone="EST"), timed("07:15", zone=""), timed("07:15", kind="issuer"),
              timed("", kind="wire"), timed("07:15", publication_day="2024-07-29")):
        with pytest.raises(DataQualityError):
            p.interval(r, accepted, day)
    assert p.interval(timed("", kind="issuer", zone=""), accepted, day) == dict(
        decision="unknown", relation="unknown", bounds=[])


def test_naive_prior_values_wrong_role_or_missing_cell_cannot_fill_a_second_year():
    review = dict(form="10-Q", end="2024-06-30", prior_end="2023-06-30", columns="first_two", reading="signed",
                  basic="-0.10", diluted="-0.11", prior_basic="0.70", prior_diluted="0.69")
    now = [dict(form="10-Q", end=review["end"], kind=k, signed=review[k]) for k in ("basic", "diluted")]
    old = [dict(form="10-Q", end=review["prior_end"], kind=k, signed=review["prior_" + k])
           for k in ("basic", "diluted")]
    assert p.compare(review, now, old[::-1]) == "all_four"
    assert p.compare(dict(review, prior_basic="-0.70"), now, old) == "different"
    for change in (dict(prior_diluted=""), dict(columns="last_two"), dict(form="10-K"),
                   dict(prior_end=review["end"]), dict(reading="incomplete", columns="none", note="separate_pdf")):
        with pytest.raises(DataQualityError):
            p.compare(dict(review, **change), now, old)
    partial = dict.fromkeys(p.VALUES, "")
    assert p.compare(dict(partial, reading="incomplete", columns="none", note="continuing_only"), now, old) == "incomplete"
