"""Historical 8-K events from the EDGAR archive under policy ``us_sec_event_history_v1``.

Owner decision 2026-12-08: the historical study may use EDGAR archive data
with a conservative publication lag and strict point-in-time controls. The
live pilot's retained-capture rule is unchanged; this module never writes to
the live pilot database and only reads it for lag calibration and checks.

Rules:

* Acceptance time is immutable. The submissions JSON is a later snapshot, so
  its acceptance encoding and item lists must first be calibrated against
  filing headers (``calibrate_acceptance``); unknown encodings are refused.
* ``hist_available_at = max(sec_public_at, acceptance + lag)``. The decision
  session, 17:30 ET rule and timing come from ``sessions`` exactly as live.
* Amendments never trigger. Unknown item numbers make a filing ``unparsed``.
* Clusters (CIK + event type, 3 EDGAR business days, anchored at the first
  filing) use the same definition as the live pilot.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import json
import math
import re
import sqlite3

import pandas as pd

from deepstock.data.disclosure_store import first_observation, parse_utc
from deepstock.data.sec_edgar import ACCESSION, ITEM_TITLES
from deepstock.strategies.us.sec_events import sessions
from deepstock.strategies.us.sec_events.taxonomy import classify_items, trigger_items

SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SUBMISSIONS_PAGE_URL = "https://data.sec.gov/submissions/{name}"
SUBMISSIONS_PAGE = re.compile(r"CIK\d{10}-submissions-\d{3}\.json")
EVENT_FORMS = ("8-K", "8-K/A")
TEXT_FORMS = ("10-K", "10-K/A", "10-Q", "10-Q/A")
# Exchange delisting notices (Form 25-NSE by the exchange, Form 25 by the issuer)
# and deregistration (Form 15) used as dated delisting records in the crosswalk.
DELISTING_FORMS = ("25-NSE", "25", "15-12B", "15-12G", "15-15D")
ACCEPTANCE_MODES = ("utc", "eastern_labelled_utc")
MIN_LAG_MINUTES = 30
MIN_LIVE_SESSIONS = 10
CLUSTER_WINDOW_DAYS = 3


def submissions_url(cik: int) -> str:
    return SUBMISSIONS_URL.format(cik=int(cik))


def submissions_page_url(name: str) -> str:
    if not SUBMISSIONS_PAGE.fullmatch(name):
        raise ValueError(f"Unexpected submissions page name {name!r}")
    return SUBMISSIONS_PAGE_URL.format(name=name)


def parse_submission_columns(columns: dict, cik: int, forms=EVENT_FORMS + TEXT_FORMS) -> list[dict]:
    """Rows from the column-array layout used by ``filings.recent`` and the extra pages."""
    required = ("accessionNumber", "filingDate", "acceptanceDateTime", "form", "items")
    missing = [k for k in required if k not in columns]
    if missing:
        raise ValueError(f"Submissions columns lack {missing}")
    lengths = {len(columns[k]) for k in required}
    if len(lengths) != 1:
        raise ValueError("Submissions columns have unequal lengths")
    rows = []
    total = lengths.pop()
    for i in range(total):
        form = str(columns["form"][i] or "").strip()
        if form.upper() not in forms:
            continue
        accession = str(columns["accessionNumber"][i])
        if not ACCESSION.fullmatch(accession):
            raise ValueError(f"Invalid accession {accession!r}")
        rows.append({
            "cik": int(cik), "accession": accession, "form": form.upper(),
            "filing_date": columns["filingDate"][i],
            "report_date": (columns.get("reportDate") or [None] * (i + 1))[i] or None,
            "acceptance_bulk": columns["acceptanceDateTime"][i],
            "items_raw": columns["items"][i] or "",
            "primary_document": (columns.get("primaryDocument") or [None] * (i + 1))[i] or None,
        })
    return rows


def delisting_filings(columns: dict) -> list[dict]:
    """Dated delisting and deregistration filings (all forms are in the same column arrays)."""
    forms, dates = columns.get("form") or [], columns.get("filingDate") or []
    if len(forms) != len(dates):
        raise ValueError("Submissions columns have unequal lengths")
    return [{"form": str(f).strip().upper(), "filing_date": d} for f, d in zip(forms, dates)
            if str(f or "").strip().upper() in DELISTING_FORMS and d]


def identity_filings(columns: dict) -> list[list[str]]:
    """Every filing as [form, filing_date, accession] (identity evidence for overrides only, never events)."""
    forms, dates, accessions = (columns.get(k) or [] for k in ("form", "filingDate", "accessionNumber"))
    if not (len(forms) == len(dates) == len(accessions)):
        raise ValueError("Submissions columns have unequal lengths")
    return [[str(f).strip().upper(), d, a] for f, d, a in zip(forms, dates, accessions) if f and d]


def column_count(columns: dict) -> int:
    """Number of filings in a column-array block, all forms included (for page completeness)."""
    return len(columns.get("accessionNumber") or [])


def parse_submissions(document: dict) -> dict:
    """Company metadata, filing rows from ``recent`` and the names of extra pages."""
    cik = int(document["cik"])
    filings = document.get("filings") or {}
    return {
        "cik": cik,
        "name": document.get("name"),
        "tickers": list(document.get("tickers") or []),
        "exchanges": list(document.get("exchanges") or []),
        "sic": document.get("sic") or None,
        "former_names": list(document.get("formerNames") or []),
        "rows": parse_submission_columns(filings.get("recent") or {}, cik) if filings.get("recent") else [],
        "delisting_filings": delisting_filings(filings.get("recent") or {}),
        "identity_filings": identity_filings(filings.get("recent") or {}),
        "pages": [page["name"] for page in filings.get("files") or []],
        "page_counts": {page["name"]: int(page.get("filingCount", -1)) for page in filings.get("files") or []},
    }


def parse_items(raw: str) -> tuple[list[str], list[str]]:
    """Split ``'2.02,9.01'`` into known item numbers and unknown tokens."""
    known, unknown = [], []
    for token in [t.strip() for t in str(raw or "").split(",") if t.strip()]:
        (known if token in ITEM_TITLES else unknown).append(token)
    return known, unknown


def bulk_acceptance_to_utc(value: str, mode: str) -> datetime:
    """Interpret a submissions ``acceptanceDateTime`` under a calibrated encoding."""
    text = str(value or "").strip()
    match = re.fullmatch(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d+)?Z?", text)
    if not match:
        raise ValueError(f"Unrecognised acceptanceDateTime {value!r}")
    naive = datetime.strptime(match[1], "%Y-%m-%dT%H:%M:%S")
    if mode == "utc":
        return naive.replace(tzinfo=timezone.utc)
    if mode == "eastern_labelled_utc":
        return naive.replace(tzinfo=sessions.NEW_YORK).astimezone(timezone.utc)
    raise ValueError(f"Unknown acceptance mode {mode!r}")


def calibrate_acceptance(pairs: list[dict]) -> dict:
    """Choose the bulk acceptance encoding that matches header ACCEPTANCE-DATETIME exactly.

    ``pairs`` items: ``{accession, acceptance_bulk, acceptance_raw, items_bulk, items_header}``.
    The mode is accepted only if it matches 100% of pairs and the other mode
    does not; item lists must also match for every pair.
    """
    if not pairs:
        raise ValueError("Calibration needs header pairs")
    matches = {mode: 0 for mode in ACCEPTANCE_MODES}
    mismatches: dict[str, list[str]] = {mode: [] for mode in ACCEPTANCE_MODES}
    item_mismatches = []
    for pair in pairs:
        header = sessions.parse_acceptance(pair["acceptance_raw"])
        for mode in ACCEPTANCE_MODES:
            if bulk_acceptance_to_utc(pair["acceptance_bulk"], mode) == header:
                matches[mode] += 1
            else:
                mismatches[mode].append(pair["accession"])
        if sorted(pair["items_bulk"]) != sorted(pair["items_header"]):
            item_mismatches.append(pair["accession"])
    full = [mode for mode, n in matches.items() if n == len(pairs)]
    mode = full[0] if len(full) == 1 else None
    return {"pairs": len(pairs), "matches": matches, "mode": mode,
            "items_match_all": not item_mismatches, "item_mismatches": item_mismatches[:50],
            "acceptance_mismatches": {m: v[:50] for m, v in mismatches.items()},
            "accepted": bool(mode and not item_mismatches)}


def _cluster_flags(frame: pd.DataFrame) -> list[bool]:
    flags = []
    anchors: dict[tuple, object] = {}
    for record in frame.to_dict("records"):
        key = (record["cik"], record["event_type"])
        day = record["sec_public_at"].astimezone(sessions.NEW_YORK).date()
        anchor = anchors.get(key)
        if anchor is not None and sessions.edgar_business_days_between(anchor, day) <= CLUSTER_WINDOW_DAYS:
            flags.append(False)
        else:
            anchors[key] = day
            flags.append(True)
    return flags


def history_events(filings: pd.DataFrame, *, lag_minutes: int, acceptance_mode: str) -> tuple[pd.DataFrame, dict]:
    """Derive v1-taxonomy events from archive 8-K rows. Returns (events, audit)."""
    if lag_minutes < MIN_LAG_MINUTES:
        raise ValueError(f"Lag must be at least {MIN_LAG_MINUTES} minutes")
    if acceptance_mode not in ACCEPTANCE_MODES:
        raise ValueError("Calibrated acceptance mode required")
    audit = {"rows": int(len(filings)), "amendments": 0, "unparsed": 0, "non_event": 0, "events": 0,
             "duplicate_rows": 0, "before_calendar_start": 0, "lag_minutes": int(lag_minutes),
             "acceptance_mode": acceptance_mode}
    # Filings public before the first XNYS session's cutoff cannot be assigned a decision
    # session and prior session inside the study calendar; they precede the study scope
    # (index and membership start 2014-01-02, development 2015) and are counted, not dropped silently.
    calendar_floor = sessions.decision_cutoff(date.fromisoformat(sessions.CALENDAR_START))
    frame = filings[filings["form"].isin(EVENT_FORMS)].copy()
    before = len(frame)
    frame = frame.drop_duplicates(["accession", "cik"])
    audit["duplicate_rows"] = before - len(frame)
    records = []
    lag = timedelta(minutes=int(lag_minutes))
    for record in frame.to_dict("records"):
        if record["form"].endswith("/A"):
            audit["amendments"] += 1
            continue
        known, unknown = parse_items(record["items_raw"])
        if unknown or not known:
            audit["unparsed"] += 1
            continue
        event_type = classify_items(known)
        if event_type is None:
            audit["non_event"] += 1
            continue
        accepted = bulk_acceptance_to_utc(record["acceptance_bulk"], acceptance_mode)
        public = sessions.sec_public_at(accepted, record["form"])
        if public < calendar_floor:
            audit["before_calendar_start"] += 1
            continue
        available = max(public, accepted + lag)
        session, prior, timing = sessions.assign_session(available)
        public_session, _, _ = sessions.assign_session(public)
        records.append({
            "accession": record["accession"], "cik": int(record["cik"]), "form": record["form"],
            "event_type": event_type, "items": ",".join(trigger_items(known)), "all_items": ",".join(known),
            "acceptance_at": accepted, "sec_public_at": public, "hist_available_at": available,
            "session": pd.Timestamp(session), "prior_session": pd.Timestamp(prior),
            "public_session": pd.Timestamp(public_session), "timing": timing,
            "lag_moved_session": session != public_session,
            "decision_cutoff": sessions.decision_cutoff(session),
            "filing_date": record["filing_date"], "report_date": record.get("report_date"),
            "primary_document": record.get("primary_document"),
        })
    events = pd.DataFrame(records)
    if len(events):
        events = events.sort_values(["sec_public_at", "accession", "cik"]).reset_index(drop=True)
        events["cluster_first"] = _cluster_flags(events)
    audit["events"] = int(len(events))
    return events, audit


A4_AMENDMENT_ID = "A4"
A4_STOP_ABOVE_MINUTES = 120


def live_start(connection: sqlite3.Connection) -> datetime | None:
    """A4: the pilot evidence root's first successful live SEC feed poll."""
    row = connection.execute("SELECT MIN(observed_at_utc) FROM sec_feed_poll WHERE status = 'ok'").fetchone()
    return parse_utc(row[0]) if row and row[0] else None


