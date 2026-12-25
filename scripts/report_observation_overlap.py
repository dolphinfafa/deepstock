"""Read-only comparison of missing ADX and Defensive observations on their shared calendar."""
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime
import json
import re
import sqlite3
from zoneinfo import ZoneInfo

from deepstock.strategies.us.sec_events import sessions
from scripts.report_adx_continuity import DEFAULT, THROUGH, decode, ledger, require
from scripts.report_defensive_observations import FIRST, LAST, OBS, RECORDS_HASH, fingerprint


MARKER = re.compile(r"(?m)^\[(2026)/(\d{1,2})/(\d{1,2})[^]]*?\b(\d{1,2}):(\d\d):(\d\d)\.\d+\]"
                    r"\s+observation started\s*$")
TASKS = ("defensive-observation", "adx-shadow")
EVIDENCE = "0faf5d6c2920196c87e456c01fc142b3fb4f229fbb6d9f5d528191053971a112"


def previous_close(calendar, stamp):
    require(stamp.utcoffset() is not None, "Missing task timezone")
    if not sessions.session_close(calendar[0]) < stamp < sessions.session_close(calendar[-1]):
        return None
    return next(day.isoformat() for day in reversed(calendar) if sessions.session_close(day) < stamp)


def skipped(log):
    for start in re.finditer(r"(?m)^\{", log):
        try:
            obj, _ = json.JSONDecoder().raw_decode(log, start.start())
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("status") == "skipped_duplicate_plan":
            yield obj


def duplicate_dates(log, calendar, shared, saved):
    """Only count a previous plan with a matching effective date in a specific failed window."""
    marks = list(MARKER.finditer(log))
    records = []
    for i, match in enumerate(marks):
        stamp = datetime(*map(int, match.groups()), tzinfo=ZoneInfo("Asia/Shanghai"))
        day = previous_close(calendar, stamp)
        if day not in shared:
            continue
        block = log[match.end():marks[i + 1].start() if i + 1 < len(marks) else None]
        duplicates = list(skipped(block))
        require(len(duplicates) == 1, "No unique duplicate receipt")
        entry = duplicates[0]
        earlier = saved.get(entry["plan_id"])
        require(earlier and earlier == entry["data_date"] and earlier < day, "Unmatched historical skip")
        records.append([stamp.isoformat(), day, earlier, "WARNING: Norgate Data: Unable to obtain" in block,
                        "metadata publishing failed" in block, "local observation completed; publication" in block])
    return records


def read_receipts(path, calendar, shared):
    reasons = defaultdict(set)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as con:
        con.execute("PRAGMA query_only=ON")
        for (body,) in con.execute("SELECT payload FROM results WHERE json_extract(payload,'$.task_id') IN (?,?)",
                                   TASKS):
            item = json.loads(body)
            day = previous_close(calendar, datetime.fromisoformat(item["started_at"]))
            if day in shared:
                reasons[day, item["task_id"]].add((item["status"], item["reason"]))
    return [[day, *[sorted(reasons[day, task]) for task in TASKS]] for day in sorted(shared)]


def audit():
    require(THROUGH == LAST, "Disagreement about the last date")
    adx = set(decode(ledger(DEFAULT / "state.sqlite3")["plans"]))
    rows = [json.loads(line) for line in (OBS / "observations.jsonl").read_bytes().splitlines() if line]
    rows = [r for r in rows if FIRST <= r["data_date"] <= LAST]
    require(fingerprint(rows) == RECORDS_HASH, "Changed Defensive records")
    saved = {r["plan_id"]: r["data_date"] for r in rows}
    cal = sessions.sessions_between(date.fromisoformat(min(adx)), date.fromisoformat(THROUGH))
    dates = {d.isoformat() for d in cal}
    defensive = dates & set(saved.values())
    shared = dates - adx - defensive
    require(max(adx) == max(defensive) == THROUGH and adx <= dates, "Changed common calendar")
    log = (OBS / "scheduler.log").read_text(encoding="utf-8", errors="replace")
    records = duplicate_dates(log, cal, shared, saved)
    receipts = read_receipts(DEFAULT.parents[1] / "scheduled-mail/private/outbox.sqlite3", cal, shared)
    key = fingerprint([records, receipts])
    require(key == EVIDENCE, "Historical task evidence changed")
    affected = {row[1] for row in records}
    require(all(r[3] and r[4] and r[5] for r in records), "Different outage warning pattern")
    for day, left, right in receipts:
        expected = ([("failed", "process_failed")], [("blocked", "result_unavailable")])
        require((left, right) == (expected if day in affected else ([], [])), "Different receipt pair")
    return {"shared_calendar": len(dates), "both_recorded": len(adx & defensive), "both_missing": len(shared),
            "only_adx_missing": sorted(defensive - adx), "only_defensive_missing": sorted(adx - defensive),
            "without_receipt_pair": sorted(shared - affected), "warning_sessions": len(affected),
            "duplicate_attempts": len(records), "older_dates": dict(Counter(r[2] for r in records)),
            "task_fingerprint": key, "records_changed": 0, "returns_evaluated": False}


if __name__ == "__main__":
    print(json.dumps(audit(), sort_keys=True))
