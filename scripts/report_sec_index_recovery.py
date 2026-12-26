"""Assess SEC discovery when only the daily index is available. Read the original pilot without writes."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, datetime, timezone
from functools import lru_cache
import json
from pathlib import Path
import re
import sqlite3

from deepstock.data.disclosure_store import DEFAULT_ROOT, parse_utc
from deepstock.data.store import DataStore
from deepstock.strategies.us.sec_events import sessions
from deepstock.strategies.us.sec_events.taxonomy import classify_items, trigger_items
from scripts.report_sec_pilot_delivery import (
    AS_OF, LAST, PILOT, START, build_report, candidates, discovery, first_cut, headers, pin, quantile, require,
    snapshot, verify_sample,
)

EVENT_TIMES = "0b97cb1163437b0cbf340f8225804286216170148bdbe150b720940ffe16e15c"
HEADER_PROOF = "1be817aca1c0ca3ab2ef8a140f15b77d3dc2ce980f920813ba9e06574bef3a36"
DISCOVERY_PROOF = "014cf85e2db578e6314730f5ba9f8b0ff9220e7d45d1c6644b32156fd885f667"


@lru_cache(maxsize=512)
def distance(origin, alternative):
    first, last = sorted((origin, alternative))
    require(sessions.is_xnys_session(first) and sessions.is_xnys_session(last), "Non-session comparison")
    steps = len(sessions.sessions_between(first, last)) - 1
    return steps if origin <= alternative else -steps


def paired(db, first):
    by_channel = defaultdict(dict)
    query = ("SELECT accession,channel,first_observed_at_utc FROM sec_observation "
             "WHERE channel IN ('feed','daily_index') ORDER BY accession,channel")
    for key, channel, receipt in db.execute(query):
        require(channel not in by_channel[key], "Repeated first discovery")
        by_channel[key][channel] = parse_utc(receipt)
    require(by_channel.keys() == first.keys(), "Missing discovery pair")
    for key, values in by_channel.items():
        require("daily_index" in values and min((v, k) for k, v in values.items()) == first[key],
                "Inconsistent discovery or missing daily observation")
    return by_channel


def compare(stored, items, channels):
    public = parse_utc(stored["public"])
    ready = parse_utc(stored["ready"])
    live = date.fromisoformat(stored["session"])
    historical = date.fromisoformat(stored["historical"])
    require(first_cut(ready) == live and public <= ready and stored["channel"] in channels
            and parse_utc(stored["first"]) == channels[stored["channel"]], "Missing live receipt")
    earliest = max(public, channels["daily_index"])
    recovered = first_cut(earliest)
    require(sessions.assign_session(earliest)[0] == recovered, "Recovery calendar disagreement")
    live_cut = sessions.decision_cutoff(live)
    archive_cut = sessions.decision_cutoff(historical)
    public_cut = sessions.decision_cutoff(first_cut(public))
    index_to_live = distance(live, recovered)
    index_to_history = distance(historical, recovered)
    require((earliest < live_cut) == (index_to_live <= 0) and
            (earliest < archive_cut) == (index_to_history <= 0), "Wrong cutoff side")
    require(trigger_items(items) and classify_items(items), "Non-event in the sample")
    return dict(contains_results="2.02" in items, exhibit_item="9.01" in items, primary=classify_items(items),
                triggers=trigger_items(items), form=stored["form"], both="feed" in channels,
                live=stored["session"], historical=stored["historical"], earliest_index=recovered.isoformat(),
                channel=stored["channel"], index_minus_live=index_to_live, index_minus_archive=index_to_history,
                actual_minus_archive=distance(historical, live),
                index_minus_public=distance(first_cut(public), recovered), source=stored["source"],
                public_seconds=(public_cut - ready).total_seconds(), live_seconds=(live_cut - ready).total_seconds(),
                archive_seconds=(archive_cut - ready).total_seconds(),
                index_seconds=(live_cut - earliest).total_seconds(),
                index_archive_seconds=(archive_cut - earliest).total_seconds(),
                discovery_to_index=(channels["daily_index"] - parse_utc(stored["first"])).total_seconds())


def tail(data):
    return dict(n=len(data), minimum=min(data) if data else None, p01=quantile(data, 1), p05=quantile(data, 5),
                median=quantile(data, 50), nonpositive=sum(t <= 0 for t in data))


def profile(rows):
    def dist(key):
        return Counter(str(r[key]) for r in rows)

    return dict(accessions=len(rows), forms=dist("form"), first=dist("channel"), both=sum(r["both"] for r in rows),
                primary=dist("primary"), with_results=sum(r["contains_results"] for r in rows),
                exhibit_item=sum(r["exhibit_item"] for r in rows),
                multiple_triggers=sum(len(r["triggers"]) > 1 for r in rows),
                live_sessions=len({r["live"] for r in rows}),
                sessions_affected=len({r["live"] for r in rows if r["index_minus_live"] > 0}),
                index_vs_actual=dist("index_minus_live"), index_vs_policy=dist("index_minus_archive"),
                index_vs_public=dist("index_minus_public"), actual_vs_policy=dist("actual_minus_archive"),
                seconds={k: tail([r[k] for r in rows]) for k in (
                    "live_seconds", "archive_seconds", "public_seconds", "index_seconds", "index_archive_seconds",
                    "discovery_to_index")})


def receipts(db, store):
    """Key each retained batch by its actual observation, form of index and filing date."""
    times = {}
    sql = ("SELECT DISTINCT capture_version, first_observed_at_utc FROM sec_observation "
           "WHERE channel = 'daily_index' ORDER BY first_observed_at_utc")
    for version, stamp in db.execute(sql):
        raw = store.verified_path(store.get(version), "raw")
        data = json.loads(raw.read_bytes())
        name = data["url"].split("/")[-1]
        found = re.fullmatch(r"(company|form)\.([0-9]{8})\.idx(?:\.gz)?", name)
        time = parse_utc(stamp).astimezone(sessions.NEW_YORK).isoformat()
        require(found and parse_utc(stamp) == parse_utc(data["observed_at"]) and time not in times,
                "Missing or nonunique index receipt")
        times[time] = name
    require(len(times) == 14, "Changed number of daily indexes")
    return times


def by_index(checked, observations):
    """Keep the actual daily index receipt batches. Do not infer the publisher's release time."""
    grouped = defaultdict(list)
    for code, row in checked.items():
        if row["source"] == "stored":
            received = observations[code]["daily_index"].astimezone(sessions.NEW_YORK)
            grouped[received.isoformat()].append(row)
    batches = []
    for stamp, rows in sorted(grouped.items()):
        earliest = {r["earliest_index"] for r in rows}
        require(len(earliest) == 1, "Multiple timing bounds in one index receipt")
        delayed = [r for r in rows if r["index_minus_live"] > 0]
        results = [r for r in rows if r["contains_results"]]
        batches.append(dict(index_received_et=stamp, first_session=next(iter(earliest)), events=len(rows),
                            lag=len(delayed), two=sum(r["index_minus_live"] == 2 for r in rows),
                            policy_lag=sum(r["index_minus_archive"] > 0 for r in rows),
                            results_policy_lag=sum(r["index_minus_archive"] > 0 for r in results),
                            results=len(results), results_lag=sum(r["contains_results"] for r in delayed),
                            results_two=sum(r["contains_results"] and r["index_minus_live"] == 2 for r in rows)))
    return batches


