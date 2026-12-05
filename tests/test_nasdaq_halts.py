"""Nasdaq Trader trade-halt RSS tests. All inputs are synthetic fixtures; no network is used."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import httpx
import pytest

from deepstock.data import nasdaq_halts as halts

FIXTURES = Path(__file__).parent / "fixtures/us_events"
NY = halts.NEW_YORK
ENABLED = {"DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED": "true"}


def et(*args) -> datetime:
    return datetime(*args, tzinfo=NY).astimezone(timezone.utc)


def feed(pub: datetime, resumption=("", "", "")) -> str:
    text = (FIXTURES / "tradehalts_synthetic.xml").read_text(encoding="utf-8")
    return (text.replace("__PUBDATE__", format_datetime(pub.astimezone(timezone.utc), usegmt=True))
            .replace("__RESDATE__", resumption[0]).replace("__RESQUOTE__", resumption[1])
            .replace("__RESTRADE__", resumption[2]))


class Clock:
    def __init__(self, value):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, **kwargs):
        self.value += timedelta(**kwargs)


class Capture:
    def __init__(self):
        self.calls = []

    def __call__(self, provider, endpoint, value, market, restricted=False):
        assert (provider, endpoint, market, restricted) == ("NasdaqTrader", "tradehalts-rss", "US", False)
        self.calls.append(value)
        return f"{len(self.calls):064x}"


def collector(tmp_path, clock, responder, env=ENABLED, capture=None):
    seen = []

    def handler(request):
        seen.append(str(request.url))
        return responder(request)

    connection = halts.open_halt_store(tmp_path)
    poller = halts.HaltCollector(connection, env=env, http=httpx.Client(transport=httpx.MockTransport(handler)),
                                 capture=capture or Capture(), now=clock)
    return poller, connection, seen


@pytest.mark.parametrize("env", [{}, {"DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED": "false"},
                                 {**ENABLED, "DEEPSTOCK_NASDAQ_HALTS_OFFLINE": "true"}])
def test_live_gate_blocks_request_and_records_blocked_poll(tmp_path, env):
    clock = Clock(et(2026, 3, 10, 10, 0))
    poller, connection, seen = collector(tmp_path, clock, lambda r: httpx.Response(200, text=feed(clock())), env=env)
    result = poller.poll()
    assert result["status"] == "blocked_not_enabled" and not result["requested"] and seen == []
    assert connection.execute("SELECT status FROM halt_poll").fetchone()[0] == "blocked_not_enabled"
    assert connection.execute("SELECT COUNT(*) FROM halt_gate").fetchone()[0] == 0


def test_at_most_one_request_per_minute_even_after_failure_and_across_restarts(tmp_path):
    clock = Clock(et(2026, 3, 10, 10, 0))

    def timeout(request):
        raise httpx.ReadTimeout("synthetic timeout")

    poller, connection, seen = collector(tmp_path, clock, timeout)
    assert poller.poll()["status"] == "timeout"
    clock.advance(seconds=30)
    assert poller.poll() == {"status": "rate_limited", "requested": False}
    restarted, _, seen_again = collector(tmp_path, clock, lambda r: httpx.Response(200, text=feed(clock())))
    clock.advance(seconds=29)
    assert restarted.poll()["status"] == "rate_limited"
    assert len(seen) == 1 and seen_again == []
    clock.advance(seconds=1)
    assert restarted.poll()["status"] == "ok" and len(seen_again) == 1
    statuses = [row[0] for row in connection.execute("SELECT status FROM halt_poll ORDER BY poll_id")]
    assert statuses == ["timeout", "ok"]


def test_every_response_is_captured_before_parsing(tmp_path, monkeypatch):
    clock = Clock(et(2026, 3, 10, 10, 0))
    capture = Capture()
    body = feed(clock())
    original = halts.parse_halt_feed

    def checked(text):
        assert capture.calls and capture.calls[-1]["body"] == text
        assert capture.calls[-1]["observed_at"] == clock().isoformat()
        return original(text)

    monkeypatch.setattr(halts, "parse_halt_feed", checked)
    poller, _, _ = collector(tmp_path, clock, lambda r: httpx.Response(200, text=body), capture=capture)
    assert poller.poll()["status"] == "ok"
    clock.advance(seconds=61)
    error_poller, connection, _ = collector(tmp_path, clock, lambda r: httpx.Response(503, text="down"), capture=capture)
    assert error_poller.poll()["status"] == "http_error"
    assert capture.calls[-1]["http_status"] == 503 and capture.calls[-1]["body"] == "down"


def test_doctype_feed_is_parse_error(tmp_path):
    clock = Clock(et(2026, 3, 10, 10, 0))
    poller, connection, _ = collector(tmp_path, clock,
                                      lambda r: httpx.Response(200, text='<!DOCTYPE r [<!ENTITY e "x">]><rss/>'))
    assert poller.poll()["status"] == "parse_error"
    assert connection.execute("SELECT COUNT(*) FROM halt_record").fetchone()[0] == 0


def test_halt_and_resumption_are_distinct_and_changes_append_rows(tmp_path):
    clock = Clock(et(2026, 3, 10, 10, 20))
    state = {"resumption": ("", "", "")}
    poller, connection, _ = collector(tmp_path, clock,
                                      lambda r: httpx.Response(200, text=feed(clock(), state["resumption"])))
    first = poller.poll()
    assert (first["new_halts"], first["new_resumptions"]) == (2, 0)
    record = dict(connection.execute("SELECT * FROM halt_record WHERE symbol = 'SYNA'").fetchone())
    assert record["halt_key"] == "SYNA|03/10/2026|10:15:30|NASDAQ"
    assert (record["halt_date_source"], record["halt_time_source"]) == ("03/10/2026", "10:15:30")
    assert record["halt_at_source_et"] == "2026-03-10T10:15:30-04:00"
    assert record["reason_code"] == "LUDP" and record["pause_threshold_price"] == "12.34"
    first_seen = record["first_observed_at_utc"]

    state["resumption"] = ("03/10/2026", "10:25:30", "10:30:30")
    clock.advance(seconds=61)
    assert poller.poll()["new_resumptions"] == 1
    clock.advance(seconds=61)
    assert poller.poll()["new_resumptions"] == 0
    state["resumption"] = ("03/10/2026", "10:25:30", "10:31:00")
    clock.advance(seconds=61)
    assert poller.poll()["new_resumptions"] == 1
    rows = [dict(row) for row in connection.execute("SELECT * FROM halt_resumption ORDER BY resumption_id")]
    assert [row["resumption_trade_time_source"] for row in rows] == ["10:30:30", "10:31:00"]
    assert rows[0]["resumption_trade_at_source_et"] == "2026-03-10T10:30:30-04:00"
    assert rows[0]["first_observed_at_utc"] < rows[1]["first_observed_at_utc"]
    refreshed = dict(connection.execute("SELECT * FROM halt_record WHERE symbol = 'SYNA'").fetchone())
    assert refreshed["first_observed_at_utc"] == first_seen and refreshed["last_observed_at_utc"] > first_seen
    assert connection.execute("SELECT COUNT(*) FROM halt_record").fetchone()[0] == 2
    with pytest.raises(sqlite3.DatabaseError, match="immutable"):
        connection.execute("UPDATE halt_resumption SET resumption_trade_time_source = 'x'")


def test_stale_feed_only_during_session_hours(tmp_path):
    clock = Clock(et(2026, 3, 10, 10, 0))
    poller, connection, _ = collector(tmp_path, clock,
                                      lambda r: httpx.Response(200, text=feed(clock() - timedelta(minutes=10))))
    assert poller.poll()["status"] == "stale"
    assert halts.is_stale(et(2026, 3, 14, 9, 0), et(2026, 3, 14, 10, 0)) is False   # Saturday
    assert halts.is_stale(et(2026, 3, 10, 2, 0), et(2026, 3, 10, 3, 0)) is False    # before 04:00 ET
    assert halts.is_stale(et(2026, 3, 10, 9, 56), et(2026, 3, 10, 10, 0)) is False  # within 5 minutes
    assert halts.is_stale(None, et(2026, 3, 10, 10, 0)) is False
    assert halts.coverage(connection, date(2026, 3, 10))["verified_minutes"] == 0


def test_outage_creates_gap_and_report_separates_absence_from_missing_coverage(tmp_path):
    from scripts import report_us_event_logs as report
    connection = halts.open_halt_store(tmp_path)
    day = date(2026, 3, 10)
    minute = datetime.combine(day, time(3, 58), NY)
    while minute <= datetime.combine(day, time(20, 2), NY):
        status = "timeout" if time(12, 0) <= minute.time() < time(12, 30) else "ok"
        connection.execute("INSERT INTO halt_poll (observed_at_utc, status) VALUES (?, ?)",
                           (minute.astimezone(timezone.utc).isoformat(), status))
        minute += timedelta(minutes=1)
    connection.commit()
    cov = halts.coverage(connection, day)
    assert cov["minutes"] == 960 and cov["verified_minutes"] == 960 - 26
    assert cov["gaps"] == [{"start_et": "2026-03-10T12:02:00-04:00", "end_et": "2026-03-10T12:28:00-04:00", "minutes": 26}]
    section = report.halt_section(connection, day)
    assert section["absence_claim"] == "no_halts_in_verified_minutes_with_missing_coverage"
    assert section["polls"] == {"ok": 965 - 30, "timeout": 30} and section["coverage"] < 1
    assert report.halt_section(connection, date(2026, 3, 11))["absence_claim"] == "missing_coverage"
    connection.execute("DELETE FROM halt_poll WHERE status = 'timeout'")
    for offset in range(30):
        stamp = datetime.combine(day, time(12, 0), NY) + timedelta(minutes=offset)
        connection.execute("INSERT INTO halt_poll (observed_at_utc, status) VALUES (?, 'ok')",
                           (stamp.astimezone(timezone.utc).isoformat(),))
    connection.commit()
    assert report.halt_section(connection, day)["absence_claim"] == "verified_absence"


def test_halt_script_blocked_and_loop(tmp_path, capsys):
    from scripts import collect_nasdaq_halts as script
    clock = Clock(et(2026, 3, 10, 19, 58))
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, text=feed(clock()))

    http = httpx.Client(transport=httpx.MockTransport(handler))
    assert script.main(["--once", "--root", str(tmp_path)], http=http, now=clock, env={}, capture=Capture()) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "blocked_not_enabled" and seen == []
    code = script.main(["--loop", "--until-et", "20:05", "--root", str(tmp_path)], http=http, now=clock, env=ENABLED,
                       capture=Capture(), sleep=lambda s: clock.advance(seconds=s))
    output = json.loads(capsys.readouterr().out)
    assert code == 0 and output["poll_statuses"] == {"ok": 8} and output["completed_window"]
    assert len(seen) == 8
    clock.value = et(2026, 4, 3, 10, 0)  # Good Friday: not an XNYS session
    assert script.main(["--loop", "--root", str(tmp_path)], http=http, now=clock, env=ENABLED, capture=Capture()) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "outside_window" and len(seen) == 8


# --- review fixes: atomicity and structure validation ---------------------

def test_crash_between_poll_row_and_halt_rows_leaves_neither(tmp_path, monkeypatch):
    clock = Clock(et(2026, 3, 10, 10, 20))
    poller, connection, seen = collector(tmp_path, clock, lambda r: httpx.Response(200, text=feed(clock())))
    original = halts.HaltCollector._store_items

    def store_then_crash(self, *args, **kwargs):
        original(self, *args, **kwargs)
        raise RuntimeError("simulated crash before commit")

    monkeypatch.setattr(halts.HaltCollector, "_store_items", store_then_crash)
    with pytest.raises(RuntimeError):
        poller.poll()
    connection.close()
    monkeypatch.undo()
    restarted, reopened, _ = collector(tmp_path, clock, lambda r: httpx.Response(200, text=feed(clock())))
    for table in ("halt_poll", "halt_record", "halt_resumption"):
        assert reopened.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    assert reopened.execute("SELECT COUNT(*) FROM halt_gate").fetchone()[0] == 1  # the request still counts
    assert restarted.poll()["status"] == "rate_limited"
    clock.advance(seconds=60)
    result = restarted.poll()
    assert result["status"] == "ok" and result["new_halts"] == 2
    ok_without_rows = reopened.execute(
        "SELECT COUNT(*) FROM halt_poll p WHERE p.status = 'ok' AND p.item_count > 0 AND NOT EXISTS "
        "(SELECT 1 FROM halt_record r WHERE r.last_poll_id = p.poll_id)").fetchone()[0]
    rows_without_poll = reopened.execute(
        "SELECT COUNT(*) FROM halt_record r WHERE NOT EXISTS (SELECT 1 FROM halt_poll p WHERE p.poll_id = r.first_poll_id)"
    ).fetchone()[0]
    assert ok_without_rows == 0 and rows_without_poll == 0
    first = reopened.execute("SELECT first_observed_at_utc FROM halt_record WHERE symbol = 'SYNA'").fetchone()[0]
    assert first == clock().isoformat(timespec="microseconds")


def _fixture_feed(name: str, pub: datetime) -> str:
    text = (FIXTURES / name).read_text(encoding="utf-8")
    return text.replace("__PUBDATE__", format_datetime(pub.astimezone(timezone.utc), usegmt=True))


@pytest.mark.parametrize("name", ["maintenance_page.xml", "tradehalts_no_namespace.xml"])
def test_well_formed_non_feed_200_is_invalid_structure(tmp_path, name):
    clock = Clock(et(2026, 3, 10, 10, 0))
    poller, connection, _ = collector(tmp_path, clock, lambda r: httpx.Response(200, text=_fixture_feed(name, clock())))
    assert poller.poll()["status"] == "invalid_structure"
    assert connection.execute("SELECT status FROM halt_poll").fetchone()[0] == "invalid_structure"
    with pytest.raises(halts.StructureError):
        halts.parse_halt_feed(_fixture_feed(name, clock()))


def _poll_whole_day(tmp_path, name):
    clock = Clock(et(2026, 3, 10, 3, 59))
    poller, connection, _ = collector(tmp_path, clock, lambda r: httpx.Response(200, text=_fixture_feed(name, clock())))
    while clock() <= et(2026, 3, 10, 20, 1):
        poller.poll()
        clock.advance(seconds=60)
    return connection


def test_empty_valid_feed_counts_as_verified_absence(tmp_path):
    from scripts import report_us_event_logs as report
    parsed = halts.parse_halt_feed(_fixture_feed("tradehalts_empty.xml", et(2026, 3, 10, 10, 0)))
    assert parsed["items"] == [] and parsed["unparsed"] == 0
    connection = _poll_whole_day(tmp_path, "tradehalts_empty.xml")
    section = report.halt_section(connection, date(2026, 3, 10))
    assert section["polls"] == {"ok": 963} and section["coverage"] == 1.0
    assert section["absence_claim"] == "verified_absence"


def test_maintenance_responses_are_missing_coverage_not_absence(tmp_path):
    from scripts import report_us_event_logs as report
    connection = _poll_whole_day(tmp_path, "maintenance_page.xml")
    section = report.halt_section(connection, date(2026, 3, 10))
    assert section["polls"] == {"invalid_structure": 963} and section["coverage"] == 0.0
    assert section["absence_claim"] == "missing_coverage"
