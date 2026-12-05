"""SEC 8-K collection cycles: feed poll, header fetches and daily-index reconciliation."""
from __future__ import annotations

import uuid
from datetime import date, datetime, time, timezone
from typing import Callable
from xml.etree.ElementTree import ParseError

from deepstock.data.disclosure_store import (
    due_headers, finish_run, schedule_retry, start_run, utc_text,
)
from deepstock.data.sec_edgar import (
    SecClient, SecGateClosed, SecRequestFailed, StructureError, UnsafeXml, parse_current_feed, parse_daily_form_index,
    parse_filing_header,
)

from . import sessions
from .events import apply_header, ingest_daily_index, ingest_feed, recover_missing_events

SEC_WINDOW = (time(5, 55), time(22, 5))
MAX_HEADERS_PER_CYCLE = 120


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def in_sec_window(now: datetime) -> bool:
    local = now.astimezone(sessions.NEW_YORK)
    return sessions.is_edgar_business_day(local.date()) and SEC_WINDOW[0] <= local.time() <= SEC_WINDOW[1]


class _Run:
    def __init__(self, connection, collector: str, now: Callable[[], datetime]):
        self.connection, self.now = connection, now
        self.run_id = uuid.uuid4().hex
        self.versions: list[str] = []
        self.new_rows = 0
        self.errors: list[str] = []
        start_run(connection, self.run_id, collector, now())


def _fetch_headers(client: SecClient, connection, run: _Run, now: Callable[[], datetime], limit: int) -> dict:
    counts = {"attempted": 0, "complete": 0, "unparsed": 0, "retry_scheduled": 0, "missing_cik": 0}
    for row in due_headers(connection, now(), limit):
        if row["cik"] is None:
            counts["missing_cik"] += 1
            schedule_retry(connection, row["accession"], now(), "No filer CIK known for header URL")
            connection.commit()
            continue
        counts["attempted"] += 1
        try:
            response = client.filing_header(row["cik"], row["accession"])
        except SecRequestFailed as error:
            if error.capture_version:
                run.versions.append(error.capture_version)
            schedule_retry(connection, row["accession"], now(), str(error))
            connection.commit()
            counts["retry_scheduled"] += 1
            continue
        run.versions.append(response.capture_version)
        if response.http_status != 200:
            schedule_retry(connection, row["accession"], now(), f"HTTP {response.http_status}")
            connection.commit()
            counts["retry_scheduled"] += 1
            continue
        status = apply_header(connection, row["accession"], parse_filing_header(response.body, row["accession"]),
                              response, now())
        counts[status] = counts.get(status, 0) + 1
    return counts


def blocked_summary(connection, collector: str, reason: str, now: Callable[[], datetime]) -> dict:
    run = _Run(connection, collector, now)
    finish_run(connection, run.run_id, now(), "blocked_not_enabled", error=reason)
    return {"collector": collector, "run_id": run.run_id, "status": "blocked_not_enabled", "reason": reason,
            "requests": 0}


