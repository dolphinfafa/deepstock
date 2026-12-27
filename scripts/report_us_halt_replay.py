"""Recheck the fixed Nasdaq Trader operational pilot from the original read-only receipts."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime
from hashlib import sha256
import json

from deepstock.data.nasdaq_halts import FEED_URL, NEW_YORK, is_stale, parse_halt_feed
from deepstock.data.store import DataStore
from scripts.capture_sec_spacing_supplement import BASE, preserve
from scripts.report_sec_pilot_delivery import (
    AS_OF, DEFAULT_ROOT, END_UTC, LAST, PILOT, START, _read_only, build_report, pin, require,
)

FIRST = "2026-12-07T05:00:00.000000+00:00"
HOME = BASE / "us-halt-pilot-20261227"
GUARDS = dict(online_polls=0, collector_writes=0, holdout_locked=True, outcomes_examined=False,
              historical_delivery_verified=False, trials_run=0,
              strategy_input_approved=False)
COLUMNS = ("halt_key", "IssueSymbol", "IssueName", "Market", "ReasonCode", "HaltDate", "HaltTime",
           "halt_at_et", "PauseThresholdPrice")
RESUME = ("ResumptionDate", "ResumptionQuoteTime", "ResumptionTradeTime",
          "resumption_quote_at_et", "resumption_trade_at_et")


def snapshot(root):
    control = build_report(root, START, LAST, AS_OF)
    require(pin(control) == PILOT and control["consecutive_complete_sessions"] == 14, "Changed closed pilot")
    dates = [date.fromisoformat(r["session"]).strftime("%m/%d/%Y") for r in control["sessions"]]
    marks = ",".join("?" for _ in dates)
    with closing(_read_only(root / "halts.sqlite3")) as db:
        polls = [dict(r) for r in db.execute(
            "SELECT * FROM halt_poll WHERE observed_at_utc>=? AND observed_at_utc<? ORDER BY poll_id",
            (FIRST, END_UTC))]
        records = [list(r) for r in db.execute(
            "SELECT * FROM halt_record WHERE halt_date_source IN (" + marks + ") ORDER BY halt_key", dates)]
        resumes = [list(r)[1:] for r in db.execute(
            "SELECT a.* FROM halt_resumption a JOIN halt_record b USING(halt_key) "
            "WHERE b.halt_date_source IN (" + marks + ") AND a.first_observed_at_utc<? ORDER BY resumption_id",
            (*dates, END_UTC))]
    require(len(polls) == len({p["capture_version"] for p in polls}) == 13154 and len(records) == 1172
            and all(FIRST <= r[9] <= r[10] < END_UTC for r in records), "Incomplete or revised pilot receipts")
    return dates, polls, records, resumes


def decode(capture, row, dates):
    start = datetime.fromisoformat(row["requested_at_utc"])
    seen = datetime.fromisoformat(row["observed_at_utc"])
    http = row["http_status"]
    require(capture["url"] == FEED_URL and http == capture["http_status"]
            and start == datetime.fromisoformat(capture["requested_at"])
            and seen == datetime.fromisoformat(capture["observed_at"])
            and seen >= start and seen.astimezone(NEW_YORK).strftime("%m/%d/%Y") in dates,
            "Unexpected source or receipt time")
    body = capture["body"]
    if row["status"] != "ok":
        require(http is None and row["status"] in {"http_error", "timeout"} and body is None
                and capture["error"] and capture["error"] == row["error"]
                and not (row["item_count"] or row["unparsed_items"] or row["feed_pub_date"] or row["content_sha256"]),
                "Changed failed poll")
        return []
    require(http == 200 and row["error"] is None
            and sha256(body.encode("utf-8", "replace")).hexdigest() == row["content_sha256"], "Changed RSS payload")
    parsed = parse_halt_feed(body)
    published = parsed["feed_pub_date"]
    require(published and published.isoformat() == row["feed_pub_date"] and not is_stale(published, seen)
            and len(parsed["items"]) == row["item_count"] and parsed["unparsed"] == row["unparsed_items"] == 0,
            "Changed counts, freshness or publication")
    return parsed["items"]


def receipt(store, row):
    version = row["capture_version"]
    meta = store.get(version)
    require(meta["id"] == version and meta["provider"] == "NasdaqTrader" and meta["market"] == "US"
            and meta["origin"] == "provider_response" and meta["contract"]["endpoint"] == "tradehalts-rss",
            "Wrong retained capture")
    raw = store.verified_path(meta, "raw").read_bytes()
    require(sha256(raw).hexdigest() == meta["raw_sha256"], "Raw capture changed while reading")
    return json.loads(raw), meta["raw_sha256"]


def observe(item, row, originals, latest, changes, resumes):
    key = item["halt_key"]
    stamp, poll = row["observed_at_utc"], row["poll_id"]
    identity = [item[k] for k in COLUMNS]
    fields = [item[k] for k in RESUME]
    if key not in originals:
        originals[key] = identity + [stamp, stamp, poll, poll]
    else:
        old = originals[key]
        require(old[10] <= stamp and old[12] <= poll, "Out-of-order receipt")
        old[10], old[12] = stamp, poll
    if any(fields[:3]) and latest.get(key) != fields:
        resumes.append([key, *fields, stamp, poll])
        latest[key] = fields
    # A blank after a resumption, or a reason-only change, is also evidence.
    state = [item["ReasonCode"], *fields, pin(identity)]
    history = changes[key]
    if not history or history[-1][2:] != state:
        history.append([poll, stamp, *state])


def verify(root=DEFAULT_ROOT, *, progress=False):
    dates, polls, records, stored = snapshot(root)
    store = DataStore()
    originals, latest, changes = {}, {}, defaultdict(list)
    resumes, attempts = [], []
    counts = Counter()
    for i, row in enumerate(polls, 1):
        value, digest = receipt(store, row)
        batch = decode(value, row, dates)
        attempts.append([row[k] for k in ("poll_id", "requested_at_utc", "observed_at_utc", "status",
                                           "feed_pub_date", "item_count", "content_sha256", "capture_version")] + [digest])
        arrived = set()
        for item in batch:
            if item["HaltDate"] not in dates:
                counts["other_source_dates"] += 1
                continue
            key = item["halt_key"]
            counts["items"] += 1
            counts["same_poll_duplicate"] += int(key in arrived)
            arrived.add(key)
            observe(item, row, originals, latest, changes, resumes)
        if progress and i % 2000 == 0:
            print("verified", i, flush=True)
    require([originals[k] for k in sorted(originals)] == records, "Original halt fields or receipt clocks differ")
    require(resumes == stored, "Original resumption sequence differs")
    states = {k: [v[1], v[3], v[5], v[6], v[7], v[10], v[12]] for k, v in originals.items()}
    summary = dict(polls=len(attempts), statuses=Counter(r[3] for r in attempts), rows=sum(r[5] for r in attempts),
                   distinct_ok=len({r[6] for r in attempts if r[3] == "ok"}), counts=counts, keys=len(states),
                   markets=Counter(r[1] for r in states.values()), updates=len(resumes),
                   transitions=sum(len(ch) - 1 for ch in changes.values()),
                   repeats=sum(len(ch) > 1 for ch in changes.values()),
                   reason_changes=sum(len({v[2] for v in ch}) > 1 for ch in changes.values()))
    return dict(pilot=PILOT, dates=dates, attempts=attempts, states=states, changes=changes, summary=summary,
                polls=pin(polls), records=pin(records), resumptions=pin(resumes), **GUARDS)


def report(*, save=False, progress=False):
    result = verify(progress=progress)
    key = preserve(HOME, "replay", result, save=save)
    return dict(proof=key, **result["summary"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
