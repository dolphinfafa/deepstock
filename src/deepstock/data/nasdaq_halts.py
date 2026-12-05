"""Nasdaq Trader trade-halt RSS collector with persisted pacing and coverage.

Contracts:

* At most one request per 60 seconds, enforced through ``last_request_at``
  persisted in SQLite before the request is sent (failed requests count).
* Every response, error and timeout is captured as provider evidence before
  parsing. ``first_observed_at`` is our timezone-aware response-read time.
* A halt and its resumption are distinct records. A resumption row is added
  when resumption fields first appear and again whenever they change; earlier
  rows are never overwritten.
* Each poll has an explicit status, so a coverage gap (outage, timeout, stale
  feed, parse failure, collector not running) is distinguishable from a
  verified absence of halts.

The feed URL and the ``ndaq:`` field names follow Nasdaq Trader's published
RSS field list and are to be verified against the first live capture.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import uuid
from datetime import date, datetime, time, timedelta, timezone
from email.utils import parsedate_to_datetime
from functools import lru_cache
from pathlib import Path
from typing import Callable
from xml.etree.ElementTree import ParseError
from zoneinfo import ZoneInfo

import httpx

from .sec_edgar import StructureError, UnsafeXml, safe_xml
from .store import ROOT

FEED_URL = "https://www.nasdaqtrader.com/rss.aspx?feed=tradehalts"
FEED_HOST = "www.nasdaqtrader.com"
# Namespace URI of the ndaq: fields; to verify against the first live capture.
NDAQ_NS = "http://www.nasdaqtrader.com/"
REQUIRED_ITEM_FIELDS = ("HaltDate", "HaltTime", "IssueSymbol")
NEW_YORK = ZoneInfo("America/New_York")
MIN_INTERVAL = timedelta(seconds=60)
STALE_AFTER = timedelta(minutes=5)
VERIFIED_RADIUS = timedelta(minutes=2)
STALE_WINDOW = (time(4, 0), time(20, 0))
COVERAGE_WINDOW = (time(4, 0), time(20, 0))
DEFAULT_ROOT = ROOT / "artifacts/us_sec_events"
FIELDS = ("HaltDate", "HaltTime", "IssueSymbol", "IssueName", "Market", "ReasonCode", "PauseThresholdPrice",
          "ResumptionDate", "ResumptionQuoteTime", "ResumptionTradeTime")

SCHEMA = """
CREATE TABLE IF NOT EXISTS halt_gate (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    last_request_at_utc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS halt_poll (
    poll_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT,
    requested_at_utc TEXT,
    observed_at_utc TEXT NOT NULL,
    http_status INTEGER,
    status TEXT NOT NULL CHECK (status IN ('ok', 'http_error', 'timeout', 'parse_error', 'invalid_structure', 'stale',
                                         'blocked_not_enabled')),
    item_count INTEGER NOT NULL DEFAULT 0,
    unparsed_items INTEGER NOT NULL DEFAULT 0,
    feed_pub_date TEXT,
    content_sha256 TEXT,
    capture_version TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS halt_record (
    halt_key TEXT PRIMARY KEY,
    symbol TEXT NOT NULL,
    issue_name TEXT,
    market TEXT,
    reason_code TEXT,
    halt_date_source TEXT NOT NULL,
    halt_time_source TEXT NOT NULL,
    halt_at_source_et TEXT,
    pause_threshold_price TEXT,
    first_observed_at_utc TEXT NOT NULL,
    last_observed_at_utc TEXT NOT NULL,
    first_poll_id INTEGER NOT NULL,
    last_poll_id INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS halt_resumption (
    resumption_id INTEGER PRIMARY KEY AUTOINCREMENT,
    halt_key TEXT NOT NULL,
    resumption_date_source TEXT,
    resumption_quote_time_source TEXT,
    resumption_trade_time_source TEXT,
    resumption_quote_at_source_et TEXT,
    resumption_trade_at_source_et TEXT,
    first_observed_at_utc TEXT NOT NULL,
    poll_id INTEGER NOT NULL
);
CREATE TRIGGER IF NOT EXISTS halt_resumption_no_update BEFORE UPDATE ON halt_resumption
BEGIN SELECT RAISE(ABORT, 'halt_resumption rows are immutable'); END;
CREATE TABLE IF NOT EXISTS collector_run (
    run_id TEXT PRIMARY KEY,
    collector TEXT NOT NULL,
    started_at_utc TEXT NOT NULL,
    finished_at_utc TEXT,
    status TEXT CHECK (status IN ('running', 'ok', 'partial', 'error', 'blocked_not_enabled')),
    requests INTEGER NOT NULL DEFAULT 0,
    new_rows INTEGER NOT NULL DEFAULT 0,
    error TEXT,
    capture_versions_json TEXT NOT NULL DEFAULT '[]',
    window_start_et TEXT,
    window_end_et TEXT,
    completed_window INTEGER NOT NULL DEFAULT 0
);
"""


def _utc(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("Timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def open_halt_store(root: Path | str = DEFAULT_ROOT) -> sqlite3.Connection:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(root / "halts.sqlite3", timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.executescript(SCHEMA)
    return connection


def halts_gate(env=None) -> tuple[bool, str]:
    env = os.environ if env is None else env
    if str(env.get("DEEPSTOCK_NASDAQ_HALTS_OFFLINE", "")).strip().lower() == "true":
        return False, "DEEPSTOCK_NASDAQ_HALTS_OFFLINE is true"
    if str(env.get("DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED", "")).strip().lower() != "true":
        return False, "DEEPSTOCK_NASDAQ_HALTS_LIVE_ENABLED is not true"
    return True, "enabled"


@lru_cache(maxsize=1)
def _xnys():
    import exchange_calendars as xcals
    return xcals.get_calendar("XNYS", start="2014-01-02")


def is_xnys_session(day: date) -> bool:
    import pandas as pd
    return bool(_xnys().is_session(pd.Timestamp(day)))


def _parse_source_time(day: str | None, clock: str | None) -> str | None:
    """Parse a source MM/DD/YYYY date and HH:MM:SS[.fff] time as US Eastern."""
    if not day or not clock:
        return None
    for pattern in ("%m/%d/%Y %H:%M:%S.%f", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M"):
        try:
            return datetime.strptime(f"{day.strip()} {clock.strip()}", pattern).replace(tzinfo=NEW_YORK).isoformat()
        except ValueError:
            continue
    return None


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_halt_feed(text: str) -> dict:
    """Parse the trade-halt RSS.

    Raises UnsafeXml/ParseError for unsafe or malformed XML and StructureError
    unless the document is ``<rss><channel>`` with a channel title and the
    ``ndaq`` namespace declared as NDAQ_NS. A valid channel with zero items is a
    genuine empty feed. An item without namespaced HaltDate, HaltTime and
    IssueSymbol, or with an unparseable halt time, is counted as unparsed.
    """
    root = safe_xml(text)
    if root.tag != "rss":
        raise StructureError(f"Expected rss root, found {root.tag[:80]}")
    channel = root.find("channel")
    if channel is None or channel.find("title") is None:
        raise StructureError("RSS document lacks channel or channel title")
    declared = set(re.findall(r"""xmlns:ndaq\s*=\s*["']([^"']*)["']""", text))
    if declared != {NDAQ_NS}:
        raise StructureError("RSS document does not declare the expected ndaq namespace")
    pub = None
    for name in ("lastBuildDate", "pubDate"):
        value = (channel.findtext(name) or "").strip()
        if not value:
            continue
        try:
            stamp = parsedate_to_datetime(value)
        except (TypeError, ValueError):
            stamp = None
        if stamp is not None and stamp.tzinfo is not None and (pub is None or stamp > pub):
            pub = stamp
    items, unparsed = [], 0
    for item in channel.findall("item"):
        values = {name: ((item.findtext(f"{{{NDAQ_NS}}}{name}") or "").strip() or None) for name in FIELDS}
        halt_at = _parse_source_time(values["HaltDate"], values["HaltTime"])
        if any(not values[name] for name in REQUIRED_ITEM_FIELDS) or halt_at is None:
            unparsed += 1
            continue
        resumption_day = values["ResumptionDate"] or None
        items.append({
            **values,
            "halt_at_et": halt_at,
            "resumption_quote_at_et": _parse_source_time(resumption_day, values["ResumptionQuoteTime"]),
            "resumption_trade_at_et": _parse_source_time(resumption_day, values["ResumptionTradeTime"]),
            "halt_key": "|".join([values["IssueSymbol"], values["HaltDate"], values["HaltTime"], values["Market"] or ""]),
        })
    return {"items": items, "unparsed": unparsed, "feed_pub_date": pub}


def is_stale(feed_pub: datetime | None, observed: datetime, stale_after: timedelta = STALE_AFTER) -> bool:
    if feed_pub is None:
        return False
    local = observed.astimezone(NEW_YORK)
    if not (STALE_WINDOW[0] <= local.time() <= STALE_WINDOW[1] and is_xnys_session(local.date())):
        return False
    return observed - feed_pub > stale_after


def _default_capture(provider, endpoint, value, market, restricted=False):
    from deepstock.data.capture import capture_response
    return capture_response(provider, endpoint, value, market, restricted=restricted)


class HaltCollector:
    def __init__(self, connection: sqlite3.Connection, *, env=None, http: httpx.Client | None = None,
                 capture=_default_capture, now: Callable[[], datetime] | None = None, timeout: float = 15.0):
        self.connection = connection
        self.env = os.environ if env is None else env
        self.http = http
        self.capture = capture
        self.now = now or (lambda: datetime.now(timezone.utc))
        self.timeout = timeout
        self.requests = 0

    def enabled(self) -> tuple[bool, str]:
        return halts_gate(self.env)

    def _client(self) -> httpx.Client:
        if self.http is None:
            self.http = httpx.Client(timeout=httpx.Timeout(self.timeout, connect=5.0), follow_redirects=False)
        return self.http

    def _reserve(self) -> datetime | None:
        """Persist the request time if 60 s have passed; otherwise return None."""
        now = self.now()
        with self.connection:
            row = self.connection.execute("SELECT last_request_at_utc FROM halt_gate WHERE id = 1").fetchone()
            if row is not None:
                last = datetime.fromisoformat(row["last_request_at_utc"])
                if now - last < MIN_INTERVAL and now >= last:
                    return None
            self.connection.execute(
                "INSERT INTO halt_gate (id, last_request_at_utc) VALUES (1, ?) "
                "ON CONFLICT(id) DO UPDATE SET last_request_at_utc = excluded.last_request_at_utc", (_utc(now),))
        return now

    def _insert_poll(self, run_id, requested, observed, status, http_status=None, item_count=0, unparsed=0,
                     feed_pub=None, sha=None, version=None, error=None, commit=True) -> int:
        cursor = self.connection.execute(
            "INSERT INTO halt_poll (run_id, requested_at_utc, observed_at_utc, http_status, status, item_count, "
            "unparsed_items, feed_pub_date, content_sha256, capture_version, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (run_id, requested and _utc(requested), _utc(observed), http_status, status, item_count, unparsed,
             feed_pub and feed_pub.isoformat(), sha, version, error and error[:500]))
        if commit:
            self.connection.commit()
        return cursor.lastrowid

    def poll(self, run_id: str | None = None) -> dict:
        enabled, reason = self.enabled()
        if not enabled:
            poll_id = self._insert_poll(run_id, None, self.now(), "blocked_not_enabled", error=reason)
            return {"status": "blocked_not_enabled", "poll_id": poll_id, "reason": reason, "requested": False}
        requested = self._reserve()
        if requested is None:
            return {"status": "rate_limited", "requested": False}
        self.requests += 1
        try:
            response = self._client().get(FEED_URL, headers={"User-Agent": "deepstock-research/1.0",
                                                             "Accept": "application/rss+xml, application/xml"},
                                          follow_redirects=False)
            body = response.text
            observed = self.now()
        except httpx.HTTPError as error:
            observed = self.now()
            status = "timeout" if isinstance(error, httpx.TimeoutException) else "http_error"
            message = f"{type(error).__name__}: {error}"[:500]
            version = self.capture("NasdaqTrader", "tradehalts-rss", {
                "url": FEED_URL, "http_status": None, "requested_at": requested.isoformat(),
                "observed_at": observed.isoformat(), "error": message, "body": None}, "US", restricted=False)
            poll_id = self._insert_poll(run_id, requested, observed, status, version=version, error=message)
            return {"status": status, "poll_id": poll_id, "requested": True, "capture_version": version}
        sha = hashlib.sha256(body.encode("utf-8", "replace")).hexdigest()
        version = self.capture("NasdaqTrader", "tradehalts-rss", {
            "url": FEED_URL, "http_status": response.status_code, "requested_at": requested.isoformat(),
            "observed_at": observed.isoformat(), "body": body}, "US", restricted=False)
        if response.status_code != 200:
            poll_id = self._insert_poll(run_id, requested, observed, "http_error", response.status_code, sha=sha,
                                        version=version, error=f"HTTP {response.status_code}")
            return {"status": "http_error", "poll_id": poll_id, "requested": True, "capture_version": version}
        try:
            parsed = parse_halt_feed(body)
        except StructureError as error:
            poll_id = self._insert_poll(run_id, requested, observed, "invalid_structure", 200, sha=sha,
                                        version=version, error=str(error))
            return {"status": "invalid_structure", "poll_id": poll_id, "requested": True, "capture_version": version}
        except (UnsafeXml, ParseError) as error:
            poll_id = self._insert_poll(run_id, requested, observed, "parse_error", 200, sha=sha, version=version,
                                        error=str(error))
            return {"status": "parse_error", "poll_id": poll_id, "requested": True, "capture_version": version}
        status = "ok"
        error = None
        if parsed["unparsed"]:
            status, error = "parse_error", f"{parsed['unparsed']} unparsed items"
        elif is_stale(parsed["feed_pub_date"], observed):
            status, error = "stale", "Feed publication time older than the staleness limit"
        try:
            # The poll row and its halt/resumption rows commit in one transaction:
            # a crash leaves neither an ok poll without rows nor rows without a poll.
            poll_id = self._insert_poll(run_id, requested, observed, status, 200, len(parsed["items"]),
                                        parsed["unparsed"], parsed["feed_pub_date"], sha, version, error, commit=False)
            counts = self._store_items(parsed["items"], observed, poll_id)
            self.connection.commit()
        except BaseException:
            self.connection.rollback()
            raise
        return {"status": status, "poll_id": poll_id, "requested": True, "capture_version": version,
                "items": len(parsed["items"]), **counts}

    def _store_items(self, items: list[dict], observed: datetime, poll_id: int) -> dict:
        new_halts = new_resumptions = 0
        stamp = _utc(observed)
        # Runs inside the caller's transaction; the caller commits.
        for item in items:
            cursor = self.connection.execute(
                "INSERT OR IGNORE INTO halt_record (halt_key, symbol, issue_name, market, reason_code, "
                "halt_date_source, halt_time_source, halt_at_source_et, pause_threshold_price, "
                "first_observed_at_utc, last_observed_at_utc, first_poll_id, last_poll_id) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (item["halt_key"], item["IssueSymbol"], item["IssueName"], item["Market"], item["ReasonCode"],
                 item["HaltDate"], item["HaltTime"], item["halt_at_et"], item["PauseThresholdPrice"],
                 stamp, stamp, poll_id, poll_id))
            if cursor.rowcount == 1:
                new_halts += 1
            else:
                self.connection.execute(
                    "UPDATE halt_record SET last_observed_at_utc = MAX(last_observed_at_utc, ?), last_poll_id = ? "
                    "WHERE halt_key = ?", (stamp, poll_id, item["halt_key"]))
            fields = (item["ResumptionDate"], item["ResumptionQuoteTime"], item["ResumptionTradeTime"])
            if not any(fields):
                continue
            latest = self.connection.execute(
                "SELECT resumption_date_source, resumption_quote_time_source, resumption_trade_time_source "
                "FROM halt_resumption WHERE halt_key = ? ORDER BY resumption_id DESC LIMIT 1",
                (item["halt_key"],)).fetchone()
            if latest is not None and tuple(latest) == fields:
                continue
            self.connection.execute(
                "INSERT INTO halt_resumption (halt_key, resumption_date_source, resumption_quote_time_source, "
                "resumption_trade_time_source, resumption_quote_at_source_et, resumption_trade_at_source_et, "
                "first_observed_at_utc, poll_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (item["halt_key"], *fields, item["resumption_quote_at_et"], item["resumption_trade_at_et"],
                 stamp, poll_id))
            new_resumptions += 1
        return {"new_halts": new_halts, "new_resumptions": new_resumptions}


def coverage(connection: sqlite3.Connection, day: date, window: tuple[time, time] = COVERAGE_WINDOW,
             radius: timedelta = VERIFIED_RADIUS, table: str = "halt_poll") -> dict:
    """Minute-level verified coverage for one New York date.

    A minute counts as verified only if an ``ok`` poll was observed within
    ``radius`` of it. All other minutes are gaps (outage, timeout, stale feed,
    parse failure, blocked or no collector running).
    """
    start = datetime.combine(day, window[0], NEW_YORK)
    end = datetime.combine(day, window[1], NEW_YORK)
    polls = [datetime.fromisoformat(row[0]) for row in connection.execute(
        f"SELECT observed_at_utc FROM {table} WHERE status = 'ok' AND observed_at_utc BETWEEN ? AND ? "
        "ORDER BY observed_at_utc", (_utc(start - radius), _utc(end + radius)))]
    minutes = int((end - start).total_seconds() // 60)
    verified, gaps, gap_start, index = 0, [], None, 0
    for offset in range(minutes):
        minute = start + timedelta(minutes=offset)
        while index < len(polls) and polls[index] < minute - radius:
            index += 1
        ok = index < len(polls) and polls[index] <= minute + radius
        if ok:
            verified += 1
            if gap_start is not None:
                gaps.append((gap_start, minute))
                gap_start = None
        elif gap_start is None:
            gap_start = minute
    if gap_start is not None:
        gaps.append((gap_start, end))
    return {
        "minutes": minutes,
        "verified_minutes": verified,
        "coverage": verified / minutes if minutes else 0.0,
        "gaps": [{"start_et": a.isoformat(), "end_et": b.isoformat(),
                  "minutes": int((b - a).total_seconds() // 60)} for a, b in gaps],
    }


def run_summary(connection: sqlite3.Connection) -> dict:
    return {
        "polls": {row["status"]: row["n"] for row in connection.execute(
            "SELECT status, COUNT(*) AS n FROM halt_poll GROUP BY status")},
        "halts": connection.execute("SELECT COUNT(*) FROM halt_record").fetchone()[0],
        "resumptions": connection.execute("SELECT COUNT(*) FROM halt_resumption").fetchone()[0],
        "last_poll": connection.execute("SELECT MAX(observed_at_utc) FROM halt_poll").fetchone()[0],
    }


def new_run_id() -> str:
    return uuid.uuid4().hex


def start_run(connection, run_id: str, now: datetime) -> None:
    connection.execute("INSERT INTO collector_run (run_id, collector, started_at_utc, status) VALUES (?, 'nasdaq_halts', ?, 'running')",
                       (run_id, _utc(now)))
    connection.commit()


def finish_run(connection, run_id: str, now: datetime, status: str, *, requests: int, new_rows: int,
               error: str | None, versions: list[str], window: tuple[str, str] | None, completed_window: bool) -> None:
    connection.execute(
        "UPDATE collector_run SET finished_at_utc = ?, status = ?, requests = ?, new_rows = ?, error = ?, "
        "capture_versions_json = ?, window_start_et = ?, window_end_et = ?, completed_window = ? WHERE run_id = ?",
        (_utc(now), status, requests, new_rows, error and error[:1000], json.dumps(versions[-500:]),
         window[0] if window else None, window[1] if window else None, int(completed_window), run_id))
    connection.commit()
