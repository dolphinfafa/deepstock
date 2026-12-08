"""Build the point-in-time historical 8-K event set (policy us_sec_event_history_v1).

Runs on the Windows quantitative computer, which holds the SEC contact and the
Norgate data. Stages run in order and each writes under ``--root``
(default ``artifacts/research/us_sec_event_history``); finished files are
skipped on rerun. Live SEC access uses the existing gated ``SecClient``
(capture before parse) at 2 requests/second, so it stays well inside SEC's
fair-access limit even while the live pilot collector runs.

    python -m scripts.build_sec_event_history index --start 2014-01-02 --end 2026-12-07
    python -m scripts.build_sec_event_history crosswalk --security-master <csv> --membership-capture <dir>
    python -m scripts.build_sec_event_history submissions
    python -m scripts.build_sec_event_history crosswalk ...   (second pass adds SEC tickers/former names)
    python -m scripts.build_sec_event_history calibrate --sample 500
    python -m scripts.build_sec_event_history events --live-root artifacts/us_sec_events
    python -m scripts.build_sec_event_history check-live --live-root artifacts/us_sec_events

No stage writes to the live pilot database, and none produces signals or orders.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import random
import sqlite3
import sys

import pandas as pd

from deepstock.data.sec_edgar import SecClient, SecGateClosed, SecRequestFailed, TokenBucket, parse_daily_form_index, \
    parse_filing_header
from deepstock.data.store import ROOT
from deepstock.research import pit
from deepstock.strategies.us.sec_events import crosswalk, history, sessions

DEFAULT_OUT = ROOT / "artifacts/research/us_sec_event_history"
POLICY = ROOT / "config/us_sec_event_history_v1.json"
OVERRIDES = ROOT / "config/us_sec_event_history_crosswalk_overrides.json"
HISTORY_RATE = 2.0
INDEX_FORMS = set(history.EVENT_FORMS) | set(history.TEXT_FORMS)


def emit(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True, default=str), flush=True)


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=1, sort_keys=True, default=str), encoding="utf-8")
    tmp.replace(path)


def make_client() -> SecClient:
    return SecClient(limiter=TokenBucket(HISTORY_RATE))


# ---------- stage: daily index ----------

def stage_index(root: Path, start: date, end: date, client: SecClient) -> dict:
    counts = {"days": 0, "fetched": 0, "skipped": 0, "not_found": 0, "failed": 0, "rows": 0}
    day = start
    while day <= end:
        if sessions.is_edgar_business_day(day):
            counts["days"] += 1
            path = root / "index" / f"{day:%Y}" / f"form.{day:%Y%m%d}.json"
            if path.exists():
                counts["skipped"] += 1
            else:
                counts[_fetch_index_day(client, day, path, counts)] += 1
        day += timedelta(days=1)
    write_json(root / "index-manifest.json", {**counts, "start": start, "end": end,
                                              "completed_at_utc": datetime.now(timezone.utc)})
    return counts


def _fetch_index_day(client: SecClient, day: date, path: Path, counts: dict) -> str:
    try:
        response = client.daily_form_index(day)
    except SecRequestFailed as error:
        emit({"stage": "index", "day": day, "status": "failed", "error": str(error)})
        return "failed"
    record = {"day": day, "http_status": response.http_status, "capture_version": response.capture_version,
              "observed_at": response.observed_at}
    if response.http_status == 404:
        write_json(path, {**record, "status": "not_found", "rows": []})
        return "not_found"
    if response.http_status != 200:
        return "failed"
    parsed = parse_daily_form_index(response.body)
    if not (parsed["separator_found"] and parsed["header_found"]):
        emit({"stage": "index", "day": day, "status": "invalid_structure"})
        return "failed"
    rows = [r for r in parsed["rows"] if r["form"].upper() in INDEX_FORMS]
    counts["rows"] += len(rows)
    write_json(path, {**record, "status": "ok", "unparsed": parsed["unparsed"], "rows": rows})
    return "fetched"


def load_index_rows(root: Path) -> pd.DataFrame:
    rows = []
    for path in sorted((root / "index").glob("*/form.*.json")):
        rows.extend(json.loads(path.read_text(encoding="utf-8"))["rows"])
    if not rows:
        raise SystemExit("No daily-index rows; run the index stage first")
    return pd.DataFrame(rows)


# ---------- stage: crosswalk ----------

def load_membership(capture: Path) -> tuple[dict, dict]:
    from scripts.download_norgate_membership import load_capture
    mapping, manifest, version = load_capture(capture, evidence_only=True)
    return mapping, {"membership_capture_version": version, "source_start": manifest.get("source_start"),
                     "source_end": manifest.get("source_end"), "status": manifest.get("status")}


def stage_crosswalk(root: Path, security_master: Path, membership_capture: Path) -> dict:
    index_rows = load_index_rows(root)
    meta = {int(p.stem): json.loads(p.read_text(encoding="utf-8"))
            for p in (root / "submissions").glob("*.json")} if (root / "submissions").exists() else {}
    evidence = crosswalk.evidence_from_index(index_rows[index_rows["form"].str.upper().isin(history.EVENT_FORMS)], meta)
    securities = pd.read_csv(security_master)
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8"))["overrides"] if OVERRIDES.exists() else {}
    table = crosswalk.build_crosswalk(securities, evidence, overrides)
    membership, membership_meta = load_membership(membership_capture)
    days = sessions.sessions_between(date(2015, 1, 1), min(date.today(), date(2026, 12, 31)))
    report = crosswalk.coverage(table, membership, days)
    table.to_csv(root / "crosswalk.csv", index=False)
    summary = {"symbols": int(len(table)), "by_status": table["status"].value_counts().to_dict(),
               "by_method": table["method"].value_counts().to_dict(), "coverage": report,
               "submissions_meta_ciks": len(meta), "overrides": len(overrides), **membership_meta,
               "passes_0_98": bool(report["share"] >= 0.98)}
    write_json(root / "crosswalk-report.json", summary)
    return summary


# ---------- stage: submissions ----------

def stage_submissions(root: Path, client: SecClient) -> dict:
    table = pd.read_csv(root / "crosswalk.csv")
    ciks = set(table["cik"].dropna().astype(int))
    for candidates in table["candidates"].dropna().astype(str):
        ciks.update(int(c) for c in candidates.split(",") if c)
    counts = {"ciks": len(ciks), "fetched": 0, "skipped": 0, "failed": 0, "rows": 0}
    for cik in sorted(ciks):
        path = root / "submissions" / f"{cik}.json"
        if path.exists():
            counts["skipped"] += 1
            continue
        try:
            response = client.get("submissions", history.submissions_url(cik))
            if response.http_status != 200:
                raise SecRequestFailed(f"HTTP {response.http_status}")
            parsed = history.parse_submissions(json.loads(response.body))
            versions = [response.capture_version]
            for page in parsed["pages"]:
                extra = client.get("submissions-page", history.submissions_page_url(page))
                if extra.http_status != 200:
                    raise SecRequestFailed(f"HTTP {extra.http_status} for {page}")
                parsed["rows"].extend(history.parse_submission_columns(json.loads(extra.body), cik))
                versions.append(extra.capture_version)
        except (SecRequestFailed, ValueError, KeyError) as error:
            counts["failed"] += 1
            emit({"stage": "submissions", "cik": cik, "status": "failed", "error": str(error)[:200]})
            continue
        parsed["capture_versions"] = versions
        counts["rows"] += len(parsed["rows"])
        write_json(path, parsed)
        counts["fetched"] += 1
    write_json(root / "submissions-manifest.json", {**counts, "completed_at_utc": datetime.now(timezone.utc)})
    return counts


def load_filings(root: Path) -> pd.DataFrame:
    rows = []
    for path in sorted((root / "submissions").glob("*.json")):
        rows.extend(json.loads(path.read_text(encoding="utf-8"))["rows"])
    return pd.DataFrame(rows)


# ---------- stage: calibrate ----------

def stage_calibrate(root: Path, client: SecClient, sample: int, seed: int) -> dict:
    filings = load_filings(root)
    pool = filings[filings["form"].isin(history.EVENT_FORMS) & (filings["filing_date"] >= "2015-01-01")]
    picks = pool.sample(n=min(sample, len(pool)), random_state=seed)
    pairs, failures = [], []
    for record in picks.to_dict("records"):
        try:
            response = client.filing_header(record["cik"], record["accession"])
            parsed = parse_filing_header(response.body, record["accession"])
            if parsed["status"] != "complete":
                raise ValueError("; ".join(parsed["reasons"]))
        except (SecRequestFailed, ValueError) as error:
            failures.append({"accession": record["accession"], "error": str(error)[:200]})
            continue
        known, _ = history.parse_items(record["items_raw"])
        pairs.append({"accession": record["accession"], "acceptance_bulk": record["acceptance_bulk"],
                      "acceptance_raw": parsed["acceptance_raw"], "items_bulk": known, "items_header": parsed["items"],
                      "header_capture_version": response.capture_version})
    result = history.calibrate_acceptance(pairs) if pairs else {"accepted": False, "pairs": 0}
    result.update(sample=sample, seed=seed, header_failures=failures[:50], header_failure_count=len(failures),
                  accepted=bool(result.get("accepted")) and not failures)
    write_json(root / "calibration.json", result)
    write_json(root / "calibration-pairs.json", pairs)
    return {k: v for k, v in result.items() if k not in ("acceptance_mismatches", "header_failures")}


# ---------- stage: events ----------

def stage_events(root: Path, live_root: Path | None, lag_override: int | None, membership_capture: Path) -> dict:
    calibration = json.loads((root / "calibration.json").read_text(encoding="utf-8"))
    if not calibration.get("accepted"):
        raise SystemExit("Acceptance calibration not accepted; events cannot be built")
    policy = json.loads(POLICY.read_text(encoding="utf-8"))
    floor = policy["availability"]["lag_minutes_floor"]
    live = None
    if live_root is not None:
        with sqlite3.connect(Path(live_root) / "events.sqlite3") as connection:
            live = history.lag_from_live(connection, floor_minutes=floor)
    lag = max(floor, (live or {}).get("lag_minutes") or floor, lag_override or floor)
    events, audit = history.history_events(load_filings(root), lag_minutes=lag, acceptance_mode=calibration["mode"])
    table = pd.read_csv(root / "crosswalk.csv")
    membership, membership_meta = load_membership(membership_capture)
    mapped = [crosswalk.symbol_for_event(int(c), s, table, membership) for c, s in zip(events["cik"], events["session"])]
    events["symbol"] = [m[0] for m in mapped]
    events["symbol_rule"] = [m[1] for m in mapped]
    members = events[events["symbol"].notna()].copy()
    pit.assert_available_before(members, "hist_available_at", "decision_cutoff")
    pit.assert_members(members, membership)
    members.to_csv(root / f"events-lag{lag}.csv.gz", index=False)
    summary = {**audit, "lag_minutes": lag, "live_lag": live, "member_events": int(len(members)),
               "dropped_not_member_or_unmapped": int(len(events) - len(members)),
               "by_type": members["event_type"].value_counts().to_dict(),
               "by_year": members["session"].dt.year.value_counts().sort_index().to_dict(),
               "multi_class": int((members["symbol_rule"] == "multi_class").sum()), **membership_meta}
    write_json(root / f"events-lag{lag}-audit.json", summary)
    return summary


def stage_check_live(root: Path, live_root: Path) -> dict:
    calibration = json.loads((root / "calibration.json").read_text(encoding="utf-8"))
    with sqlite3.connect(Path(live_root) / "events.sqlite3") as connection:
        report = history.compare_live(connection, pd.DataFrame(), load_filings(root), calibration["mode"])
    write_json(root / "live-check.json", report)
    return report


def main(argv=None, client: SecClient | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("stage", choices=["index", "crosswalk", "submissions", "calibrate", "events", "check-live"])
    parser.add_argument("--root", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--start", type=date.fromisoformat, default=date(2014, 1, 2))
    parser.add_argument("--end", type=date.fromisoformat)
    parser.add_argument("--security-master", type=Path)
    parser.add_argument("--membership-capture", type=Path)
    parser.add_argument("--live-root", type=Path)
    parser.add_argument("--lag-minutes", type=int)
    parser.add_argument("--sample", type=int, default=500)
    parser.add_argument("--seed", type=int, default=20261208)
    args = parser.parse_args(argv)
    args.root.mkdir(parents=True, exist_ok=True)
    client = client or make_client()
    try:
        if args.stage == "index":
            if args.end is None:
                parser.error("--end is required")
            result = stage_index(args.root, args.start, args.end, client)
        elif args.stage == "crosswalk":
            if not (args.security_master and args.membership_capture):
                parser.error("--security-master and --membership-capture are required")
            result = stage_crosswalk(args.root, args.security_master, args.membership_capture)
        elif args.stage == "submissions":
            result = stage_submissions(args.root, client)
        elif args.stage == "calibrate":
            result = stage_calibrate(args.root, client, args.sample, args.seed)
        elif args.stage == "events":
            if not args.membership_capture:
                parser.error("--membership-capture is required")
            result = stage_events(args.root, args.live_root, args.lag_minutes, args.membership_capture)
        else:
            if not args.live_root:
                parser.error("--live-root is required")
            result = stage_check_live(args.root, args.live_root)
    except SecGateClosed as error:
        emit({"stage": args.stage, "status": "blocked_not_enabled", "reason": str(error)})
        return 2
    emit({"stage": args.stage, "status": "done", "result": result})
    return 0


if __name__ == "__main__":
    sys.exit(main())
