"""Build the point-in-time historical 8-K event set (policy us_sec_event_history_v1).

Runs on the Windows quantitative computer, which holds the SEC contact and the
Norgate data. Stages run in order and write under ``--root`` (default
``artifacts/research/us_sec_event_history``). Each stage writes a manifest
whose ``complete`` flag is true only when nothing is missing; every later
stage refuses to run on an incomplete input. Reruns fetch only what is
missing.

    python -m scripts.build_sec_event_history index --start 2014-01-02 --end 2026-12-07
    python -m scripts.build_sec_event_history tickers         (A3: SEC bulk current ticker file)
    python -m scripts.build_sec_event_history crosswalk --security-master <csv> --membership-capture <dir>
    python -m scripts.build_sec_event_history submissions [--refresh-delisting]
    python -m scripts.build_sec_event_history crosswalk ...   (second pass adds SEC tickers/former names)
    python -m scripts.build_sec_event_history calibrate
    python -m scripts.build_sec_event_history check-live --live-root artifacts/us_sec_events
    python -m scripts.build_sec_event_history documents      (8-K text for the H1/H2/H5 rule baselines)
    python -m scripts.build_sec_event_history replay --live-root artifacts/us_sec_events   (A4: run day, read-only)
    python -m scripts.build_sec_event_history events --live-root artifacts/us_sec_events --membership-capture <dir> \
        --replay-record <root>/live-header-replay-<stamp>.json --replay-sha256 <hex>

SEC access goes through the gated, capturing ``SecClient`` at 2 requests per
second inside ``FairAccessClient``: HTTP 403 stops the stage and pauses all
history requests for 15 minutes; HTTP 429/503 back off and then pause. No
stage writes to the live pilot database, and none produces signals or orders.
Exit codes: 0 done, 2 SEC gate closed, 3 stopped by SEC fair access,
4 refused because an input is incomplete.
"""
from __future__ import annotations

import argparse
from contextlib import closing
import gzip
import hashlib
import re
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import sys

import pandas as pd

from deepstock.data.sec_edgar import ACCESSION, QUARTER_MASTER_ENDPOINT, SecClient, SecGateClosed, SecIndexUnavailable, \
    SecRequestFailed, TokenBucket, parse_daily_form_index, parse_filing_header
from deepstock.data.store import ROOT, DataStore, digest
from deepstock.research import pit
from deepstock.research.provenance import committed_blob, git, lf_bytes, text_sha256, text_sha256_forms
from deepstock.strategies.us.sec_events import crosswalk, history, replay, sessions
from deepstock.strategies.us.sec_events.fair_access import FairAccessClient, SecAccessStopped

DEFAULT_OUT = ROOT / "artifacts/research/us_sec_event_history"
POLICY = ROOT / "config/us_sec_event_history_v1.json"
OVERRIDES = ROOT / "config/us_sec_event_history_crosswalk_overrides.json"
ARCHIVE_RECOVERY = ROOT / "config/us_sec_event_archive_gap_recovery_v1.json"
CROSSWALK_AMENDMENT = ROOT / "config/us_sec_event_crosswalk_amendment_a3.json"
LAG_AMENDMENT = "config/us_sec_event_lag_calibration_a4.json"
TICKER_FILE_URL = "https://www.sec.gov/files/company_tickers_exchange.json"
TICKER_FILE_ENDPOINT = "company-tickers-exchange"
HISTORY_RATE = 2.0
INDEX_FORMS = set(history.EVENT_FORMS) | set(history.TEXT_FORMS)
DEV_START = date(2015, 1, 1)


class IncompleteInput(RuntimeError):
    """A required earlier stage is missing or incomplete."""


def emit(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True, default=str), flush=True)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True, default=str), encoding="utf-8")
    tmp.replace(path)


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def policy() -> dict:
    return read_json(POLICY)


def require_complete(path: Path, what: str) -> dict:
    if not path.exists():
        raise IncompleteInput(f"{what} has not run ({path.name} missing)")
    manifest = read_json(path)
    if not manifest.get("complete"):
        raise IncompleteInput(f"{what} is incomplete: {manifest.get('incomplete_reasons')}")
    return manifest


def make_client(root: Path) -> FairAccessClient:
    import deepstock.web.config  # noqa: F401 (loads node-local SEC configuration)
    return FairAccessClient(SecClient(limiter=TokenBucket(HISTORY_RATE)), root / "sec-cooldown.json")


# ---------- stage: daily index ----------

def stage_index(root: Path, start: date, end: date, client) -> dict:
    closures = set(policy()["data_completeness"]["listed_closures"])
    recovery = read_json(ARCHIVE_RECOVERY)
    closures.update(recovery["closures"])
    archive = QuarterlyRecovery(client, set(recovery["quarterly_master_dates"]))
    counts = {"days": 0, "fetched": 0, "skipped": 0, "not_found_closure": 0, "quarterly_recovered": 0,
              "failed": 0, "rows": 0}
    gaps: list[str] = []
    stopped = None
    day = start
    while day <= end:
        # A2 requires evidence of an absent index even on a special closure.
        # A live calendar entry alone cannot authorize an archive gap.
        if sessions.is_regular_federal_workday(day):
            counts["days"] += 1
            path = root / "index" / f"{day:%Y}" / f"form.{day:%Y%m%d}.json"
            if path.exists() and read_json(path)["status"] in ("ok", "not_found_closure"):
                counts["skipped"] += 1
            elif stopped is None:
                try:
                    outcome = _fetch_index_day(client, day, path, counts, closures, archive)
                except SecAccessStopped as error:
                    stopped, outcome = str(error), "failed"
                counts[outcome] += 1
                if outcome == "failed":
                    gaps.append(day.isoformat())
            else:
                gaps.append(day.isoformat())
        day += timedelta(days=1)
    reasons = ([f"{len(gaps)} business days without an ok index"] if gaps else []) + ([stopped] if stopped else [])
    manifest = {**counts, "start": start, "end": end, "missing_days": gaps[:100], "missing_count": len(gaps),
                "stopped": stopped, "complete": not reasons, "incomplete_reasons": reasons,
                "archive_recovery_policy_sha256": archive.policy_hash,
                "written_at_utc": datetime.now(timezone.utc)}
    write_json(root / "index-manifest.json", manifest)
    if stopped:
        raise SecAccessStopped(stopped, datetime.now(timezone.utc))
    return manifest


