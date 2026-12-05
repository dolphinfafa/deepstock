"""Turn SEC observations and headers into immutable point-in-time 8-K events.

No prices, signals or orders are produced here. An event records when a filing
became public, when Deepstock first discovered it (any channel, immutable),
when the details needed to classify it (header form, items, acceptance time)
first became available, and which XNYS decision session it would belong to
under the frozen 09:00 ET cutoff.

Atomicity: completing a filing and inserting its events happen in one SQLite
transaction. ``recover_missing_events`` additionally derives any missing event
rows for complete filings (for example after a crash under older code) without
changing discovery or details timestamps and without duplicating rows.
Functions that take part in a caller's transaction do not commit.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime, timezone

from deepstock.data.disclosure_store import (
    ensure_filing, first_observation, observe, parse_utc, record_party, utc_text,
)
from deepstock.data.sec_edgar import SecResponse

from . import sessions
from .taxonomy import classify_items, trigger_items

EVENT_FORMS = {"8-K", "8-K/A"}
CLUSTER_WINDOW_DAYS = 3


def ingest_feed(connection: sqlite3.Connection, parsed: dict, response: SecResponse) -> list[str]:
    """Record feed sightings. Returns accessions that were new to the store."""
    new = []
    for entry in parsed["entries"]:
        if ensure_filing(connection, entry["accession"], entry["form"], response.observed_at):
            new.append(entry["accession"])
        record_party(connection, entry["accession"], entry["cik"], entry["company"], "filer", "feed")
        observe(connection, "feed", entry["accession"], response.observed_at, response.capture_version)
    return new


def ingest_daily_index(connection: sqlite3.Connection, parsed: dict, response: SecResponse) -> dict:
    """Reconcile 8-K family rows of a daily form index against the store."""
    accessions: dict[str, dict] = {}
    for row in parsed["rows"]:
        if not sessions.is_8k_family(row["form"]):
            continue
        accessions.setdefault(row["accession"], row)
        record_party(connection, row["accession"], row["cik"], row["company"], "filer", "daily_index")
    new = missing_from_feed = 0
    for accession, row in accessions.items():
        new += ensure_filing(connection, accession, row["form"], response.observed_at)
        observe(connection, "daily_index", accession, response.observed_at, response.capture_version)
        seen = connection.execute("SELECT 1 FROM sec_observation WHERE channel = 'feed' AND accession = ?",
                                  (accession,)).fetchone()
        missing_from_feed += seen is None
    return {"eight_k_accessions": len(accessions), "new_accessions": new, "missing_from_feed": missing_from_feed}


def apply_header(connection: sqlite3.Connection, accession: str, parsed: dict, response: SecResponse,
                 now: datetime) -> str:
    """Store a parsed header and assign events in one transaction. Returns filing status.

    ``details_available_at`` is the read time of the first header response
    that parsed completely; it is set once and never overwritten.
    """
    try:
        status = _apply_header(connection, accession, parsed, response, now)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return status


def _apply_header(connection, accession, parsed, response, now) -> str:
    observe(connection, "header", accession, response.observed_at, response.capture_version)
    status = parsed["status"]
    acceptance_utc = public_utc = None
    if status == "complete":
        try:
            acceptance_utc = sessions.parse_acceptance(parsed["acceptance_raw"])
            public_utc = sessions.sec_public_at(acceptance_utc, parsed["form"])
        except ValueError:
            status = "unparsed"
            parsed = {**parsed, "reasons": [*parsed["reasons"], "invalid ACCEPTANCE-DATETIME"]}
    for party in parsed["parties"]:
        record_party(connection, accession, party["cik"], party.get("name"), party["role"], "header")
    details_at = utc_text(response.observed_at) if status == "complete" else None
    connection.execute(
        "UPDATE sec_filing SET form = COALESCE(?, form), is_amendment = ?, filed_date = ?, period_of_report = ?, "
        "acceptance_raw = ?, acceptance_at_utc = ?, sec_public_at_utc = ?, items_json = ?, event_type = ?, "
        "header_capture_version = ?, header_error = ?, status = ?, "
        "details_available_at_utc = COALESCE(details_available_at_utc, ?), updated_at_utc = ? WHERE accession = ?",
        (parsed["form"], int(parsed["is_amendment"]), parsed["filed_date"], parsed["period_of_report"],
         parsed["acceptance_raw"], acceptance_utc and utc_text(acceptance_utc), public_utc and utc_text(public_utc),
         json.dumps(parsed["items"]), classify_items(parsed["items"]), response.capture_version,
         "; ".join(parsed["reasons"]) or None, status, details_at, utc_text(now), accession))
    if status != "pending_header":
        connection.execute("DELETE FROM header_retry WHERE accession = ?", (accession,))
    if status == "complete":
        _assign_events(connection, accession, now)
    return status


def _filer_ciks(connection, accession: str) -> list[int]:
    rows = connection.execute(
        "SELECT cik FROM sec_filing_party WHERE accession = ? AND role = 'filer' ORDER BY cik", (accession,)).fetchall()
    return [row["cik"] for row in rows]


def _link_amendment(connection, filing, cik: int) -> tuple[str | None, str]:
    """Find the single original 8-K for CIK with overlapping item and same period."""
    items = set(json.loads(filing["items_json"] or "[]"))
    if not filing["period_of_report"]:
        return None, "no_period_of_report"
    candidates = []
    for row in connection.execute(
            "SELECT f.accession, f.items_json FROM sec_filing f JOIN sec_filing_party p ON p.accession = f.accession "
            "WHERE p.cik = ? AND p.role = 'filer' AND f.is_amendment = 0 AND f.status = 'complete' "
            "AND f.period_of_report = ? AND f.accession != ? AND f.acceptance_at_utc <= ?",
            (cik, filing["period_of_report"], filing["accession"], filing["acceptance_at_utc"])):
        if items & set(json.loads(row["items_json"] or "[]")) - {"7.01", "9.01"}:
            candidates.append(row["accession"])
    if len(candidates) == 1:
        return candidates[0], "cik_item_period"
    return None, "ambiguous_original" if candidates else "original_not_found"


def _cluster_first(connection, cik: int, event_type: str, public_at: datetime) -> bool:
    """True unless a cluster for CIK + type started within the prior 3 EDGAR business days.

    Windows are anchored at the cluster's first filing, so a chain of filings
    two days apart does not extend one cluster indefinitely.
    """
    public_day = public_at.astimezone(sessions.NEW_YORK).date()
    for row in connection.execute(
            "SELECT sec_public_at_utc FROM sec_event WHERE cik = ? AND event_type = ? AND bucket != 'amendment_only' "
            "AND cluster_first = 1 AND sec_public_at_utc < ?", (cik, event_type, utc_text(public_at))):
        prior_day = parse_utc(row["sec_public_at_utc"]).astimezone(sessions.NEW_YORK).date()
        if sessions.edgar_business_days_between(prior_day, public_day) <= CLUSTER_WINDOW_DAYS:
            return False
    return True


def assign_events(connection: sqlite3.Connection, accession: str, now: datetime) -> int:
    """Insert immutable event rows for each filer CIK of a complete 8-K (own transaction)."""
    try:
        inserted = _assign_events(connection, accession, now)
        connection.commit()
    except BaseException:
        connection.rollback()
        raise
    return inserted


def _insert_event(connection, values: tuple) -> None:
    connection.execute(
        "INSERT INTO sec_event (accession, cik, event_type, items, sec_public_at_utc, first_observed_at_utc, "
        "first_channel, details_available_at_utc, availability_at_utc, session_date, public_session_date, timing, "
        "bucket, cluster_first, assigned_at_utc) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", values)


def _assign_events(connection: sqlite3.Connection, accession: str, now: datetime) -> int:
    filing = connection.execute("SELECT * FROM sec_filing WHERE accession = ?", (accession,)).fetchone()
    if filing is None or filing["status"] != "complete" or (filing["form"] or "").upper() not in EVENT_FORMS:
        return 0
    event_type = filing["event_type"]
    if not event_type or not filing["details_available_at_utc"]:
        return 0
    observation = first_observation(connection, accession)
    if observation is None:
        return 0
    discovered, channel = observation
    details_at = parse_utc(filing["details_available_at_utc"])
    public_at = parse_utc(filing["sec_public_at_utc"])
    available = max(public_at, discovered, details_at)
    session, _, timing = sessions.assign_session(available)
    public_session, _, _ = sessions.assign_session(public_at)
    items = ",".join(trigger_items(json.loads(filing["items_json"])) or [])
    inserted = 0
    for cik in _filer_ciks(connection, accession):
        if connection.execute("SELECT 1 FROM sec_event WHERE accession = ? AND cik = ?", (accession, cik)).fetchone():
            continue
        cluster_first = False
        if filing["is_amendment"]:
            original, rule = _link_amendment(connection, filing, cik)
            connection.execute(
                "INSERT OR IGNORE INTO sec_amendment_link (accession, cik, original_accession, rule, linked_at_utc) "
                "VALUES (?, ?, ?, ?, ?)", (accession, cik, original, rule, utc_text(now)))
            linked = connection.execute(
                "SELECT original_accession FROM sec_amendment_link WHERE accession = ? AND cik = ?",
                (accession, cik)).fetchone()[0]
            if linked is not None:
                continue
            bucket = "amendment_only"
        elif channel == "daily_index":
            bucket = "recovered_late"
        elif public_session != session:
            bucket = "late_observed"
        else:
            bucket = timing
        if not filing["is_amendment"]:
            cluster_first = _cluster_first(connection, cik, event_type, public_at)
        _insert_event(connection, (
            accession, cik, event_type, items, utc_text(public_at), utc_text(discovered), channel,
            utc_text(details_at), utc_text(available), session.isoformat(), public_session.isoformat(), timing,
            bucket, int(cluster_first), utc_text(now)))
        inserted += 1
    return inserted


def recover_missing_events(connection: sqlite3.Connection, now: datetime) -> int:
    """Derive missing event rows for complete filings. Idempotent; returns rows inserted.

    A filer CIK is missing when it has neither an event nor an amendment link.
    Discovery and details timestamps come from stored rows and are not changed.
    """
    rows = connection.execute(
        "SELECT DISTINCT f.accession FROM sec_filing f JOIN sec_filing_party p ON p.accession = f.accession "
        "AND p.role = 'filer' WHERE f.status = 'complete' AND f.event_type IS NOT NULL "
        "AND UPPER(f.form) IN ('8-K', '8-K/A') "
        "AND NOT EXISTS (SELECT 1 FROM sec_event e WHERE e.accession = f.accession AND e.cik = p.cik) "
        "AND NOT EXISTS (SELECT 1 FROM sec_amendment_link l WHERE l.accession = f.accession AND l.cik = p.cik "
        "AND l.original_accession IS NOT NULL) "
        "ORDER BY f.sec_public_at_utc, f.accession").fetchall()
    return sum(assign_events(connection, row["accession"], now) for row in rows)


def session_of(value: datetime) -> date:
    return sessions.assign_session(value.astimezone(timezone.utc))[0]
