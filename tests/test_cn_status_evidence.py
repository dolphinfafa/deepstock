"""Timing and identity controls for retrospective C1 evidence."""
from collections import Counter
import csv
from datetime import time
import gzip
from hashlib import sha256
import json

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_status_evidence import (
    CALENDAR, HALT, HOUR, STATUS, adjacent_parts, calendar_page, check_keys, compare_notice, day_label, describe,
    PAST, coverage_by_listing, ended_evidence, evidence_tables, intervals, known_intervals, memo_labels,
    FOCUS, memo_match, published, summarize, supplemental_evidence,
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
    other = raw + b'{"SECUCODE":"000043.SH"}'
    file.write_bytes(gzip.compress(other))
    meta = dict(info, sha256=sha256(other).hexdigest(), size=len(other))
    (tmp_path / (code + ".json")).write_text(json.dumps(meta))
    with pytest.raises(DataQualityError, match="Mixed identifiers"):
        calendar_page(tmp_path, code + ".SZ")
    file.write_bytes(gzip.compress(raw + b"changed"))
    with pytest.raises(DataQualityError):
        calendar_page(tmp_path, code + ".SZ")


def test_historical_memo_requires_exact_code_day_and_content(tmp_path):
    source = "https://q.stock.sohu.com/cn/000018/bw_9.shtml"
    label = "\u505c\u724c\u4e00\u5c0f\u65f6"
    text = ('<title>ABC(000018) - \u91cd\u5927\u4e8b\u9879\u5907\u5fd8</title>'
            '<td class="e1">2012-02-28</td><td class="e2">Other</td>'
            f'<td class="e1">2012-02-29</td><td class="e2"><span>{label}</span></td>')
    assert memo_labels(text, "000018.SZ", "20120229") == [label]
    with pytest.raises(DataQualityError):
        memo_labels(text, "000019.SZ", "20120229")
    raw = text.encode("gb18030")
    folder = tmp_path / "past/memo/000018"
    folder.mkdir(parents=True)
    info = {"size": len(raw), "sha256": sha256(raw).hexdigest(), "http": 200, "url": source}
    (folder / "9.gz").write_bytes(gzip.compress(raw))
    (folder / "9.json").write_text(json.dumps(info))
    row = {"symbol": "000018.SZ", "session": "20120229", "memo_source": source,
           "memo_sha256": info["sha256"], "memo_text_sha256": sha256(label.encode()).hexdigest()}
    memo_match(row, tmp_path)
    with pytest.raises(DataQualityError):
        memo_match(dict(row, assessment="repeated_intraday"), tmp_path)
    with pytest.raises(DataQualityError):
        memo_match(row, tmp_path, "../past")
    (tmp_path / "past").rename(tmp_path / "focus")
    memo_match(row, tmp_path, "focus")
    (tmp_path / "focus").rename(tmp_path / "past")
    for delta in ({"memo_source": source.replace("000018", "000019")}, {"session": "20120228"},
                  {"memo_text_sha256": "0" * 64}, {"memo_sha256": "0" * 64}):
        with pytest.raises(DataQualityError):
            memo_match(dict(row, **delta), tmp_path)


def test_ended_review_needs_all_disputed_dates_including_early_years():
    with PAST.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    gaps = [dict(orig=r["symbol"], code=r["symbol"], day=r["session"], slot=r["slot"]) for r in rows]
    ended = {r["code"] for r in gaps}
    assert len(ended) == 21 and len(gaps) == 67
    counts = ended_evidence(gaps, ended)
    assert counts["support"] == {"issuer_documents": 65, "dated_memos": 67, "press_references": 4}
    assert counts["assessment"]["opening_hour"] == 17
    assert counts["assessment"]["one_hour"] == 45
    with pytest.raises(DataQualityError):
        ended_evidence(gaps[1:], ended)
    with pytest.raises(DataQualityError):
        ended_evidence(gaps + [dict(gaps[0], day="20100311")], ended)


def test_supplement_uses_original_codes_without_double_counting_ended_or_timed_dates(tmp_path):
    def load_rows(table):
        with table.open(encoding="ascii", newline="") as stream:
            return [dict(orig=r["symbol"], code="001914.SZ" if r["symbol"] == "000043.SZ" else r["symbol"],
                         day=r["session"], slot=r["slot"]) for r in csv.DictReader(stream)]

    rows, past = load_rows(FOCUS), load_rows(PAST)
    ended = {r["code"] for r in past}
    unrelated = dict(rows[0], day="20120228", slot="other")
    timed = dict(rows[0], day="20120229", slot="month_end")
    gaps = rows + past + [unrelated, timed]
    calendar = {(r["orig"], r["day"]): HOUR if r is timed else () for r in gaps}
    report = supplemental_evidence(gaps, ended, calendar)
    assert report["all_priority_misses"] == 67
    assert report["previously_reviewed_ended"] == 20
    assert report["by_slot"] == {"first_session": 3, "month_end": 7, "sessions_2_to_5": 37}
    assert report["support"] == {"issuer_documents": 38, "dated_memos": 47, "press_references": 10}
    assert report["assessment"] == {
        "one_hour": 22, "opening_hour": 17, "resumed_1030": 2, "afternoon_1300": 1, "morning_unclear": 1,
        "afternoon": 1, "repeated_intraday": 1, "intraday_0936": 1, "intraday_1000": 1}
    for altered in [gaps[1:], gaps + rows[:1], [dict(rows[0], slot="other")] + gaps[1:]]:
        with pytest.raises(DataQualityError):
            supplemental_evidence(altered, ended, calendar)
    with pytest.raises(DataQualityError):
        supplemental_evidence(gaps, ended | {"001914.SZ"}, calendar)
    changed = tmp_path / "focus.csv"
    changed.write_bytes(FOCUS.read_bytes().replace(b"one_hour", b"opening_hour", 1))
    with pytest.raises(DataQualityError):
        supplemental_evidence(gaps, ended, calendar, path=changed)
    calendar[rows[0]["orig"], rows[0]["day"]] = HOUR
    with pytest.raises(DataQualityError):
        supplemental_evidence(gaps, ended, calendar)


def test_listing_coverage_keeps_unmatched_ended_and_alias_records():
    rows = [
        {"orig": "000043.SZ", "code": "001914.SZ", "day": "20120131", "slot": "month_end"},
        {"orig": "000001.SZ", "code": "000001.SZ", "day": "20120131", "slot": "month_end"},
        {"orig": "000001.SZ", "code": "000001.SZ", "day": "20120201", "slot": "first_session"},
        {"orig": "000001.SZ", "code": "000001.SZ", "day": "20120202", "slot": "other"},
    ]
    intervals_by_day = {(r["orig"], r["day"]): v for r, v in zip(rows, ((), HOUR, None, HOUR), strict=True)}
    groups = coverage_by_listing(rows, intervals_by_day, {"001914.SZ"})
    assert groups["ended_by_cutoff"] == {
        "dates": 1, "with_interval": 0, "focus_dates": 1, "focus_with_interval": 0,
        "alias_dates": 1, "alias_with_interval": 0, "historical_codes": 1}
    assert groups["not_ended_by_cutoff"] == {
        "dates": 3, "with_interval": 2, "focus_dates": 2, "focus_with_interval": 1,
        "alias_dates": 0, "alias_with_interval": 0, "historical_codes": 1}
    with pytest.raises(DataQualityError):
        coverage_by_listing(rows + [dict(rows[0], code="000001.SZ")], intervals_by_day, set())


def test_notice_linkage_needs_exact_historical_security_and_slot():
    row = {"orig": "000043.SZ", "day": "20120131", "slot": "month_end"}
    exact = {("000043.SZ", "20120131"): row}
    check_keys([], [row], {}, exact)
    for other in [dict(row, orig="001914.SZ"), dict(row, slot="other")]:
        with pytest.raises(DataQualityError):
            check_keys([], [other], {}, exact)
