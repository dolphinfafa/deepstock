"""Read-only verification of the 14 closed SEC pilot sessions, header receipts and A4 delays."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sqlite3

from deepstock.data import sec_edgar
from deepstock.data.disclosure_store import DEFAULT_ROOT, first_observation, parse_utc
from deepstock.data.store import DataQualityError, DataStore
from deepstock.strategies.us.sec_events import history, replay, sessions
from deepstock.strategies.us.sec_events.taxonomy import classify_items
from scripts.report_us_event_logs import _read_only, build_report

START = date(2026, 12, 7)
LAST = date(2026, 12, 24)
AS_OF = date(2026, 12, 26)
END_UTC = "2026-12-25T05:00:00.000000+00:00"
PILOT = "ea14aab49f6fe9c331ce75bf6978853f026d047072a5a6bef14c69b4ba3d1151"
FILES = "5b1c3b5b971d2947174210f3751b2bad6f7af9c45613e7fa3633643ef9c0855a"
OBSERVATIONS = "a28cf8111ac7bb47bbfede783f10108e45110c3177431bc305b022860d2cb03b"
EVENTS = "dab7db3f2e1cf720b591afebe5393a6597c62c0c02141c8b335e3997b32f3662"
FLOOR = timedelta(minutes=30)


def require(ok, message):
    if not ok:
        raise DataQualityError(message)


def pin(x):
    raw = json.dumps(x, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()
    return sha256(raw).hexdigest()


def snapshot(root, db):
    """Copy just the pilot observations needed for the original window. Index the memory copy only."""
    with closing(_read_only(root / "events.sqlite3")) as source:
        for name, predicate in (
            ("sec_observation", "first_observed_at_utc < ?"),
            ("sec_event", "assigned_at_utc < ?"),
            ("sec_filing", "created_at_utc < ?"),
            ("sec_filing_party", "accession IN (SELECT accession FROM sec_filing WHERE created_at_utc < ?)"),
        ):
            sql = "SELECT * FROM " + name + " WHERE " + predicate
            cursor = source.execute(sql, (END_UTC,))
            columns = [v[0] for v in cursor.description]
            require(all(re.fullmatch("[a-z_]+", c) for c in columns), "Unexpected column name")
            db.execute("CREATE TABLE " + name + "(" + ",".join(columns) + ")")
            db.executemany("INSERT INTO " + name + " VALUES(" + ",".join("?" for _ in columns) + ")", cursor)
            db.execute("CREATE INDEX " + name + "_idx ON " + name + "(accession)")
        first = history.live_start(source)
        require(first == datetime.fromisoformat("2026-12-07T10:55:04.962879+00:00"), "Changed pilot start")
        db.execute("CREATE TABLE sec_feed_poll(observed_at_utc,status)")
        db.executemany("INSERT INTO sec_feed_poll VALUES(?, ?)",
                       source.execute("SELECT observed_at_utc,status FROM sec_feed_poll WHERE status = 'ok' "
                                      "ORDER BY observed_at_utc LIMIT 1"))
    db.commit()
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only = ON")
    checks = (
        ("SELECT accession,form,acceptance_at_utc,details_available_at_utc,status,header_capture_version "
         "FROM sec_filing ORDER BY accession", FILES),
        ("SELECT accession,channel,first_observed_at_utc,capture_version FROM sec_observation "
         "ORDER BY accession,channel", OBSERVATIONS),
        ("SELECT accession,cik,session_date,sec_public_at_utc,first_observed_at_utc,first_channel,"
         "details_available_at_utc,availability_at_utc,public_session_date,timing,bucket "
         "FROM sec_event ORDER BY accession,cik", EVENTS),
    )
    for sql, expected in checks:
        require(pin([list(r) for r in db.execute(sql)]) == expected, "Pilot evidence or metadata changed")


def unpack(payload, endpoint, channel):
    """The first receipt must contain the very same accession and have the recorded timestamp."""
    require(payload["http_status"] == 200, "Original response was not successful")
    if channel == "feed":
        require(endpoint == "current-8k-atom" and payload["url"] == sec_edgar.CURRENT_FEED_URL, "Wrong feed receipt")
        records = sec_edgar.parse_current_feed(payload["body"])["entries"]
    else:
        name = payload["url"].split("/")[-1]
        match = re.fullmatch(r"(company|form)\.([0-9]{8})\.idx(\.gz)?", name)
        require(channel == "daily_index" and match and endpoint == "daily-" + match[1] + "-index",
                "Wrong daily index")
        url = sec_edgar.daily_index_url(date.fromisoformat(match[2]), match[1], compressed=bool(match[3]))
        require(payload["url"] == url, "Unexpected index host or quarter")
        dataset = sec_edgar.parse_daily_form_index(payload["body"])
        require(dataset["header_found"] and dataset["separator_found"], "Missing daily index structure")
        records = dataset["rows"]
    return {(r["accession"], r["form"]) for r in records if sessions.is_8k_family(r["form"])}


def discovery(db, store):
    batches = defaultdict(list)
    for r in db.execute("SELECT * FROM sec_observation WHERE channel != 'header' ORDER BY accession,channel"):
        batches[r["capture_version"]].append((r["accession"], r["channel"], parse_utc(r["first_observed_at_utc"])))
    readings = defaultdict(list)
    captures, rows = Counter(), Counter()
    forms = {r[0]: r[1] for r in db.execute("SELECT accession,form FROM sec_filing")}
    checks = []
    for version, group in sorted(batches.items()):
        manifest = store.get(version)
        payload = json.loads(store.verified_path(manifest, "raw").read_bytes())
        require(manifest["provider"] == manifest["contract"]["provider"] == "SEC"
                and manifest["origin"] == "provider_response", "Unexpected source")
        timestamp = parse_utc(payload["observed_at"])
        channel = group[0][1]
        found = unpack(payload, manifest["contract"]["endpoint"], channel)
        for code, name, stamp in group:
            require(name == channel and stamp == timestamp and (code, forms[code]) in found, "Unverified discovery entry")
            readings[code].append((timestamp, channel))
        captures[channel] += 1
        rows[channel] += len(group)
        checks.append((version, manifest["raw_sha256"], channel, timestamp.isoformat(), len(group)))
    first = {key: min(v) for key, v in readings.items()}
    for code, value in first.items():
        require(value == first_observation(db, code), "Different first discovery")
    return first, dict(receipts=captures, entries=rows, forms=Counter(forms.values()), earliest=Counter(c for _, c in first.values()), proof=pin(checks))


def headers(db, store, progress=False):
    out, checks, counts, extra = {}, [], Counter(), []
    for i, f in enumerate(db.execute("SELECT * FROM sec_filing ORDER BY accession"), 1):
        code = f["accession"]
        record = replay._replay_entry(db, store, code)
        status = record["replay_status"]
        counts[f["status"] + "_" + status] += 1
        if f["status"] == "complete":
            require(status == "complete" and record["form"] == f["form"]
                    and sessions.parse_acceptance(record["acceptance_raw"]) == parse_utc(f["acceptance_at_utc"])
                    and parse_utc(f["details_available_at_utc"]) == parse_utc(record["captured_at_utc"]),
                    "Retained header differs from stored filing")
        else:
            require(f["status"] == "unparsed", "Unexpected outstanding header")
            extra.append(record)
        out[code] = record
        checks.append([code, record["header_capture_version"], record["capture_raw_sha256"],
                       record["captured_at_utc"], status, record.get("acceptance_raw")])
        if progress and i % 500 == 0:
            print("headers", i, flush=True)
    require(len(out) == 3155 and len(extra) == 39, "Wrong live filing set")
    return out, extra, dict(counts=counts, proof=pin(checks))


def first_cut(value):
    """Independent date search, including a timestamp exactly on the cutoff."""
    day = value.astimezone(sessions.NEW_YORK).date()
    for offset in range(14):
        candidate = day + timedelta(days=offset)
        if sessions.is_xnys_session(candidate) and value < sessions.decision_cutoff(candidate):
            return candidate
    raise DataQualityError("No following decision day")


def clocks(public, accepted, seen, details):
    require(all(v.utcoffset() == timedelta(0) for v in (public, accepted, seen, details)), "Expected UTC receipts")
    ready = max(seen, details)
    actual = max(ready, public)
    delayed = max(public, accepted + FLOOR)
    session, _, timing = sessions.assign_session(actual)
    require(session == first_cut(actual) and public >= accepted, "Incorrect live decision day")
    later = first_cut(delayed)
    return dict(public=public.isoformat(), first=seen.isoformat(), details=details.isoformat(),
                ready=actual.isoformat(), session=session.isoformat(), public_day=first_cut(public).isoformat(),
                historical=later.isoformat(), timing=timing,
                day_comparison="same" if later == session else "receipt_earlier" if session < later else "receipt_later",
                lag=(ready - accepted).total_seconds() / 60,
                discovery_seconds=(seen - accepted).total_seconds(), header_seconds=(details - seen).total_seconds())


def verify_live(entries, result, channel):
    for r in entries:
        require((r["session_date"], r["public_session_date"], r["first_channel"], r["timing"]) ==
                (result["session"], result["public_day"], channel, result["timing"]), "Changed live clock")
        for label, field in (("public", "sec_public_at_utc"), ("details", "details_available_at_utc"),
                             ("first", "first_observed_at_utc"), ("ready", "availability_at_utc")):
            require(parse_utc(result[label]) == parse_utc(r[field]), "Inconsistent stored assignment")


def candidates(db, files, retrieved, replays):
    observed = defaultdict(list)
    for row in db.execute("SELECT * FROM sec_event ORDER BY accession,cik"):
        observed[row["accession"]].append(row)
    require(len(observed) == 1410 and sum(map(len, observed.values())) == 1427 and set(files) == set(retrieved),
            "Coverage changed")
    start = history.live_start(db)
    include = {r["accession"] for r in replays if r["replay_status"] == "complete"
               and r["form"] in history.EVENT_FORMS and classify_items(r["items"]) is not None}
    require(not include.intersection(observed), "Replay double counting")
    out = {}
    for code in sorted(set(observed) | include):
        header = files[code]
        require(header["form"] in history.EVENT_FORMS and header["replay_status"] == "complete",
                "Unexpected complete event form")
        accepted = sessions.parse_acceptance(header["acceptance_raw"])
        public = sessions.sec_public_at(accepted, header["form"])
        seen, channel = retrieved[code]
        details = parse_utc(header["captured_at_utc"])
        timing = clocks(public, accepted, seen, details)
        verify_live(observed.get(code, []), timing, channel)
        reason = "deferred" if public != accepted else "startup" if accepted < start else "included"
        out[code] = dict(timing, reason=reason, source="replayed" if code in include else "stored",
                         channel=channel, issuer_links=len(observed.get(code, ())), form=header["form"])
    return out


def quantile(values, q):
    ordered = sorted(values)
    if not ordered:
        return None
    pos, num = divmod((len(values) - 1) * q, 100)
    return (ordered[pos] * (100 - num) + ordered[min(pos + 1, len(ordered) - 1)] * num) / 100


def describe(values):
    return {"n": len(values), "p50": quantile(values, 50), "p95": quantile(values, 95),
            "p99": quantile(values, 99), "max": max(values) if values else None}


def cutoff_changes(rows):
    """Explain which timestamp first missed 09:00. Never promote a replay to an observed live decision."""
    results = Counter()
    for r in rows:
        if r["public_day"] < r["session"]:
            bound = sessions.decision_cutoff(date.fromisoformat(r["public_day"]))
            results["discovery_late" if parse_utc(r["first"]) >= bound else "header_late"] += 1
        if r["session"] < r["historical"]:
            cutoff = sessions.decision_cutoff(date.fromisoformat(r["session"]))
            require(parse_utc(r["ready"]) < cutoff <= parse_utc(r["public"]) + FLOOR,
                    "Inconsistent effect of the allowance")
            results["earlier_" + r["form"]] += 1
    return results


def timing_summary(rows):
    return dict(ready_minutes=describe([x["lag"] for x in rows]),
                observed_seconds=describe([x["discovery_seconds"] for x in rows]),
                header_after_discovery_seconds=describe([x["header_seconds"] for x in rows]),
                channel=Counter(r["channel"] for r in rows), form=Counter(r["form"] for r in rows),
                above_floor=sum(r["lag"] > 30 for r in rows), negative_lag=sum(r["lag"] < 0 for r in rows),
                decision=Counter(r["day_comparison"] for r in rows), cutoff=cutoff_changes(rows),
                actual_after_public_day=sum(r["public_day"] < r["session"] for r in rows))


def verify_sample(db, all_cases, replays, dates):
    official = history.lag_from_live(db, dates, replay=replays)
    require(official["status"] == "calibrated", "Insufficient retained A4 evidence")
    sample = [r for r in all_cases.values() if r["session"] in dates]
    active = [r for r in sample if r["reason"] == "included"]
    subsets = {"stored": [r for r in active if r["source"] == "stored"],
               "replay": [r for r in active if r["source"] == "replayed"], "with_replay": active}
    stats = {}
    for key, rows in subsets.items():
        stats[key] = timing_summary(rows)
        for metric, val in stats[key]["ready_minutes"].items():
            ref = official[key][metric]
            require(val == ref or (ref is not None and val is not None and math.isclose(val, ref, abs_tol=1e-9)),
                    "A4 replication differs")
    lag = max(30, *(math.ceil(stats[k]["ready_minutes"]["p99"]) for k in ("stored", "with_replay")))
    require(lag == official["lag_minutes"] and (lag > 120) == official["stop"], "Wrong operational lag or stop")
    by_channel = {name: timing_summary([x for x in active if x["channel"] == name])
                  for name in ("feed", "daily_index")}
    return dict(sessions=len(dates), end=dates[-1], links=sum(x["issuer_links"] for x in sample),
                status=Counter(x["source"] + "_" + x["reason"] for x in sample),
                by_channel=by_channel, summary=stats, lag_minutes=lag, stop=official["stop"])


def verified(root=DEFAULT_ROOT, *, progress=False):
    """Keep the two closed-window checks together. Do not export the underlying filing data."""
    require(datetime.now(timezone.utc).date() >= AS_OF, "The fixed window has not closed")
    original = build_report(root, START, LAST, AS_OF)
    require(pin(original) == PILOT and original["consecutive_complete_sessions"] == 14,
            "Wrong complete pilot sessions or reconciliation")
    days = [s["session"] for s in original["sessions"] if s["status"] == "complete"]
    require(days[-2:] == ["2026-12-23", "2026-12-24"], "Changed complete window")
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(Path(root), db)
        store = DataStore()
        first, feeds = discovery(db, store)
        values, extra, raw = headers(db, store, progress)
        require(raw["proof"] == "1be817aca1c0ca3ab2ef8a140f15b77d3dc2ce980f920813ba9e06574bef3a36"
                and feeds["proof"] == "014cf85e2db578e6314730f5ba9f8b0ff9220e7d45d1c6644b32156fd885f667",
                "Changed source receipts")
        cases = candidates(db, values, first, extra)
        require(pin(cases) == "0b97cb1163437b0cbf340f8225804286216170148bdbe150b720940ffe16e15c",
                "Changed retained timing cases")
        prior = verify_sample(db, cases, extra, days[:-1])
        now = verify_sample(db, cases, extra, days)
        findings = dict(first=feeds, headers=raw, original=prior, extended=now, evidence=pin(cases),
                        pilot=PILOT, changes=0, holdout_locked=True, evaluations=0, outcomes_examined=False)
        stored = defaultdict(list)
        for code, kind, triggers in db.execute("SELECT accession,event_type,items FROM sec_event ORDER BY accession,cik"):
            stored[code].append((kind, triggers))
        return findings, days, cases, values, stored


def report(root=DEFAULT_ROOT, *, progress=False):
    return verified(root, progress=progress)[0]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(progress=cli.parse_args().progress), sort_keys=True, allow_nan=False))