def _first_observation(connection: sqlite3.Connection, accession: str):
    """``disclosure_store.first_observation`` on any connection (it needs ``sqlite3.Row``)."""
    factory = connection.row_factory
    connection.row_factory = sqlite3.Row
    try:
        return first_observation(connection, accession)
    finally:
        connection.row_factory = factory


def _delay_stats(delays: list[float], floor_minutes: int) -> dict:
    if not delays:
        return {"n": 0, "p50": None, "p95": None, "p99": None, "max": None, "lag_minutes": None}
    series = pd.Series(delays)
    p99 = float(series.quantile(0.99))
    return {"n": int(len(series)), "p50": float(series.quantile(0.5)), "p95": float(series.quantile(0.95)),
            "p99": p99, "max": float(series.max()), "lag_minutes": max(floor_minutes, int(math.ceil(p99)))}


def _by_channel(rows: list[dict], floor_minutes: int) -> dict:
    channels = sorted({r["channel"] for r in rows})
    return {c: _delay_stats([r["delay"] for r in rows if r["channel"] == c], floor_minutes) for c in channels}


def _replay_rows(connection, replay: list[dict], wanted: set[str], start: datetime) -> tuple[list[dict], dict]:
    """Delays of unparsed live headers that parse completely on replay (A4 lag ii).

    Discovery comes from ``first_observation`` exactly as for stored filings,
    never from the replay record; details is the retained capture time.
    """
    counts = {"records": len(replay), "not_complete": 0, "not_event": 0, "after_public_rule": 0,
              "no_observation": 0, "outside_complete_sessions": 0, "excluded_pre_start": 0}
    pre_start, rows = [], []
    for entry in replay:
        if entry.get("replay_status") != "complete":
            counts["not_complete"] += 1
            continue
        form = (entry.get("form") or "").upper()
        if form not in EVENT_FORMS or classify_items(entry.get("items") or []) is None:
            counts["not_event"] += 1
            continue
        accepted = sessions.parse_acceptance(entry["acceptance_raw"])
        public = sessions.sec_public_at(accepted, entry["form"])
        observation = _first_observation(connection, entry["accession"])
        if observation is None:
            counts["no_observation"] += 1
            continue
        discovered, channel = observation
        details = parse_utc(entry["captured_at_utc"])
        session, _, _ = sessions.assign_session(max(public, discovered, details))
        if session.isoformat() not in wanted:
            counts["outside_complete_sessions"] += 1
            continue
        if public != accepted:
            counts["after_public_rule"] += 1
            continue
        if accepted < start:
            pre_start.append(entry["accession"])
            continue
        rows.append({"accession": entry["accession"], "channel": channel,
                     "delay": (max(discovered, details) - accepted).total_seconds() / 60.0})
    counts["excluded_pre_start"] = len(pre_start)
    counts["excluded_pre_start_accessions"] = sorted(pre_start)
    return rows, counts