class QuarterlyRecovery:
    def __init__(self, client, dates: set[str]):
        self.client = client
        self.dates = dates
        self.policy_hash = text_sha256(ARCHIVE_RECOVERY)
        self.quarters = {}

    def records(self, day: date) -> dict:
        quarter = (day.month - 1) // 3 + 1
        base = f"https://www.sec.gov/Archives/edgar/full-index/{day.year}/QTR{quarter}/"
        if base not in self.quarters:
            listing = self.client.get("quarterly-master-directory", base + "index.json")
            if listing.http_status != 200 or not any(
                    item["name"] == "master.zip" for item in json.loads(listing.body)["directory"]["item"]):
                raise ValueError("Quarter directory does not list master.zip")
            response = self.client.get(QUARTER_MASTER_ENDPOINT, base + "master.zip")
            if response.http_status != 200:
                raise ValueError(f"Quarter master HTTP {response.http_status}")
            records = quarterly_rows(response.body, day.year, quarter, self.dates)
            self.quarters[base] = records, response, listing.capture_version
        records, response, listing_version = self.quarters[base]
        if not records[day.isoformat()]:
            raise ValueError("Quarter master has no in-scope filings for the exact date")
        return {"day": day, "status": "ok", "rows": records[day.isoformat()], "source_kind": "quarterly_master",
                "http_status": response.http_status, "capture_version": response.capture_version,
                "observed_at": response.observed_at, "quarter_listing_capture_version": listing_version,
                "archive_recovery_policy_sha256": self.policy_hash}


def quarterly_rows(body: str, year: int, quarter: int, dates: set[str]) -> dict[str, list[dict]]:
    """Validate the official pipe-delimited master and collect exact filed dates."""
    lines = body.splitlines()
    header = "CIK|Company Name|Form Type|Date Filed|Filename"
    try:
        start = lines.index(header)
        separator = lines[start + 1].strip()
        if not separator or set(separator) != {"-"}:
            raise ValueError("Invalid quarterly master separator")
    except (ValueError, IndexError) as error:
        raise ValueError("Invalid quarterly master header") from error
    records: dict[str, list[dict]] = {day: [] for day in dates}
    quarter_count = 0
    for line in lines[start + 2:]:
        if not line.strip():
            continue
        identity, remainder = line.split("|", 1)
        company, form, filed, filename = remainder.rsplit("|", 3)
        parsed = date.fromisoformat(filed)
        accession = ACCESSION.fullmatch(filename.rsplit("/", 1)[-1].removesuffix(".txt"))
        if not (identity.isascii() and identity.isdigit() and form and accession
                and filename.startswith("edgar/data/") and filename.endswith(".txt")):
            raise ValueError("Invalid quarterly master filing row")
        if parsed.year == year and (parsed.month - 1) // 3 + 1 == quarter:
            quarter_count += 1
            if filed in records and form.upper() in INDEX_FORMS:
                if not company.strip():
                    raise ValueError("Missing company name in an in-scope quarterly filing")
                records[filed].append({"form": form, "company": company, "cik": int(identity),
                                       "date_filed": filed, "accession": accession[1]})
    if not quarter_count:
        raise ValueError("Quarter master has no filings in the expected quarter")
    return records


def _fetch_index_day(client, day: date, path: Path, counts: dict, closures: set[str],
                     archive: QuarterlyRecovery | None = None) -> str:
    try:
        response = client.daily_form_index(day)
    except SecIndexUnavailable as error:
        if day.isoformat() in closures:
            write_json(path, {"day": day, "status": "not_found_closure", "rows": [],
                              "capture_version": error.capture_version, "observed_at": error.observed_at,
                              "reason": str(error)})
            return "not_found_closure"
        if archive is not None and day.isoformat() in archive.dates:
            try:
                record = archive.records(day)
            except (SecRequestFailed, ValueError, KeyError, TypeError) as failure:
                emit({"stage": "index", "day": day, "status": "failed", "error": str(failure)})
                return "failed"
            record["daily_listing_capture_version"] = error.capture_version
            counts["rows"] += len(record["rows"])
            write_json(path, record)
            return "quarterly_recovered"
        emit({"stage": "index", "day": day, "status": "failed", "error": str(error)})
        return "failed"
    except SecRequestFailed as error:
        emit({"stage": "index", "day": day, "status": "failed", "error": str(error)})
        return "failed"
    record = {"day": day, "http_status": response.http_status, "capture_version": response.capture_version,
              "observed_at": response.observed_at}
    if response.http_status == 404 and day.isoformat() in closures:
        write_json(path, {**record, "status": "not_found_closure", "rows": []})
        return "not_found_closure"
    if response.http_status != 200:
        emit({"stage": "index", "day": day, "status": "failed", "http_status": response.http_status})
        return "failed"
    parsed = parse_daily_form_index(response.body)
    if not (parsed["separator_found"] and parsed["header_found"]) or parsed["unparsed"]:
        emit({"stage": "index", "day": day, "status": "invalid_structure", "unparsed": parsed["unparsed"]})
        return "failed"
    rows = [r for r in parsed["rows"] if r["form"].upper() in INDEX_FORMS]
    counts["rows"] += len(rows)
    write_json(path, {**record, "status": "ok", "rows": rows})
    return "fetched"


def load_index_rows(root: Path) -> pd.DataFrame:
    require_complete(root / "index-manifest.json", "Daily-index stage")
    rows = []
    for path in sorted((root / "index").glob("*/form.*.json")):
        rows.extend(read_json(path)["rows"])
    return pd.DataFrame(rows)


# ---------- membership ----------

