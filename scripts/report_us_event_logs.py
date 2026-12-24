"""Per-session report of SEC 8-K event logs and Nasdaq halt logs (milestone 1).

Reports observations only: no prices, signals or orders. A session is complete
when the SEC feed and the Nasdaq halt feed both reach the provisional verified
coverage threshold for that New York date and the SEC daily-index
reconciliation for that date succeeded. Dates that are XNYS sessions but not
EDGAR business days (for example Columbus Day) need no SEC coverage.

    python -m scripts.report_us_event_logs --from 2026-12-07 --to 2026-12-18
"""
from __future__ import annotations

import argparse
from contextlib import closing
import json
import sqlite3
import sys
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from deepstock.data import nasdaq_halts as halts
from deepstock.data.disclosure_store import DEFAULT_ROOT
from deepstock.strategies.us.sec_events import sessions

COVERAGE_THRESHOLD = 0.95
TARGET_SESSIONS = 10
SEC_COVERAGE_WINDOW = (time(6, 0), time(22, 0))
MAX_GAPS = 20


def _percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return round(ordered[low] + (ordered[high] - ordered[low]) * (position - low), 3)


def _grouped(connection, sql: str, args) -> dict:
    return {row[0]: row[1] for row in connection.execute(sql, args)}


def _utc(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="microseconds")


def _et_day_bounds(day: date) -> tuple[str, str]:
    start = datetime.combine(day, time(0), sessions.NEW_YORK)
    return _utc(start), _utc(start + timedelta(days=1))


def sec_section(connection: sqlite3.Connection, session: date) -> dict:
    key = session.isoformat()
    prior = sessions.previous_session(session)
    window = (_utc(sessions.decision_cutoff(prior)), _utc(sessions.decision_cutoff(session)))
    rows = connection.execute(
        "SELECT e.first_observed_at_utc, e.details_available_at_utc, f.acceptance_at_utc FROM sec_event e "
        "JOIN sec_filing f ON f.accession = e.accession WHERE e.session_date = ? AND e.first_channel = 'feed'",
        (key,)).fetchall()
    lags = [(datetime.fromisoformat(r[0]) - datetime.fromisoformat(r[2])).total_seconds() for r in rows]
    details_lags = [(datetime.fromisoformat(r[1]) - datetime.fromisoformat(r[0])).total_seconds() for r in rows]
    discovered = (
        "SELECT f.status, COUNT(*) FROM sec_filing f JOIN "
        "(SELECT accession, MIN(first_observed_at_utc) AS first_seen FROM sec_observation "
        "WHERE channel != 'header' GROUP BY accession) AS o ON o.accession = f.accession "
        "WHERE o.first_seen > ? AND o.first_seen <= ? GROUP BY f.status")
    statuses = _grouped(connection, discovered, window)
    edgar_day = sessions.is_edgar_business_day(session)
    result = {
        "edgar_business_day": edgar_day,
        "events": connection.execute("SELECT COUNT(*) FROM sec_event WHERE session_date = ?", (key,)).fetchone()[0],
        "events_by_type": _grouped(connection, "SELECT event_type, COUNT(*) FROM sec_event WHERE session_date = ? GROUP BY event_type", (key,)),
        "events_by_bucket": _grouped(connection, "SELECT bucket, COUNT(*) FROM sec_event WHERE session_date = ? GROUP BY bucket", (key,)),
        "events_by_channel": _grouped(connection, "SELECT first_channel, COUNT(*) FROM sec_event WHERE session_date = ? GROUP BY first_channel", (key,)),
        "cluster_first": connection.execute("SELECT COUNT(*) FROM sec_event WHERE session_date = ? AND cluster_first = 1", (key,)).fetchone()[0],
        "late_observed": connection.execute("SELECT COUNT(*) FROM sec_event WHERE session_date = ? AND bucket = 'late_observed'", (key,)).fetchone()[0],
        "recovered_late": connection.execute("SELECT COUNT(*) FROM sec_event WHERE session_date = ? AND bucket = 'recovered_late'", (key,)).fetchone()[0],
        "discovery_minus_acceptance_seconds": {"count": len(lags), "p50": _percentile(lags, 0.5), "p95": _percentile(lags, 0.95)},
        "details_minus_discovery_seconds": {"count": len(details_lags), "p50": _percentile(details_lags, 0.5),
                                            "p95": _percentile(details_lags, 0.95)},
        "headers_pending": statuses.get("pending_header", 0),
        "headers_unparsed": statuses.get("unparsed", 0),
    }
    if edgar_day:
        cov = halts.coverage(connection, session, SEC_COVERAGE_WINDOW, table="sec_feed_poll")
        start, end = _et_day_bounds(session)
        result["feed_polls"] = _grouped(connection, "SELECT status, COUNT(*) FROM sec_feed_poll WHERE observed_at_utc >= ? AND observed_at_utc < ? GROUP BY status", (start, end))
        result["feed_coverage"] = round(cov["coverage"], 4)
        result["feed_gaps"] = cov["gaps"][:MAX_GAPS]
        result["feed_gap_count"] = len(cov["gaps"])
        statuses = [row[0] for row in connection.execute(
            "SELECT status FROM sec_daily_index_run WHERE index_date = ? ORDER BY observed_at_utc", (key,))]
        result["daily_index_reconciliation"] = "ok" if "ok" in statuses else (statuses[-1] if statuses else "missing")
        recon = connection.execute(
            "SELECT eight_k_accessions, new_accessions, missing_from_feed FROM sec_daily_index_run "
            "WHERE index_date = ? AND status = 'ok' ORDER BY observed_at_utc DESC LIMIT 1", (key,)).fetchone()
        if recon:
            result["daily_index"] = dict(recon)
    else:
        result["feed_coverage"] = None
        result["daily_index_reconciliation"] = "not_required"
    return result