def lag_from_live(connection: sqlite3.Connection, complete_sessions, *, floor_minutes: int = MIN_LAG_MINUTES,
                  min_sessions: int = MIN_LIVE_SESSIONS, replay: list[dict] | None = None,
                  stop_minutes: int = A4_STOP_ABOVE_MINUTES) -> dict:
    """Calibrate the historical lag from live pilot delays on complete pilot sessions only (A1 + A4).

    ``complete_sessions`` are the sessions the pilot report marks ``complete``
    (feed coverage, halt coverage and daily-index reconciliation all met).
    Fewer than ``min_sessions`` of them means the lag is not calibrated and
    no historical event may be admitted. Uses complete 8-K filings accepted on
    an EDGAR business day at or before 17:30 ET whose decision session is
    complete, delay max(discovery, details) - acceptance with discovery from
    ``first_observation``. A4: filings accepted before the first successful
    live feed poll are start-up backfill, listed and excluded; lag (i) uses
    stored filings, lag (ii) adds the replayed headers in ``replay``;
    ``lag_minutes = max(floor, lag i, lag ii)``; ``stop`` is true above
    ``stop_minutes``.
    """
    complete = sorted({pd.Timestamp(d).date() for d in complete_sessions})
    base = {"complete_sessions": len(complete), "required_sessions": min_sessions,
            "first_session": complete[0].isoformat() if complete else None,
            "last_session": complete[-1].isoformat() if complete else None,
            "amendment_id": A4_AMENDMENT_ID, "stop_above_minutes": stop_minutes}
    if len(complete) < min_sessions:
        return {**base, "n": 0, "lag_minutes": None, "status": "insufficient_complete_sessions"}
    start = live_start(connection)
    if start is None:
        return {**base, "n": 0, "lag_minutes": None, "status": "no_live_feed_start"}
    base["live_start_utc"] = start.astimezone(timezone.utc).isoformat()
    wanted = {d.isoformat() for d in complete}
    stored = connection.execute(
        "SELECT f.accession, f.acceptance_at_utc, f.form, f.details_available_at_utc, MIN(e.session_date) "
        "FROM sec_filing f JOIN sec_event e ON e.accession = f.accession "
        "WHERE f.status = 'complete' AND f.acceptance_at_utc IS NOT NULL GROUP BY f.accession "
        "ORDER BY f.accession").fetchall()
    rows, pre_start = [], []
    for accession, accepted_text, form, details_text, session in stored:
        if session not in wanted:
            continue
        accepted = parse_utc(accepted_text)
        if sessions.sec_public_at(accepted, form) != accepted:
            continue
        if accepted < start:
            pre_start.append(accession)
            continue
        observation = _first_observation(connection, accession)
        if observation is None:
            raise ValueError(f"Stored event {accession} has no discovery observation")
        discovered, channel = observation
        ready = max(discovered, parse_utc(details_text))
        rows.append({"accession": accession, "channel": channel,
                     "delay": (ready - accepted).total_seconds() / 60.0})
    base.update(excluded_pre_start=len(pre_start), excluded_pre_start_accessions=sorted(pre_start))
    stored_stats = _delay_stats([r["delay"] for r in rows], floor_minutes)
    result = {**base, **{k: v for k, v in stored_stats.items() if k != "lag_minutes"},
              "stored": {**stored_stats, "by_channel": _by_channel(rows, floor_minutes)},
              "lag_stored": stored_stats["lag_minutes"]}
    combined = rows
    if replay is not None:
        replayed, counts = _replay_rows(connection, replay, wanted, start)
        combined = rows + replayed
        replay_stats = _delay_stats([r["delay"] for r in replayed], floor_minutes)
        with_replay = _delay_stats([r["delay"] for r in combined], floor_minutes)
        result.update(replay={**counts, **replay_stats, "by_channel": _by_channel(replayed, floor_minutes)},
                      with_replay={**with_replay, "by_channel": _by_channel(combined, floor_minutes)},
                      lag_with_replay=with_replay["lag_minutes"])
    else:
        result.update(replay=None, with_replay=None, lag_with_replay=None)
    if not combined:
        return {**result, "lag_minutes": None, "stop": False, "status": "no_live_evidence"}
    lag = max([floor_minutes] + [v for v in (result["lag_stored"], result["lag_with_replay"]) if v is not None])
    return {**result, "lag_minutes": lag, "stop": bool(lag > stop_minutes), "status": "calibrated"}