def load_membership(capture: Path) -> tuple[dict, dict]:
    from scripts.download_norgate_membership import load_capture
    mapping, manifest, version = load_capture(capture, evidence_only=True)
    meta = {"membership_capture_version": version, "source_start": manifest.get("source_start"),
            "source_end": manifest.get("source_end"), "status": manifest.get("status"),
            "required_start": manifest.get("required_start"), "failures": len(manifest.get("failures") or [])}
    if (meta["status"] != "required_scope_observed" or meta["failures"] or not meta["source_start"]
            or not meta["source_end"] or not meta["required_start"]):
        raise IncompleteInput(f"Membership capture incomplete: {meta}")
    contract = (manifest.get("membership_contract") or {}).get("contract_id")
    if contract != policy()["universe"]["membership_contract"] or manifest.get("watchlist") != policy()["universe"]["norgate_watchlist"]:
        raise IncompleteInput("Registered S&P 500 effective membership capture required")
    if pd.Timestamp(meta["source_start"]).date() > DEV_START:
        raise IncompleteInput(f"Membership capture starts {meta['source_start']}, after the development start")
    first_session = sessions.sessions_between(DEV_START, date(2015, 1, 7))[0]
    if pd.Timestamp(meta["required_start"]).date() > first_session:
        raise IncompleteInput(f"Membership required coverage starts {meta['required_start']}, after the first development session")
    return mapping, meta


# ---------- stage: tickers (A3) ----------

def parse_ticker_file(body: str) -> list[dict]:
    """SEC ``company_tickers_exchange.json``: {"fields": [cik, name, ticker, exchange], "data": [[...], ...]}."""
    document = json.loads(body)
    fields = document.get("fields") if isinstance(document, dict) else None
    if fields is None or not {"cik", "ticker"} <= set(fields) or not isinstance(document.get("data"), list):
        raise ValueError("Unexpected SEC ticker file structure")
    position = {f: i for i, f in enumerate(fields)}
    rows = []
    for item in document["data"]:
        if len(item) != len(fields):
            raise ValueError("SEC ticker file row has the wrong width")
        cik, ticker = item[position["cik"]], item[position["ticker"]]
        if not (isinstance(cik, int) or str(cik).isdigit()) or not str(ticker or "").strip():
            raise ValueError(f"Invalid SEC ticker row {item!r}")
        rows.append({"cik": int(cik), "ticker": str(ticker).strip(),
                     "name": item[position["name"]] if "name" in position else None,
                     "exchange": item[position["exchange"]] if "exchange" in position else None})
    if not rows:
        raise ValueError("SEC ticker file is empty")
    return rows


def stage_tickers(root: Path, client) -> dict:
    try:
        response = client.get(TICKER_FILE_ENDPOINT, TICKER_FILE_URL)
        if response.http_status != 200:
            raise SecRequestFailed(f"HTTP {response.http_status} for the SEC ticker file")
        rows = parse_ticker_file(response.body)
    except (SecRequestFailed, ValueError, KeyError, TypeError) as error:
        return {"complete": False, "incomplete_reasons": [f"SEC ticker file not admitted: {str(error)[:200]}"]}
    record = {"source_url": TICKER_FILE_URL, "capture_version": response.capture_version,
              "observed_at": response.observed_at, "rows": rows, "ciks": len({r["cik"] for r in rows}),
              "amendment_sha256": text_sha256(CROSSWALK_AMENDMENT), "complete": True}
    write_json(root / "sec-company-tickers.json", record)
    return {k: v for k, v in record.items() if k != "rows"} | {"tickers": len(rows)}


def load_sec_tickers(root: Path) -> tuple[dict[int, set[str]], str | None]:
    path = root / "sec-company-tickers.json"
    if not path.exists():
        return {}, None
    record = read_json(path)
    if (not record.get("complete") or record.get("source_url") != TICKER_FILE_URL
            or record.get("amendment_sha256") not in text_sha256_forms(CROSSWALK_AMENDMENT)
            or not record.get("capture_version")):
        raise IncompleteInput("SEC ticker file capture is missing valid A3 provenance")
    out: dict[int, set[str]] = {}
    for row in record["rows"]:
        out.setdefault(int(row["cik"]), set()).add(row["ticker"])
    return out, record["capture_version"]


# ---------- stage: crosswalk ----------

def stage_crosswalk(root: Path, security_master: Path, membership_capture: Path, as_of: date) -> dict:
    index_rows = load_index_rows(root)
    meta = {int(p.stem): read_json(p) for p in (root / "submissions").glob("*.json")} \
        if (root / "submissions").exists() else {}
    sec_tickers, tickers_version = load_sec_tickers(root)
    evidence = crosswalk.evidence_from_index(index_rows, meta, sec_tickers)
    securities = pd.read_csv(security_master)
    overrides = read_json(OVERRIDES)["overrides"] if OVERRIDES.exists() else {}
    membership, membership_meta = load_membership(membership_capture)
    end = min(pd.Timestamp(membership_meta["source_end"]).date(), as_of)
    identity = {cik: m["identity_filings"] for cik, m in meta.items() if "identity_filings" in m}
    table = crosswalk.build_crosswalk(securities, evidence, as_of=end, overrides=overrides, identity_filings=identity)
    report = crosswalk.coverage(table, membership, sessions.sessions_between(DEV_START, end))
    unmapped = report.pop("unmapped_counts")
    table.to_csv(root / "crosswalk.csv", index=False)
    crosswalk.gap_diagnostics(table, securities, evidence, unmapped).to_csv(root / "crosswalk-gaps.csv", index=False)
    review = table[table["method"].fillna("").str.contains("name_loose|delisting|override")].copy()
    names = securities.set_index("symbol")["security_name"].to_dict()
    review["security_name"] = review["symbol"].map(names)
    sec_names = {cik: " | ".join(sorted(set((record.raw_names or {}).values()))) for cik, record in evidence.items()}
    submission_names = {cik: row.get("name") for cik, row in meta.items()}
    review["sec_names"] = review["cik"].map(sec_names).fillna(review["cik"].map(submission_names)).fillna("")
    review.to_csv(root / "crosswalk-a3-review.csv", index=False)
    threshold = policy()["crosswalk"]["acceptance_member_session_share"]
    reasons = [] if report["share"] >= threshold else [f"member-session coverage {report['share']:.4f} < {threshold}"]
    candidates = candidate_ciks(table)
    metadata_pending = candidates.difference(cik for cik, row in meta.items() if "delisting_filings" in row)
    submissions_manifest = root / "submissions-manifest.json"
    submissions_complete = submissions_manifest.is_file() and read_json(submissions_manifest).get("complete")
    if not tickers_version:
        reasons.append("A3 SEC ticker capture required")
    if not candidates:
        reasons.append("No candidate CIKs in the crosswalk")
    if metadata_pending or not submissions_complete:
        reasons.append(f"A3 submissions refresh required ({len(metadata_pending)} candidate CIKs lack delisting metadata)")
    summary = {"symbols": int(len(table)), "by_status": table["status"].value_counts().to_dict(),
               "by_method": table["method"].value_counts().to_dict(),
               "review_flags": table["warnings"].fillna("").str.split(",").explode().value_counts().drop("", errors="ignore").to_dict(),
               "shared_cik_overlaps": int(table["shared_cik_overlap"].sum()), "coverage": report,
               "submissions_meta_ciks": len(meta), "overrides": len(overrides), **membership_meta,
               "submissions_with_delisting_records": sum("delisting_filings" in m for m in meta.values()),
               "candidate_ciks": len(candidates), "pending_delisting_ciks": len(metadata_pending),
               "sec_ticker_file_capture_version": tickers_version, "sec_ticker_file_ciks": len(sec_tickers),
               "crosswalk_amendment_sha256": text_sha256(CROSSWALK_AMENDMENT), "a3_review_rows": int(len(review)),
               "crosswalk_overrides_sha256": text_sha256(OVERRIDES) if OVERRIDES.exists() else None,
               "notes": table["notes"].fillna("").str.split(",").explode().value_counts().drop("", errors="ignore").to_dict(),
               "coverage_through": end, "complete": not reasons, "incomplete_reasons": reasons}
    write_json(root / "crosswalk-report.json", summary)
    return summary


