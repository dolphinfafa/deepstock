"""SQLite store for SEC disclosure observations and point-in-time events.

The store is append-oriented evidence:

* ``sec_observation.first_observed_at_utc`` is never overwritten; later
  sightings only advance ``last_observed_at_utc``. The earliest feed or
  daily-index sighting is the filing's discovery time.
* ``sec_filing.details_available_at_utc`` is the read time of the first
  complete header (form, items, acceptance) and is set only once.
* ``sec_event`` rows are insert-only. A trigger to block UPDATE and DELETE
  keeps assigned sessions and buckets immutable.
* Every row references the provider capture version it came from.

The database lives under the ignored ``artifacts/`` tree; it is machine-local
runtime state and never enters Git.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .store import ROOT

DEFAULT_ROOT = ROOT / "artifacts/us_sec_events"
RETRY_INITIAL = timedelta(minutes=10)
RETRY_MAX = timedelta(hours=6)

SCHEMA = """
CREATE TABLE IF NOT EXISTS sec_filing (
    accession TEXT PRIMARY KEY,
    form TEXT,
    is_amendment INTEGER,
    filed_date TEXT,
    period_of_report TEXT,
    acceptance_raw TEXT,
    acceptance_at_utc TEXT,
    sec_public_at_utc TEXT,
    details_available_at_utc TEXT,
    items_json TEXT,
    event_type TEXT,
    header_capture_version TEXT,
    header_error TEXT,
    status TEXT NOT NULL CHECK (status IN ('pending_header', 'complete', 'unparsed')),
    created_at_utc TEXT NOT NULL,
    updated_at_utc TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sec_filing_party (
    accession TEXT NOT NULL,
    cik INTEGER NOT NULL,
    company_name TEXT,
    role TEXT NOT NULL DEFAULT 'filer',
    source TEXT NOT NULL,
    PRIMARY KEY (accession, cik)
);
CREATE TABLE IF NOT EXISTS sec_observation (
    channel TEXT NOT NULL CHECK (channel IN ('feed', 'header', 'daily_index')),
    accession TEXT NOT NULL,
    first_observed_at_utc TEXT NOT NULL,
    last_observed_at_utc TEXT NOT NULL,
    capture_version TEXT NOT NULL,
    last_capture_version TEXT NOT NULL,
    PRIMARY KEY (channel, accession)
);
CREATE TABLE IF NOT EXISTS sec_event (
    accession TEXT NOT NULL,
    cik INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    items TEXT NOT NULL,
    sec_public_at_utc TEXT NOT NULL,
    first_observed_at_utc TEXT NOT NULL,
    first_channel TEXT NOT NULL,
    details_available_at_utc TEXT NOT NULL,
    availability_at_utc TEXT NOT NULL,
    session_date TEXT NOT NULL,
    public_session_date TEXT NOT NULL,
    timing TEXT NOT NULL CHECK (timing IN ('overnight', 'intraday')),
    bucket TEXT NOT NULL CHECK (bucket IN ('overnight', 'intraday', 'late_observed', 'amendment_only', 'recovered_late')),
    cluster_first INTEGER NOT NULL,
    assigned_at_utc TEXT NOT NULL,
    PRIMARY KEY (accession, cik)
);
CREATE TRIGGER IF NOT EXISTS sec_event_no_update BEFORE UPDATE ON sec_event
BEGIN SELECT RAISE(ABORT, 'sec_event rows are immutable'); END;
CREATE TRIGGER IF NOT EXISTS sec_event_no_delete BEFORE DELETE ON sec_event
BEGIN SELECT RAISE(ABORT, 'sec_event rows are immutable'); END;
CREATE TABLE IF NOT EXISTS sec_amendment_link (
    accession TEXT NOT NULL,
    cik INTEGER NOT NULL,
    original_accession TEXT,
    rule TEXT NOT NULL,
    linked_at_utc TEXT NOT NULL,
    PRIMARY KEY (accession, cik)
);
CREATE TABLE IF NOT EXISTS sec_feed_poll (
    poll_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT,
    observed_at_utc TEXT NOT NULL,
    http_status INTEGER,
    status TEXT NOT NULL CHECK (status IN ('ok', 'http_error', 'timeout', 'parse_error', 'invalid_structure')),
    entries INTEGER NOT NULL DEFAULT 0,
    new_accessions INTEGER NOT NULL DEFAULT 0,
    unparsed_entries INTEGER NOT NULL DEFAULT 0,
    capture_version TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS sec_daily_index_run (
    index_date TEXT NOT NULL,
    run_id TEXT NOT NULL,
    observed_at_utc TEXT,
    http_status INTEGER,
    status TEXT NOT NULL CHECK (status IN ('ok', 'partial', 'not_found', 'invalid_structure', 'error')),
    rows INTEGER NOT NULL DEFAULT 0,
    eight_k_accessions INTEGER NOT NULL DEFAULT 0,
    new_accessions INTEGER NOT NULL DEFAULT 0,
    missing_from_feed INTEGER NOT NULL DEFAULT 0,
    unparsed_lines INTEGER NOT NULL DEFAULT 0,
    capture_version TEXT,
    error TEXT,
    PRIMARY KEY (index_date, run_id)
);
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
CREATE TABLE IF NOT EXISTS header_retry (
    accession TEXT PRIMARY KEY,
    attempts INTEGER NOT NULL,
    last_attempt_at_utc TEXT NOT NULL,
    next_attempt_at_utc TEXT NOT NULL,
    last_error TEXT
);
"""


def utc_text(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("Timestamps must be timezone-aware")
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def parse_utc(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None


def open_disclosure_store(root: Path | str = DEFAULT_ROOT) -> sqlite3.Connection:
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(root / "events.sqlite3", timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.executescript(SCHEMA)
    return connection


def ensure_filing(connection: sqlite3.Connection, accession: str, form: str | None, now: datetime) -> bool:
    """Create a pending filing row if unknown. Returns True when new."""
    cursor = connection.execute(
        "INSERT OR IGNORE INTO sec_filing (accession, form, is_amendment, status, created_at_utc, updated_at_utc) "
        "VALUES (?, ?, ?, 'pending_header', ?, ?)",
        (accession, form, int(bool(form and form.upper().endswith("/A"))), utc_text(now), utc_text(now)))
    return cursor.rowcount == 1


def record_party(connection, accession: str, cik: int, name: str | None, role: str, source: str) -> None:
    connection.execute(
        "INSERT OR IGNORE INTO sec_filing_party (accession, cik, company_name, role, source) VALUES (?, ?, ?, ?, ?)",
        (accession, int(cik), name, role, source))


def observe(connection, channel: str, accession: str, observed_at: datetime, capture_version: str) -> bool:
    """Record a sighting. first_observed_at is never overwritten. Returns True when first."""
    stamp = utc_text(observed_at)
    cursor = connection.execute(
        "INSERT OR IGNORE INTO sec_observation (channel, accession, first_observed_at_utc, last_observed_at_utc, "
        "capture_version, last_capture_version) VALUES (?, ?, ?, ?, ?, ?)",
        (channel, accession, stamp, stamp, capture_version, capture_version))
    if cursor.rowcount == 1:
        return True
    connection.execute(
        "UPDATE sec_observation SET last_observed_at_utc = MAX(last_observed_at_utc, ?), last_capture_version = ? "
        "WHERE channel = ? AND accession = ?", (stamp, capture_version, channel, accession))
    return False


def first_observation(connection, accession: str) -> tuple[datetime, str] | None:
    """Earliest sighting across discovery channels (feed, daily index)."""
    row = connection.execute(
        "SELECT channel, first_observed_at_utc FROM sec_observation WHERE accession = ? AND channel != 'header' "
        "ORDER BY first_observed_at_utc, channel LIMIT 1", (accession,)).fetchone()
    return (parse_utc(row["first_observed_at_utc"]), row["channel"]) if row else None


def retry_delay(attempts: int) -> timedelta:
    """10 minutes, doubling per failed attempt, capped at 6 hours."""
    delay = RETRY_INITIAL * (2 ** max(0, attempts - 1))
    return min(delay, RETRY_MAX)


def schedule_retry(connection, accession: str, now: datetime, error: str) -> datetime:
    row = connection.execute("SELECT attempts FROM header_retry WHERE accession = ?", (accession,)).fetchone()
    attempts = (row["attempts"] if row else 0) + 1
    due = now + retry_delay(attempts)
    connection.execute(
        "INSERT INTO header_retry (accession, attempts, last_attempt_at_utc, next_attempt_at_utc, last_error) "
        "VALUES (?, ?, ?, ?, ?) ON CONFLICT(accession) DO UPDATE SET attempts = excluded.attempts, "
        "last_attempt_at_utc = excluded.last_attempt_at_utc, next_attempt_at_utc = excluded.next_attempt_at_utc, "
        "last_error = excluded.last_error",
        (accession, attempts, utc_text(now), utc_text(due), error[:500]))
    connection.execute("UPDATE sec_filing SET header_error = ?, updated_at_utc = ? WHERE accession = ?",
                       (error[:500], utc_text(now), accession))
    return due


def due_headers(connection, now: datetime, limit: int) -> list[sqlite3.Row]:
    """Pending filings whose header is due: never attempted, or retry time passed."""
    return connection.execute(
        "SELECT f.accession, f.form, (SELECT MIN(p.cik) FROM sec_filing_party p WHERE p.accession = f.accession) AS cik "
        "FROM sec_filing f LEFT JOIN header_retry r ON r.accession = f.accession "
        "WHERE f.status = 'pending_header' AND (r.accession IS NULL OR r.next_attempt_at_utc <= ?) "
        "ORDER BY r.accession IS NOT NULL, f.created_at_utc, f.accession LIMIT ?",
        (utc_text(now), limit)).fetchall()


def start_run(connection, run_id: str, collector: str, now: datetime) -> None:
    connection.execute("INSERT INTO collector_run (run_id, collector, started_at_utc, status) VALUES (?, ?, ?, 'running')",
                       (run_id, collector, utc_text(now)))
    connection.commit()


def finish_run(connection, run_id: str, now: datetime, status: str, *, requests: int = 0, new_rows: int = 0,
               error: str | None = None, versions: list[str] | None = None, window: tuple[str, str] | None = None,
               completed_window: bool = False) -> None:
    connection.execute(
        "UPDATE collector_run SET finished_at_utc = ?, status = ?, requests = ?, new_rows = ?, error = ?, "
        "capture_versions_json = ?, window_start_et = ?, window_end_et = ?, completed_window = ? WHERE run_id = ?",
        (utc_text(now), status, requests, new_rows, (error or None) and error[:1000],
         json.dumps((versions or [])[-500:]), window[0] if window else None, window[1] if window else None,
         int(completed_window), run_id))
    connection.commit()