def run_cycle(client: SecClient, connection, *, now: Callable[[], datetime] = _utcnow,
              max_headers: int = MAX_HEADERS_PER_CYCLE, run: _Run | None = None) -> dict:
    """One feed poll plus due header fetches. Records an sec_feed_poll row."""
    own_run = run is None
    enabled, reason = client.enabled()
    if not enabled:
        return blocked_summary(connection, "sec", reason, now)
    run = run or _Run(connection, "sec", now)
    recovered = recover_missing_events(connection, now())
    start_requests = client.requests
    feed = {"status": "ok", "entries": 0, "new_accessions": 0}
    try:
        response = client.current_feed()
    except SecRequestFailed as error:
        if error.capture_version:
            run.versions.append(error.capture_version)
        status = "timeout" if "Timeout" in str(error) else "http_error"
        connection.execute(
            "INSERT INTO sec_feed_poll (run_id, observed_at_utc, status, capture_version, error) VALUES (?, ?, ?, ?, ?)",
            (run.run_id, utc_text(error.observed_at or now()), status, error.capture_version, str(error)[:500]))
        connection.commit()
        feed = {"status": status, "error": str(error)[:200]}
        run.errors.append(str(error))
    else:
        run.versions.append(response.capture_version)
        poll = {"status": "ok", "entries": 0, "new": 0, "unparsed": 0, "error": None}
        try:
            # Sightings and the poll row commit together: a crash leaves neither.
            if response.http_status != 200:
                poll.update(status="http_error", error=f"HTTP {response.http_status}")
            else:
                try:
                    parsed = parse_current_feed(response.body)
                except StructureError as error:
                    poll.update(status="invalid_structure", error=str(error)[:500])
                except (UnsafeXml, ParseError) as error:
                    poll.update(status="parse_error", error=str(error)[:500])
                else:
                    new = ingest_feed(connection, parsed, response)
                    poll.update(entries=len(parsed["entries"]), new=len(new), unparsed=parsed["unparsed"])
                    if parsed["unparsed"]:
                        poll.update(status="parse_error", error=f"{parsed['unparsed']} unparsed entries")
            connection.execute(
                "INSERT INTO sec_feed_poll (run_id, observed_at_utc, http_status, status, entries, new_accessions, "
                "unparsed_entries, capture_version, error) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (run.run_id, utc_text(response.observed_at), response.http_status, poll["status"], poll["entries"],
                 poll["new"], poll["unparsed"], response.capture_version, poll["error"]))
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        run.new_rows += poll["new"]
        feed = {"status": poll["status"], "entries": poll["entries"], "new_accessions": poll["new"]}
        if poll["error"]:
            run.errors.append(poll["error"])
    headers = _fetch_headers(client, connection, run, now, max_headers)
    summary = {"collector": "sec", "run_id": run.run_id, "feed": feed, "headers": headers,
               "recovered_events": recovered, "requests": client.requests - start_requests}
    if own_run:
        status = "ok" if not run.errors else ("partial" if feed.get("status") in ("ok", "parse_error") else "error")
        finish_run(connection, run.run_id, now(), status, requests=summary["requests"], new_rows=run.new_rows,
                   error="; ".join(run.errors)[:1000] or None, versions=run.versions)
        summary["status"] = status
    return summary


def run_loop(client: SecClient, connection, *, until_et: time, now: Callable[[], datetime] = _utcnow,
             sleep: Callable[[float], None], interval: float = 60.0, max_cycles: int | None = None) -> dict:
    """Poll every ``interval`` seconds inside the EDGAR window until ``until_et``."""
    enabled, reason = client.enabled()
    if not enabled:
        return blocked_summary(connection, "sec", reason, now)
    started = now()
    local_day = started.astimezone(sessions.NEW_YORK).date()
    if not in_sec_window(started):
        return {"collector": "sec", "status": "outside_window", "requests": 0,
                "edgar_business_day": sessions.is_edgar_business_day(local_day)}
    run = _Run(connection, "sec", now)
    cycles, requests, errors = 0, 0, 0
    end = datetime.combine(local_day, min(until_et, SEC_WINDOW[1]), sessions.NEW_YORK)
    while True:
        tick = now()
        if tick > end or not in_sec_window(tick):
            break
        summary = run_cycle(client, connection, now=now, run=run)
        cycles += 1
        requests += summary["requests"]
        errors += summary["feed"].get("status") != "ok"
        if max_cycles is not None and cycles >= max_cycles:
            break
        sleep(max(0.0, interval - (now() - tick).total_seconds()))
    finished = now()
    reached = finished >= end or finished.astimezone(sessions.NEW_YORK).time() >= SEC_WINDOW[1]
    status = "ok" if not run.errors else "partial"
    finish_run(connection, run.run_id, finished, status, requests=requests, new_rows=run.new_rows,
               error="; ".join(run.errors[-20:])[:1000] or None, versions=run.versions,
               window=(started.astimezone(sessions.NEW_YORK).isoformat(), finished.astimezone(sessions.NEW_YORK).isoformat()),
               completed_window=reached)
    return {"collector": "sec", "run_id": run.run_id, "status": status, "cycles": cycles, "requests": requests,
            "feed_errors": errors, "new_accessions": run.new_rows, "completed_window": reached}