# ---------- stage: submissions ----------

def candidate_ciks(table: pd.DataFrame) -> set[int]:
    ciks = set(table["cik"].dropna().astype(int))
    for candidates in table["candidates"].dropna().astype(str):
        ciks.update(int(cik) for cik in candidates.split(",") if cik.strip())
    return ciks


def stage_submissions(root: Path, client, refresh_delisting: bool = False) -> dict:
    if not (root / "crosswalk.csv").exists():
        raise IncompleteInput("Run the crosswalk stage first")
    table = pd.read_csv(root / "crosswalk.csv", dtype={"candidates": "string"})
    ciks = candidate_ciks(table)
    if not ciks:
        raise IncompleteInput("No candidate CIKs in the initial crosswalk")
    override_ciks = {int(e["cik"]) for spec in (read_json(OVERRIDES)["overrides"] if OVERRIDES.exists() else {}).values()
                     for e in (spec if isinstance(spec, list) else [spec])}
    ciks |= override_ciks
    counts = {"ciks": len(ciks), "fetched": 0, "skipped": 0, "refreshed": 0, "failed": 0, "rows": 0}
    failed: list[int] = []
    stopped = None
    for cik in sorted(ciks):
        path = root / "submissions" / f"{cik}.json"
        refresh = False
        if path.exists():
            # A3: files written before delisting records were kept are refetched only on request;
            # override CIKs are also refetched when they lack identity filings.
            saved = read_json(path) if refresh_delisting else {}
            if not (refresh_delisting and ("delisting_filings" not in saved
                                           or (cik in override_ciks and "identity_filings" not in saved))):
                counts["skipped"] += 1
                continue
            refresh = True
        if stopped:
            failed.append(cik)
            continue
        try:
            parsed = _fetch_submissions(client, cik)
        except SecAccessStopped as error:
            stopped = str(error)
            failed.append(cik)
            continue
        except (SecRequestFailed, ValueError, KeyError) as error:
            failed.append(cik)
            emit({"stage": "submissions", "cik": cik, "status": "failed", "error": str(error)[:200]})
            continue
        counts["rows"] += len(parsed["rows"])
        write_json(path, parsed)
        counts["refreshed" if refresh else "fetched"] += 1
    counts["failed"] = len(failed)
    reasons = ([f"{len(failed)} CIKs not fetched"] if failed else []) + ([stopped] if stopped else [])
    manifest = {**counts, "failed_ciks": failed[:100], "stopped": stopped, "complete": not reasons,
                "incomplete_reasons": reasons, "written_at_utc": datetime.now(timezone.utc)}
    write_json(root / "submissions-manifest.json", manifest)
    if stopped:
        raise SecAccessStopped(stopped, datetime.now(timezone.utc))
    return manifest


def _fetch_submissions(client, cik: int) -> dict:
    response = client.get("submissions", history.submissions_url(cik))
    if response.http_status != 200:
        raise SecRequestFailed(f"HTTP {response.http_status}")
    parsed = history.parse_submissions(json.loads(response.body))
    if parsed["cik"] != cik:
        raise ValueError("SEC submissions CIK does not match the requested CIK")
    versions = [response.capture_version]
    for page in parsed["pages"]:
        extra = client.get("submissions-page", history.submissions_page_url(page))
        if extra.http_status != 200:
            raise SecRequestFailed(f"HTTP {extra.http_status} for {page}")
        columns = json.loads(extra.body)
        declared = parsed["page_counts"].get(page, -1)
        if history.column_count(columns) != declared:
            raise ValueError(f"{page} has {history.column_count(columns)} filings, declared {declared}")
        parsed["rows"].extend(history.parse_submission_columns(columns, cik))
        parsed["delisting_filings"].extend(history.delisting_filings(columns))
        parsed["identity_filings"].extend(history.identity_filings(columns))
        versions.append(extra.capture_version)
    parsed["capture_versions"] = versions
    parsed["fetched_at_utc"] = datetime.now(timezone.utc).isoformat()
    return parsed


def load_filings(root: Path) -> pd.DataFrame:
    require_complete(root / "submissions-manifest.json", "Submissions stage")
    rows = []
    for path in sorted((root / "submissions").glob("*.json")):
        rows.extend(read_json(path)["rows"])
    return pd.DataFrame(rows)


# ---------- stage: calibrate ----------

