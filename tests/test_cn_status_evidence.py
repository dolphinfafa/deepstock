"""Timing and identity controls for retrospective C1 evidence."""
from collections import Counter
from datetime import time
import gzip
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_status_evidence import (
    CALENDAR, HALT, HOUR, STATUS, adjacent_parts, calendar_page, check_keys, compare_notice, day_label, describe,
    evidence_tables, intervals, known_intervals, published, summarize,
)


def test_same_day_publications_and_secondary_clocks():
    names, times, pdf, web = evidence_tables()
    assert (len(names), len(times), pdf, web) == (72, 66, 97, 23)
    assert sum(bool(r["later_effective"]) for r in names.values()) == 5
    assert Counter(r["assessment"] for r in names.values() if r["slot"] == "month_end") == {
        "abbreviation_effective": 3, "decision_or_proposal": 2,
        "warning_during_halt": 1, "warning_with_halt": 2}
    assert Counter(r["public_time"] or r["issuer_time"] for r in times.values()) == {
        "opening_hour": 31, "one_hour": 26, "intraday_1000": 1, "afternoon": 4,
        "intraday_093448": 1, "intraday_093003": 1, "morning_unclear": 1, "intraday_1355": 1}
    assert ("000043.SZ", "20120131") in times
    assert ("001914.SZ", "20120131") not in times
    assert times["002455.SZ", "20120330"]["issuer_time"] == "wrong_year"
    assert compare_notice(times["000820.SZ", "20130426"], ((time(9, 30), time(10, 31)),)) == "minute_only"
    assert compare_notice(times["000820.SZ", "20130426"], ((time(9, 31), time(10, 31)),)) == "different"


@pytest.mark.parametrize("target", [HALT, STATUS])
def test_modified_sources_are_rejected(target, tmp_path):
    changed = tmp_path / target.name
    changed.write_bytes(target.read_bytes().replace(b"https://", b"http://", 1))
    with pytest.raises(DataQualityError):
        evidence_tables(**{"halts" if target == HALT else "status": changed})
    with pytest.raises(DataQualityError):
        published("https://other.invalid/2020-03-03/123.pdf")


def test_timing_requires_same_date_precision_and_positive_order():
    stamp = day_label("20120330")
    raw = f"{stamp}  9:30-{stamp}  10:30"
    assert intervals([raw], "20120330") == HOUR
    assert describe(HOUR) == "0930_to_1030"
    for broken in [raw.replace("9:30", "9:67"), raw.replace("10:30", "25:00"),
                   raw.replace("9:30", "10:31"), raw.replace("10:30", "10:30:10"),
                   raw.replace(stamp, day_label("20120331"), 1), ""]:
        assert intervals([raw, broken], "20120330") is None
    late = f"{stamp}  13:00-{stamp}  15:00"
    assert describe(intervals([late], "20120330")) == "after_0930"
    both = intervals([late, raw], "20120330")
    assert describe(both) == "0930_other" and len(both) == 2
    assert describe(()) == "no_interval" and describe(None) == "unresolved_interval"


def test_timed_controls_keep_midday_disagreement_and_missing_separate():
    rows = [{"suspend_type": "R"}, {"suspend_type": "S", "suspend_timing": "9:30 - 13:00:00"}]
    a = known_intervals(rows)
    assert a == ((time(9, 30), time(13)),)
    b = ((time(9, 30), time(11, 30)),)
    v = summarize([], {}, {}, {"a": HOUR, "b": b, "c": (), "d": HOUR}, {"a": HOUR, "b": a, "c": a, "d": a})
    assert v["same_symbol_controls"] == {
        "same_intervals": 1, "midday_end_difference": 1, "missing": 1, "different_intervals": 1}
    assert v["first_minute"] == {"same_first_minute": 3}
    assert adjacent_parts(HOUR, ((time(9, 30), time(10)), (time(10), time(10, 30))))
    assert not adjacent_parts(HOUR, ((time(9, 30), time(10)), (time(10, 1), time(10, 30))))
    assert not adjacent_parts(HOUR, ((time(9, 30), time(10)), (time(10), time(10, 31))))


def test_calendar_requires_proper_exchange_and_pinned_content(tmp_path):
    code = "000043"
    raw = b'{"SECUCODE":"000043.SZ","EVENT_TYPE_CODE":"023","LEVEL1_CONTENT":"test"}'
    info = {"url": CALENDAR + code + ".html", "sha256": sha256(raw).hexdigest(),
            "status": 200, "encoding": "utf-8", "size": len(raw)}
    (tmp_path / (code + ".json")).write_text(json.dumps(info))
    file = tmp_path / (code + ".html.gz")
    file.write_bytes(gzip.compress(raw))
    assert calendar_page(tmp_path, code + ".SZ")[1:] == (True, ["test"])
    assert calendar_page(tmp_path, code + ".SH")[1:] == (False, [])
    file.write_bytes(gzip.compress(raw + b"changed"))
    with pytest.raises(DataQualityError):
        calendar_page(tmp_path, code + ".SZ")


def test_notice_linkage_needs_exact_historical_security_and_slot():
    row = {"orig": "000043.SZ", "day": "20120131", "slot": "month_end"}
    exact = {("000043.SZ", "20120131"): row}
    check_keys([], [row], {}, exact)
    for other in [dict(row, orig="001914.SZ"), dict(row, slot="other")]:
        with pytest.raises(DataQualityError):
            check_keys([], [other], {}, exact)