def reconcile_daily_index(client: SecClient, connection, day: date, *, now: Callable[[], datetime] = _utcnow,
                          max_headers: int = 500) -> dict:
    enabled, reason = client.enabled()
    if not enabled:
        return blocked_summary(connection, "sec_daily_index", reason, now)
    run = _Run(connection, "sec_daily_index", now)
    recovered = recover_missing_events(connection, now())
    start_requests = client.requests
    result = {"index_date": day.isoformat(), "status": "ok", "rows": 0, "eight_k_accessions": 0,
              "new_accessions": 0, "missing_from_feed": 0, "unparsed_lines": 0}
    observed = http_status = version = error = None
    try:
        response = client.daily_form_index(day)
    except SecRequestFailed as failure:
        response = None
        result["status"], error, version, observed = "error", str(failure), failure.capture_version, failure.observed_at
    if version:
        run.versions.append(version)
    try:
        # Daily-index sightings and the reconciliation row commit together.
        if response is not None:
            observed, http_status, version = response.observed_at, response.http_status, response.capture_version
            run.versions.append(version)
            if response.http_status == 404:
                result["status"], error = "not_found", "HTTP 404"
            elif response.http_status != 200:
                result["status"], error = "error", f"HTTP {response.http_status}"
            else:
                parsed = parse_daily_form_index(response.body)
                if not parsed["separator_found"] or not parsed["header_found"]:
                    result["status"], error = "invalid_structure", "Daily index layout not recognised"
                else:
                    result.update(ingest_daily_index(connection, parsed, response))
                    result["rows"], result["unparsed_lines"] = len(parsed["rows"]), parsed["unparsed"]
                    if parsed["unparsed"]:
                        result["status"], error = "partial", f"{parsed['unparsed']} unparsed lines"
        connection.execute(
            "INSERT INTO sec_daily_index_run (index_date, run_id, observed_at_utc, http_status, status, rows, "
            "eight_k_accessions, new_accessions, missing_from_feed, unparsed_lines, capture_version, error) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (day.isoformat(), run.run_id, observed and utc_text(observed), http_status, result["status"],
             result["rows"], result["eight_k_accessions"], result["new_accessions"], result["missing_from_feed"],
             result["unparsed_lines"], version, error))
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    result["headers"] = _fetch_headers(client, connection, run, now, max_headers)
    result["requests"] = client.requests - start_requests
    run_status = {"ok": "ok", "partial": "partial"}.get(result["status"], "error")
    finish_run(connection, run.run_id, now(), run_status, requests=result["requests"],
               new_rows=result["new_accessions"], error=error, versions=run.versions)
    result.update(collector="sec_daily_index", run_id=run.run_id, recovered_events=recovered)
    return result


def status_summary(connection) -> dict:
    def count(sql, *args):
        return connection.execute(sql, args).fetchone()[0]
    return {
        "filings": {row["status"]: row["n"] for row in connection.execute(
            "SELECT status, COUNT(*) AS n FROM sec_filing GROUP BY status")},
        "events": {row["bucket"]: row["n"] for row in connection.execute(
            "SELECT bucket, COUNT(*) AS n FROM sec_event GROUP BY bucket")},
        "header_retries_pending": count("SELECT COUNT(*) FROM header_retry"),
        "feed_polls": count("SELECT COUNT(*) FROM sec_feed_poll"),
        "last_feed_poll": count("SELECT MAX(observed_at_utc) FROM sec_feed_poll"),
        "daily_index_dates": count("SELECT COUNT(DISTINCT index_date) FROM sec_daily_index_run WHERE status IN ('ok', 'partial')"),
        "last_run": dict(connection.execute(
            "SELECT run_id, collector, started_at_utc, finished_at_utc, status FROM collector_run "
            "ORDER BY started_at_utc DESC LIMIT 1").fetchone() or {}),
    }


__all__ = ["SecGateClosed", "in_sec_window", "reconcile_daily_index", "run_cycle", "run_loop", "status_summary"]