def stage_calibrate(root: Path, client, seed: int) -> dict:
    sample = int(policy()["availability"]["calibration_sample"])
    filings = load_filings(root)
    pool = filings[filings["form"].isin(history.EVENT_FORMS) & (filings["filing_date"] >= DEV_START.isoformat())]
    if len(pool) < sample:
        raise IncompleteInput(f"Only {len(pool)} 8-K filings available for a {sample}-filing calibration")
    picks = pool.sample(n=sample, random_state=seed)
    cache_path = root / "calibration-pairs.json"
    cache = {p["accession"] + "|" + str(p["cik"]): p for p in (read_json(cache_path) if cache_path.exists() else [])}
    failures, stopped = [], None
    for record in picks.to_dict("records"):
        key = record["accession"] + "|" + str(record["cik"])
        if key in cache:
            continue
        if stopped:
            failures.append({"accession": record["accession"], "error": "not attempted after SEC stop"})
            continue
        try:
            response = client.filing_header(record["cik"], record["accession"])
            if response.http_status != 200:
                raise SecRequestFailed(f"HTTP {response.http_status}")
            parsed = parse_filing_header(response.body, record["accession"])
            if parsed["status"] != "complete":
                raise ValueError("; ".join(parsed["reasons"]))
        except SecAccessStopped as error:
            stopped = str(error)
            failures.append({"accession": record["accession"], "error": stopped})
            continue
        except (SecRequestFailed, ValueError) as error:
            failures.append({"accession": record["accession"], "error": str(error)[:200]})
            continue
        known, _ = history.parse_items(record["items_raw"])
        cache[key] = {"accession": record["accession"], "cik": int(record["cik"]),
                      "acceptance_bulk": record["acceptance_bulk"], "acceptance_raw": parsed["acceptance_raw"],
                      "items_bulk": known, "items_header": parsed["items"],
                      "header_capture_version": response.capture_version}
    write_json(cache_path, list(cache.values()))
    wanted = {r["accession"] + "|" + str(r["cik"]) for r in picks.to_dict("records")}
    pairs = [cache[k] for k in wanted if k in cache]
    result = history.calibrate_acceptance(pairs) if pairs else {"accepted": False, "pairs": 0, "mode": None}
    reasons = []
    if len(pairs) != sample:
        reasons.append(f"{len(pairs)} of {sample} sample filings verified")
    if not result.get("accepted"):
        reasons.append("acceptance encoding or item lists did not match every pair")
    result.update(sample=sample, seed=seed, header_failures=failures[:50], header_failure_count=len(failures),
                  accepted=not reasons, complete=not reasons, incomplete_reasons=reasons + ([stopped] if stopped else []))
    write_json(root / "calibration.json", result)
    if stopped:
        raise SecAccessStopped(stopped, datetime.now(timezone.utc))
    return {k: v for k, v in result.items() if k not in ("acceptance_mismatches", "header_failures")}


def require_calibration(root: Path) -> dict:
    calibration = require_complete(root / "calibration.json", "Acceptance calibration")
    if calibration.get("pairs") != policy()["availability"]["calibration_sample"] or not calibration.get("mode"):
        raise IncompleteInput("Calibration does not cover the full preregistered sample")
    return calibration


# ---------- live lag ----------

def _git(root: Path, *args: str, check: bool = True):
    """Git with strict UTF-8 output decoding, independent of the node's locale (GBK on Windows)."""
    return git(root, *args, check=check)