def calculate(db, first, records, replayed, days, index_files):
    observations = paired(db, first)
    all_cases = candidates(db, records, first, replayed)
    require(pin(all_cases) == EVENT_TIMES, "Changed pilot availability")
    official = verify_sample(db, all_cases, replayed, days)
    eligible = {code: r for code, r in all_cases.items() if r["session"] in days and r["reason"] == "included"}
    checked = {code: compare(value, records[code]["items"], observations[code]) for code, value in eligible.items()}
    live = [v for v in checked.values() if v["source"] == "stored"]
    replay = [v for v in checked.values() if v["source"] == "replayed"]
    require(len(live) == 1260 and len(replay) == 14 and official["lag_minutes"] == 30 and
            not official["stop"], "Changed approved sample")
    sub = [v for v in live if v["contains_results"]]
    extras = [v for v in live if not v["contains_results"]]
    primary = [v for v in sub if v["form"] == "8-K"]
    amendments = [v for v in sub if v["form"] == "8-K/A"]
    require(len(primary) + len(amendments) == len(sub) and len(sub) + len(extras) == len(live), "Unreconciled items")
    batches = by_index(checked, observations)
    require(all(r["index_received_et"] in index_files for r in batches), "Cannot attribute index batch")
    batches = [dict(r, index=index_files[r["index_received_et"]]) for r in batches]
    unused = sorted(set(index_files.values()) - {r["index"] for r in batches})
    statuses = Counter(r["source"] + "_" + r["reason"] for code, r in all_cases.items()
                       if r["session"] in days and "2.02" in records[code]["items"])
    require(sum(r["events"] for r in batches) == len(live) and
            sum(r["results"] for r in batches) == statuses["stored_included"] == len(sub),
            "Incomplete daily index attribution")
    return dict(batches=batches, unused=unused, results_status=statuses, observed=profile(live), replay=profile(replay), results=profile(sub),
                original_results=profile(primary), amendments=profile(amendments), other=profile(extras),
                historical_lag_minutes=official["lag_minutes"], status=official["status"],
                evidence=pin(checked), pilot=PILOT, source=EVENT_TIMES, header_only=True, holdout_locked=True,
                evaluations=0, changes=0, outcomes_examined=False)


def report(root=DEFAULT_ROOT, *, progress=False):
    require(datetime.now(timezone.utc).date() >= AS_OF, "Pilot is still open")
    original = build_report(root, START, LAST, AS_OF)
    days = [r["session"] for r in original["sessions"] if r["status"] == "complete"]
    require(pin(original) == PILOT and len(days) == 14, "Different closed observations")
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(Path(root), db)
        store = DataStore()
        first, checks = discovery(db, store)
        receipts_index = receipts(db, store)
        values, extra, header_meta = headers(db, store, progress)
        require(checks["proof"] == DISCOVERY_PROOF and header_meta["proof"] == HEADER_PROOF,
                "Different SEC delivery evidence")
        return calculate(db, first, values, extra, days, receipts_index)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(progress=cli.parse_args().progress), sort_keys=True, allow_nan=False))