def halt_section(connection: sqlite3.Connection, session: date) -> dict:
    start, end = _et_day_bounds(session)
    source_day = session.strftime("%m/%d/%Y")
    cov = halts.coverage(connection, session)
    halts_count = connection.execute("SELECT COUNT(*) FROM halt_record WHERE halt_date_source = ?", (source_day,)).fetchone()[0]
    if halts_count:
        claim = "halts_observed"
    elif cov["verified_minutes"] == cov["minutes"]:
        claim = "verified_absence"
    elif cov["verified_minutes"]:
        claim = "no_halts_in_verified_minutes_with_missing_coverage"
    else:
        claim = "missing_coverage"
    return {
        "halts": halts_count,
        "resumptions_first_observed": connection.execute(
            "SELECT COUNT(*) FROM halt_resumption WHERE first_observed_at_utc >= ? AND first_observed_at_utc < ?",
            (start, end)).fetchone()[0],
        "polls": _grouped(connection, "SELECT status, COUNT(*) FROM halt_poll WHERE observed_at_utc >= ? AND observed_at_utc < ? GROUP BY status", (start, end)),
        "verified_minutes": cov["verified_minutes"],
        "window_minutes": cov["minutes"],
        "coverage": round(cov["coverage"], 4),
        "gaps": cov["gaps"][:MAX_GAPS],
        "gap_count": len(cov["gaps"]),
        "absence_claim": claim,
    }


def collector_errors(connections: list[sqlite3.Connection], session: date) -> list[dict]:
    start, end = _et_day_bounds(session)
    rows = []
    for connection in connections:
        rows += [dict(row) for row in connection.execute(
            "SELECT collector, run_id, status, error FROM collector_run WHERE started_at_utc >= ? AND started_at_utc < ? "
            "AND status IN ('error', 'partial', 'blocked_not_enabled')", (start, end))]
    return rows[:MAX_GAPS]


def _read_only(path: Path) -> sqlite3.Connection:
    """A missing collector must fail closed. Never initialize or migrate the pilot."""
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only = ON")
    db.execute("BEGIN")
    return db


def build_report(root: Path, start: date, end: date, today: date, threshold: float = COVERAGE_THRESHOLD) -> dict:
    with (closing(_read_only(Path(root) / "events.sqlite3")) as sec,
          closing(_read_only(Path(root) / "halts.sqlite3")) as halt):
        days, streak, best = [], 0, 0
        for session in sessions.sessions_between(start, end):
            entry = {"session": session.isoformat(), "sec": sec_section(sec, session), "halts": halt_section(halt, session),
                     "collector_errors": collector_errors([sec, halt], session)}
            reasons = []
            if session >= today:
                entry["status"] = "in_progress"
            else:
                if entry["halts"]["coverage"] < threshold:
                    reasons.append("nasdaq_coverage_below_threshold")
                if entry["sec"]["edgar_business_day"]:
                    if (entry["sec"]["feed_coverage"] or 0) < threshold:
                        reasons.append("sec_feed_coverage_below_threshold")
                    if entry["sec"]["daily_index_reconciliation"] != "ok":
                        reasons.append("daily_index_reconciliation_not_done")
                entry["status"] = "incomplete" if reasons else "complete"
                streak = streak + 1 if not reasons else 0
                best = max(best, streak)
            entry["incomplete_reasons"] = reasons
            days.append(entry)
        return {
            "report": "us_event_logs_m1",
            "from": start.isoformat(), "to": end.isoformat(), "as_of_et_date": today.isoformat(),
            "coverage_threshold": threshold, "coverage_threshold_provisional": True,
            "target_consecutive_complete_sessions": TARGET_SESSIONS,
            "consecutive_complete_sessions": streak,
            "longest_complete_streak": best,
            "target_met": streak >= TARGET_SESSIONS,
            "sessions": days,
        }


def main(argv=None, *, now=None) -> int:
    now = now or (lambda: datetime.now(timezone.utc))
    today = now().astimezone(sessions.NEW_YORK).date()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--from", dest="start", type=date.fromisoformat, default=today - timedelta(days=30))
    parser.add_argument("--to", dest="end", type=date.fromisoformat, default=today)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    args = parser.parse_args(argv)
    print(json.dumps(build_report(args.root, args.start, args.end, today), sort_keys=True, default=str), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