def clean_code_commit(root: Path = ROOT) -> str:
    """HEAD of a tree with no tracked changes; replay records and events need released code."""
    if _git(root, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        raise IncompleteInput("Tracked files are modified; commit and release before building A4 inputs")
    return _git(root, "rev-parse", "HEAD").stdout.strip()


A4_IMPLEMENTATION_FILE = "src/deepstock/strategies/us/sec_events/replay.py"
A4_PROPOSED = "proposed_pending_owner_approval"
A4_APPROVED = "approved_by_owner"
A4_APPROVAL_FIELDS = ("status", "owner_approval")


def _git_out(root: Path, *args: str, what: str) -> str:
    result = _git(root, *args, check=False)
    if result.returncode != 0:
        raise IncompleteInput(f"A4 history check failed: {what}")
    return result.stdout.strip()


def _is_ancestor(root: Path, older: str, newer: str) -> bool:
    return _git(root, "merge-base", "--is-ancestor", older, newer, check=False).returncode == 0


def _config_at(root: Path, commit: str) -> dict | None:
    blob = committed_blob(root, commit, LAG_AMENDMENT)
    if blob is None:
        return None
    try:
        return json.loads(blob.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise IncompleteInput(f"A4 config at {commit[:12]} is not valid JSON") from error


def _single_adding_commit(root: Path, path: str, what: str) -> str:
    commits = _git_out(root, "log", "--format=%H", "--diff-filter=A", "--", path, what=what).split()
    if len(commits) != 1:
        raise IncompleteInput(f"A4 history check failed: {what} must be added by exactly one commit, found {len(commits)}")
    return commits[0]


def a4_history(root: Path, amendment: dict) -> dict:
    """Git-history guard: proposal, then implementation, then an approval-only commit.

    0. Exactly two commits up to HEAD touch the A4 config: the proposal, which
       added it alone, and the approval; nothing edits it in between.
    1. The approval commit is the latest of them, with one parent.
    2. It changes only the A4 config.
    3. Its parent's config equals the proposal (status proposed, owner_approval null).
    4-5. Only ``status`` and ``owner_approval`` differ from the proposal's config, and
       ``wording_sha256`` is recomputed from the wording at both points.
    6. Its parent already contains the A4 implementation, added after the proposal.
    7. The proposal commit (which added the config alone) is an ancestor of it.
    8. ``approved_by`` is "owner" and the approval date is a valid ISO date not before ``recorded``.
    """
    if _git_out(root, "rev-parse", "--is-shallow-repository", what="repository state") == "true":
        raise IncompleteInput("A4 history check needs full Git history; the repository is shallow")
    touches = _git_out(root, "log", "--full-history", "--format=%H", "--", LAG_AMENDMENT,
                       what="A4 config history").split()
    if len(touches) != 2:
        raise IncompleteInput(f"A4 config must be touched by exactly two commits (proposal, approval); found {len(touches)}")
    approval, proposal = touches
    if _single_adding_commit(root, LAG_AMENDMENT, "the A4 config") != proposal:
        raise IncompleteInput("A4 proposal must be the commit that added the A4 config")
    parents = _git_out(root, "rev-list", "--parents", "-n", "1", approval, what="approval parents").split()[1:]
    if len(parents) != 1:
        raise IncompleteInput("A4 approval commit must have exactly one parent")
    parent = parents[0]
    changed = _git_out(root, "diff-tree", "--no-commit-id", "--name-only", "-r", approval, what="approval diff").split()
    if changed != [LAG_AMENDMENT]:
        raise IncompleteInput("A4 approval commit must change only the A4 config")
    proposal_changed = _git_out(root, "diff-tree", "--no-commit-id", "--name-only", "-r", "--root", proposal,
                                what="proposal diff").split()
    if proposal_changed != [LAG_AMENDMENT]:
        raise IncompleteInput("A4 proposal commit must add the A4 config alone")
    proposal_config = _config_at(root, proposal)
    parent_config = _config_at(root, parent)
    if parent_config is None:
        raise IncompleteInput("A4 approval commit has no proposed config before it; approval cannot be recorded directly")
    if parent_config != proposal_config:
        raise IncompleteInput("A4 config changed between the proposal and the approval commit's parent")
    if proposal_config.get("status") != A4_PROPOSED or proposal_config.get("owner_approval") is not None:
        raise IncompleteInput("A4 config before the approval commit is not the pending proposal")
    approved_config = _config_at(root, approval)
    if approved_config != amendment:
        raise IncompleteInput("A4 config in the working tree differs from the approval commit")
    for label, config in (("proposal", proposal_config), ("approval", approved_config)):
        wording = config.get("wording")
        if not isinstance(wording, list) or not wording or config.get("wording_sha256") != hashlib.sha256(
                "\n".join(wording).encode("utf-8")).hexdigest():
            raise IncompleteInput(f"A4 {label} wording does not match its recorded wording hash")
    if set(approved_config) != set(proposal_config):
        raise IncompleteInput("A4 approval commit adds or removes fields")
    altered = sorted(k for k in approved_config if k not in A4_APPROVAL_FIELDS and approved_config[k] != proposal_config[k])
    if altered:
        raise IncompleteInput(f"A4 approval commit may change only status and owner_approval; it changed {altered}")
    if not _is_ancestor(root, proposal, approval) or proposal == approval:
        raise IncompleteInput("A4 proposal commit is not an ancestor of the approval commit")
    if _git(root, "cat-file", "-e", f"{parent}:{A4_IMPLEMENTATION_FILE}", check=False).returncode != 0:
        raise IncompleteInput("A4 approval commit's parent does not contain the A4 implementation")
    implementation = _single_adding_commit(root, A4_IMPLEMENTATION_FILE, "the A4 implementation")
    if implementation == proposal or not _is_ancestor(root, proposal, implementation):
        raise IncompleteInput("A4 implementation must be committed after the proposal")
    if not _is_ancestor(root, implementation, parent):
        raise IncompleteInput("A4 implementation is not part of the approval commit's parent")
    owner = approved_config.get("owner_approval") or {}
    try:
        approved_on = date.fromisoformat(str(owner.get("date")))
        recorded = date.fromisoformat(str(approved_config.get("recorded")))
    except ValueError as error:
        raise IncompleteInput("A4 approval date or recorded date is not a valid ISO date") from error
    if owner.get("approved_by") != "owner" or not str(owner.get("reference") or "").strip() or approved_on < recorded:
        raise IncompleteInput("A4 owner approval must name approved_by 'owner', a reference and a date on or after recording")
    return {"lag_amendment_proposal_commit": proposal, "lag_amendment_implementation_commit": implementation,
            "lag_amendment_commit": approval}


def a4_state(root: Path = ROOT) -> dict:
    """A4 provenance: tracked, unmodified, in the running commit, approved by the owner in an approval-only commit."""
    path = root / LAG_AMENDMENT
    if not path.is_file():
        raise IncompleteInput(f"Amendment A4 missing ({LAG_AMENDMENT})")
    if _git(root, "ls-files", "--error-unmatch", LAG_AMENDMENT, check=False).returncode != 0:
        raise IncompleteInput("Amendment A4 is not tracked by git")
    if _git(root, "cat-file", "-e", f"HEAD:{LAG_AMENDMENT}", check=False).returncode != 0:
        raise IncompleteInput("Amendment A4 is not in the running commit")
    if _git(root, "diff", "--quiet", "HEAD", "--", LAG_AMENDMENT, check=False).returncode != 0:
        raise IncompleteInput("Amendment A4 differs from the committed file")
    # Parse and hash the committed blob, so a CRLF checkout (core.autocrlf=true) gives the
    # same amendment and SHA-256 as the server; the working tree must match it up to line endings.
    blob = committed_blob(root, "HEAD", LAG_AMENDMENT)
    if blob is None or lf_bytes(path.read_bytes()) != blob:
        raise IncompleteInput("Amendment A4 differs from the committed file")
    try:
        amendment = json.loads(blob.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise IncompleteInput("Committed amendment A4 is not valid UTF-8 JSON") from error
    if amendment.get("amendment_id") != history.A4_AMENDMENT_ID or amendment.get("policy_id") != "us_sec_event_history_v1":
        raise IncompleteInput("Amendment A4 file has the wrong identity")
    wording = amendment.get("wording")
    if not isinstance(wording, list) or not wording or amendment.get("wording_sha256") != hashlib.sha256(
            "\n".join(wording).encode("utf-8")).hexdigest():
        raise IncompleteInput("Amendment A4 wording does not match its recorded wording hash")
    approval = amendment.get("owner_approval") or {}
    if amendment.get("status") != A4_APPROVED or not all(approval.get(k) for k in ("date", "approved_by", "reference")):
        raise IncompleteInput("Amendment A4 is not yet approved by the owner; record the written approval in a separate commit")
    commits = a4_history(root, amendment)
    return {"lag_amendment_id": amendment["amendment_id"], "lag_amendment_sha256": hashlib.sha256(blob).hexdigest(), **commits,
            "lag_amendment_recorded": amendment.get("recorded"), "lag_amendment_status": amendment["status"],
            "lag_amendment_wording_sha256": amendment["wording_sha256"], "lag_amendment_owner_approval": approval}


def stage_replay(root: Path, live_root: Path) -> dict:
    """A4: replay every unparsed live header once from its retained capture (read-only)."""
    code = clean_code_commit()
    connection = replay.open_live_read_only(live_root)
    try:
        record = replay.build_replay_record(connection, DataStore(), code_commit=code)
    except replay.ReplayError as error:
        raise IncompleteInput(str(error)) from error
    finally:
        connection.close()
    path, sha = replay.write_replay_record(record, root)
    return {"complete": True, "file": str(path), "sha256": sha, "receipt": path.name + ".sha256",
            "accession_count": record["accession_count"], "accession_set_sha256": record["accession_set_sha256"],
            "replayed_complete": record["replayed_complete"], "still_unparsed": record["still_unparsed"],
            "code_commit": code}


def a4_inputs(live_root: Path, replay_record: Path | None, replay_sha256: str | None) -> tuple[dict, dict]:
    """A4 provenance and the verified run-day replay record."""
    if not replay_record or not replay_sha256:
        raise IncompleteInput("A4 requires --replay-record and --replay-sha256 from the run-day replay stage")
    amendment = a4_state()
    code = clean_code_commit()
    connection = replay.open_live_read_only(live_root)
    try:
        verified = replay.verify_replay_record(replay_record, replay_sha256, connection, DataStore(), code_commit=code)
    except replay.ReplayError as error:
        raise IncompleteInput(str(error)) from error
    finally:
        connection.close()
    return amendment, verified


def live_lag(live_root: Path, today: date, replay_records: list[dict] | None = None) -> dict:
    from scripts.report_us_event_logs import build_report
    report = build_report(Path(live_root), date(2026, 12, 7), today, today)
    complete = [d["session"] for d in report["sessions"] if d["status"] == "complete"]
    floor = policy()["availability"]["lag_minutes_floor"]
    minimum = policy()["availability"]["min_complete_live_sessions"]
    # Preserve A4 first_observation ordering without running a full live-table
    # scan for every accession. Only the private copy ever gets an index.
    with closing(sqlite3.connect(":memory:")) as snapshot:
        with closing(replay.open_live_read_only(live_root)) as connection:
            connection.backup(snapshot, pages=512)
        snapshot.execute("CREATE INDEX IF NOT EXISTS lag_observations ON "
                         "sec_observation(accession, first_observed_at_utc, channel)")
        snapshot.execute("PRAGMA query_only = ON")
        return history.lag_from_live(snapshot, complete, floor_minutes=floor, min_sessions=minimum,
                                     replay=replay_records)


# ---------- stage: events ----------

def stage_events(root: Path, live_root: Path, lag_override: int | None, membership_capture: Path, today: date,
                 replay_record: Path | None = None, replay_sha256: str | None = None) -> dict:
    require_complete(root / "index-manifest.json", "Daily-index stage")
    cross = require_complete(root / "crosswalk-report.json", "Crosswalk")
    calibration = require_calibration(root)
    require_complete(root / "live-check.json", "Live-versus-archive check")
    amendment, verified = a4_inputs(live_root, replay_record, replay_sha256)
    live = live_lag(live_root, today, verified["records"])
    if live["status"] != "calibrated":
        raise IncompleteInput(f"Live lag not calibrated: {live['status']} "
                              f"({live['complete_sessions']} of {live['required_sessions']} complete sessions)")
    if live.get("stop"):
        raise IncompleteInput(f"A4 stop condition: calibrated lag {live['lag_minutes']} minutes exceeds "
                              f"{live['stop_above_minutes']}; owner review and a written decision are required")
    lag = live["lag_minutes"]
    if lag_override is not None:
        if lag_override < lag:
            raise IncompleteInput(f"--lag-minutes {lag_override} is below the calibrated {lag}; it may only raise the lag")
        lag = lag_override
    events, audit = history.history_events(load_filings(root), lag_minutes=lag, acceptance_mode=calibration["mode"])
    membership, membership_meta = load_membership(membership_capture)
    if membership_meta["membership_capture_version"] != cross["membership_capture_version"]:
        raise IncompleteInput("Crosswalk was built from a different membership capture")
    events, window = history.membership_window(events, membership_meta["source_start"], membership_meta["source_end"])
    table = crosswalk.read_crosswalk(root / "crosswalk.csv")
    mapped = [crosswalk.symbol_for_event(int(c), s, table, membership) for c, s in zip(events["cik"], events["session"])]
    events["symbol"] = [m[0] for m in mapped]
    events["symbol_rule"] = [m[1] for m in mapped]
    members = events[events["symbol"].notna()].copy()
    pit.assert_available_before(members, "hist_available_at", "decision_cutoff")
    pit.assert_members(members, membership)
    name = f"events-lag{lag}.csv.gz"
    members.to_csv(root / name, index=False)
    replay_summary = {k: v for k, v in verified.items() if k != "records"}
    summary = {**audit, **window, **amendment, "replay_record": replay_summary,
               "lag_minutes": lag, "live_lag": live, "member_events": int(len(members)),
               "dropped_not_member_or_unmapped": int(len(events) - len(members)),
               "by_type": members["event_type"].value_counts().to_dict(),
               "by_year": members["session"].dt.year.value_counts().sort_index().to_dict(),
               "multi_class": int((members["symbol_rule"] == "multi_class").sum()),
               "calibration_mode": calibration["mode"], **membership_meta, "file": name}
    write_json(root / f"events-lag{lag}-audit.json", summary)
    return summary


# ---------- stage: documents ----------

DOCUMENT_ITEMS = {"4.02", "5.02", "2.06"}
DOCUMENT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(?:htm|html|txt)")


def document_url(cik: int, accession: str, name: str) -> str:
    if not DOCUMENT_NAME.fullmatch(str(name or "")):
        raise ValueError(f"Unexpected primary document name {name!r}")
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{name}"


def document_targets(filings: pd.DataFrame, items=DOCUMENT_ITEMS) -> pd.DataFrame:
    """Original 8-Ks carrying a text-rule item (4.02, 5.02, 2.06), one row per accession."""
    frame = filings[(filings["form"] == "8-K") & (filings["filing_date"] >= "2014-10-01")].copy()
    frame["known"] = frame["items_raw"].map(lambda raw: set(history.parse_items(raw)[0]))
    frame = frame[frame["known"].map(lambda known: bool(known & set(items)))]
    return frame.sort_values(["accession", "cik"]).drop_duplicates("accession")


def stage_documents(root: Path, client) -> dict:
    """Primary 8-K documents (as filed) for the text rule baselines; resumable, completeness-checked."""
    from deepstock.strategies.us.sec_events.rules import html_to_text
    targets = document_targets(load_filings(root))
    counts = {"targets": int(len(targets)), "fetched": 0, "skipped": 0, "failed": 0}
    failed, stopped = [], None
    for record in targets.to_dict("records"):
        path = root / "documents" / record["accession"][:10] / f"{record['accession']}.json.gz"
        if path.exists():
            counts["skipped"] += 1
            continue
        if stopped:
            failed.append(record["accession"])
            continue
        try:
            url = document_url(record["cik"], record["accession"], record.get("primary_document"))
            response = client.get("filing-primary-document", url)
            if response.http_status != 200:
                raise SecRequestFailed(f"HTTP {response.http_status}")
        except SecAccessStopped as error:
            stopped = str(error)
            failed.append(record["accession"])
            continue
        except (SecRequestFailed, ValueError) as error:
            failed.append(record["accession"])
            emit({"stage": "documents", "accession": record["accession"], "status": "failed", "error": str(error)[:200]})
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"accession": record["accession"], "cik": int(record["cik"]), "url": url,
                   "capture_version": response.capture_version, "observed_at": response.observed_at,
                   "items": sorted(record["known"]), "text": html_to_text(response.body)}
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(json.dumps(payload, default=str).encode("utf-8"), mtime=0))
        tmp.replace(path)
        counts["fetched"] += 1
    counts["failed"] = len(failed)
    reasons = ([f"{len(failed)} documents not fetched"] if failed else []) + ([stopped] if stopped else [])
    manifest = {**counts, "failed_accessions": failed[:100], "stopped": stopped, "complete": not reasons,
                "incomplete_reasons": reasons, "written_at_utc": datetime.now(timezone.utc)}
    write_json(root / "documents-manifest.json", manifest)
    if stopped:
        raise SecAccessStopped(stopped, datetime.now(timezone.utc))
    return manifest


def load_document_text(root: Path, accession: str) -> str | None:
    path = root / "documents" / accession[:10] / f"{accession}.json.gz"
    if not path.exists():
        return None
    return json.loads(gzip.decompress(path.read_bytes()))["text"]


def stage_check_live(root: Path, live_root: Path) -> dict:
    calibration = require_calibration(root)
    filings = load_filings(root)
    fetched_at = {int(read_json(p)["cik"]): datetime.fromisoformat(read_json(p)["fetched_at_utc"])
                  for p in (root / "submissions").glob("*.json")}
    with sqlite3.connect(Path(live_root) / "events.sqlite3") as connection:
        report = history.compare_live(connection, filings, calibration["mode"], fetched_at)
    report["complete"] = bool(report["passes"])
    report["incomplete_reasons"] = [] if report["passes"] else ["live filings missing or different in the archive build"]
    write_json(root / "live-check.json", report)
    return report


def main(argv=None, client=None, today: date | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=["index", "tickers", "crosswalk", "submissions", "calibrate", "events",
                                          "check-live", "documents", "replay"])
    parser.add_argument("--refresh-delisting", action="store_true",
                        help="submissions: refetch saved CIKs that predate delisting records (A3)")
    parser.add_argument("--root", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--start", type=date.fromisoformat, default=date(2014, 1, 2))
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--security-master", type=Path)
    parser.add_argument("--membership-capture", type=Path)
    parser.add_argument("--live-root", type=Path)
    parser.add_argument("--lag-minutes", type=int)
    parser.add_argument("--replay-record", type=Path, help="events: run-day A4 replay record from the replay stage")
    parser.add_argument("--replay-sha256", help="events: expected SHA-256 of --replay-record")
    parser.add_argument("--seed", type=int, default=20261208)
    args = parser.parse_args(argv)
    args.root.mkdir(parents=True, exist_ok=True)
    today = today or datetime.now(sessions.NEW_YORK).date()
    client = client or make_client(args.root)
    try:
        if args.stage == "index":
            if args.end is None:
                parser.error("--end is required")
            result = stage_index(args.root, args.start, args.end, client)
        elif args.stage == "crosswalk":
            if not (args.security_master and args.membership_capture):
                parser.error("--security-master and --membership-capture are required")
            result = stage_crosswalk(args.root, args.security_master, args.membership_capture, today)
        elif args.stage == "submissions":
            result = stage_submissions(args.root, client, args.refresh_delisting)
        elif args.stage == "tickers":
            result = stage_tickers(args.root, client)
        elif args.stage == "calibrate":
            result = stage_calibrate(args.root, client, args.seed)
        elif args.stage == "events":
            if not (args.membership_capture and args.live_root):
                parser.error("--membership-capture and --live-root are required")
            result = stage_events(args.root, args.live_root, args.lag_minutes, args.membership_capture, today,
                                  args.replay_record, args.replay_sha256)
        elif args.stage == "replay":
            if not args.live_root:
                parser.error("--live-root is required")
            result = stage_replay(args.root, args.live_root)
        elif args.stage == "documents":
            result = stage_documents(args.root, client)
        else:
            if not args.live_root:
                parser.error("--live-root is required")
            result = stage_check_live(args.root, args.live_root)
    except SecGateClosed as error:
        emit({"stage": args.stage, "status": "blocked_not_enabled", "reason": str(error)})
        return 2
    except SecAccessStopped as error:
        emit({"stage": args.stage, "status": "stopped_sec_fair_access", "reason": str(error)})
        return 3
    except IncompleteInput as error:
        emit({"stage": args.stage, "status": "refused_incomplete_input", "reason": str(error)})
        return 4
    status = "done" if result.get("complete", True) else "incomplete"
    emit({"stage": args.stage, "status": status, "result": result})
    return 0 if status == "done" else 4


if __name__ == "__main__":
    sys.exit(main())