def membership_window(frame: pd.DataFrame, source_start, source_end) -> tuple[pd.DataFrame, dict]:
    """Split events by whether the membership capture covers their decision session.

    Sessions after the capture's end (or before its start) have unknown
    membership; they are excluded and counted, never treated as non-members.
    """
    start, end = pd.Timestamp(source_start), pd.Timestamp(source_end)
    inside = (frame["session"] >= start) & (frame["session"] <= end)
    outside = frame[~inside]
    return frame[inside].copy(), {
        "membership_source_start": start.date().isoformat(), "membership_source_end": end.date().isoformat(),
        "excluded_membership_unknown": int(len(outside)),
        "excluded_after_end": int((outside["session"] > end).sum()) if len(outside) else 0}


def compare_live(connection: sqlite3.Connection, filings: pd.DataFrame, acceptance_mode: str,
                 fetched_at: dict[int, datetime]) -> dict:
    """Live complete 8-Ks of in-scope CIKs must appear in the archive with equal items and acceptance.

    In scope: filer CIKs whose submissions were fetched, and filings accepted
    before that CIK's archive fetch time (``fetched_at``). Other live filings
    are counted, not compared.
    """
    by_key = {(r["accession"], int(r["cik"])): r for r in filings.to_dict("records")}
    live = connection.execute(
        "SELECT f.accession, p.cik, f.items_json, f.acceptance_at_utc FROM sec_filing f "
        "JOIN sec_filing_party p ON p.accession = f.accession AND p.role = 'filer' "
        "WHERE f.status = 'complete' AND UPPER(f.form) IN ('8-K', '8-K/A')").fetchall()
    report = {"live_rows": len(live), "compared": 0, "out_of_scope_cik": 0, "after_archive_fetch": 0,
              "missing": [], "item_mismatch": [], "acceptance_mismatch": []}
    for accession, cik, items_json, accepted_text in live:
        if int(cik) not in fetched_at:
            report["out_of_scope_cik"] += 1
            continue
        if parse_utc(accepted_text) >= fetched_at[int(cik)]:
            report["after_archive_fetch"] += 1
            continue
        report["compared"] += 1
        row = by_key.get((accession, int(cik)))
        if row is None:
            report["missing"].append(accession)
            continue
        known, _ = parse_items(row["items_raw"])
        if sorted(known) != sorted(json.loads(items_json or "[]")):
            report["item_mismatch"].append(accession)
        if bulk_acceptance_to_utc(row["acceptance_bulk"], acceptance_mode) != parse_utc(accepted_text):
            report["acceptance_mismatch"].append(accession)
    report["passes"] = report["compared"] > 0 and not any(
        report[k] for k in ("missing", "item_mismatch", "acceptance_mismatch"))
    for key in ("missing", "item_mismatch", "acceptance_mismatch"):
        report[key + "_count"] = len(report[key])
        report[key] = report[key][:50]
    return report
