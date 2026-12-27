"""Recover all SEC Atom broadcasts, including failures, from the fixed operating sample."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from xml.etree.ElementTree import ParseError

from deepstock.data import sec_edgar
from deepstock.data.store import DataStore
from scripts.report_sec_pilot_delivery import (
    AS_OF, DEFAULT_ROOT, END_UTC, LAST, PILOT, START, _read_only, build_report, parse_utc, pin, require, snapshot,
)
from scripts.report_us_halt_presence import append
from scripts.report_us_halt_replay import FIRST, GUARDS, HOME, preserve

POLL_ROWS = "113f8a55e232d96c0d3a55bef0d5cb097b06db5cdded93a4e428b2af47dd69a3"
TARGET = HOME.parent / "us-feed-clocks-20261227"


def closed(root):
    control = build_report(root, START, LAST, AS_OF)
    require(pin(control) == PILOT and control["consecutive_complete_sessions"] == 14, "Different pilot census")
    with closing(_read_only(root / "events.sqlite3")) as db:
        rows = [dict(r) for r in db.execute(
            "SELECT * FROM sec_feed_poll WHERE observed_at_utc>=? AND observed_at_utc<? ORDER BY poll_id",
            (FIRST, END_UTC))]
    require(len(rows) == len({r["capture_version"] for r in rows}) == 13562 and pin(rows) == POLL_ROWS,
            "Different closed feed receipts")
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(root, db)
        channels = {(k, c): [t, v] for k, c, t, v in db.execute(
            "SELECT accession,channel,first_observed_at_utc,capture_version FROM sec_observation "
            "WHERE channel IN ('feed','daily_index')")}
        filings = {k: [f, t] for k, f, t in db.execute("SELECT accession,form,created_at_utc FROM sec_filing")}
    require(len(filings) == 3155 and Counter(c for _, c in channels)["feed"] == 3051, "Wrong discovery cohort")
    return rows, channels, filings


def read(row, store):
    version = row["capture_version"]
    meta = store.get(version)
    require(meta["id"] == version and meta["provider"] == meta["contract"]["provider"] == "SEC"
            and meta["origin"] == "provider_response" and meta["market"] == "US"
            and meta["contract"]["endpoint"] == "current-8k-atom", "Wrong capture source")
    raw = store.verified_path(meta, "raw").read_bytes()
    require(sha256(raw).hexdigest() == meta["raw_sha256"], "Changed raw bytes")
    return json.loads(raw), meta["raw_sha256"]


def parse(row, value):
    require(value["url"] == sec_edgar.CURRENT_FEED_URL and value["http_status"] == row["http_status"]
            and parse_utc(value["observed_at"]) == parse_utc(row["observed_at_utc"]), "Changed receipt clock or URL")
    body = value["body"]
    status, entries, unparsed, error = "ok", [], 0, None
    if value["http_status"] is None:
        require(body is None and value["error"], "Unexpected failed SEC response")
        error = value["error"].split(":", 1)[0] + " for current-8k-atom"
        status = "timeout" if "Timeout" in error else "http_error"
    else:
        require(value["http_status"] == 200 and body, "Unexpected HTTP response")
        try:
            data = sec_edgar.parse_current_feed(body)
        except sec_edgar.StructureError as exc:
            status, error = "invalid_structure", str(exc)[:500]
        except (sec_edgar.UnsafeXml, ParseError) as exc:
            status, error = "parse_error", str(exc)[:500]
        else:
            entries, unparsed = data["entries"], data["unparsed"]
    require((status, error, len(entries), unparsed) == (row["status"], row["error"], row["entries"],
                                                      row["unparsed_entries"])
            and unparsed == 0 and bool(entries) == (status == "ok") and len(entries) in (0, 100),
            "Different status, parse or entry count")
    return entries


def reconcile(channels, filings, runs, attempts, success):
    feed = {k: v for (k, c), v in channels.items() if c == "feed"}
    daily = {k: v for (k, c), v in channels.items() if c == "daily_index"}
    require(feed.keys() == runs.keys() and feed.keys() | daily.keys() == filings.keys(), "Unexpected filing source")
    first, results = Counter(), {}
    for accession, (form, created) in sorted(filings.items()):
        observations = {c: v[0] for c, sources in (("feed", feed), ("daily_index", daily))
                        if (v := sources.get(accession))}
        require(len(set(observations.values())) == len(observations) and created == min(observations.values()),
                "Tied or changed first discovery")
        source = min(observations, key=observations.get)
        if accession in runs:
            before = attempts[success[runs[accession][0][0]]]
            require([before[1], before[6]] == feed[accession], "Earlier broadcast differs from recorded first sighting")
            if source == "feed":
                first[before[0]] += 1
        results[accession] = dict(form=form, observed=observations, first=source, runs=runs.get(accession, []))
    require(all(first[r[0]] == r[4] for r in attempts), "Discovery counts do not balance per poll")
    return results


def index(root, *, progress=False):
    rows, channels, filings = closed(root)
    attempts, success, runs = [], [], defaultdict(list)
    duplicate, counts = 0, Counter()
    store = DataStore()
    for i, row in enumerate(rows):
        capture, digest = read(row, store)
        entries = parse(row, capture)
        stamp, poll, status = row["observed_at_utc"], row["poll_id"], row["status"]
        require(not attempts or (poll > attempts[-1][0] and parse_utc(stamp) > parse_utc(attempts[-1][1])),
                "SEC polls out of order")
        checked = set()
        for entry in entries:
            code = entry["accession"]
            require(code in filings and filings[code][0] == entry["form"], "Unreconciled original filing")
            if code in checked:
                duplicate += 1
                continue
            append(runs[code], len(success))
            checked.add(code)
        if entries:
            success.append(i)
        counts[status] += 1
        attempts.append([poll, stamp, status, len(entries), row["new_accessions"], digest, row["capture_version"]])
        if progress and (i + 1) % 2000 == 0:
            print("verified", i + 1, flush=True)
    cases = reconcile(channels, filings, runs, attempts, success)
    total = sum(b - a + 1 for v in runs.values() for a, b in v)
    require(total + duplicate == sum(v[3] for v in attempts) == 1347500 and len(success) == 13475,
            "Unexpected SEC feed total")
    interruptions = sum(len(v) - 1 for v in runs.values())
    summary = dict(calls=len(attempts), status=counts, entries=total + duplicate, repeated_in_poll=duplicate,
                   unique=len(runs), starts=len(runs) + interruptions, interruptions=interruptions,
                   incomplete_runs=sum(len(v) > 1 for v in runs.values()), last_count=sum(
                       v[-1][1] == len(success) - 1 for v in runs.values()),
                   single_receipt=sum(v == [[v[0][0], v[0][0]]] for v in runs.values()),
                   first_channel=Counter(c["first"] for c in cases.values()),
                   channels=Counter("+".join(sorted(c["observed"])) for c in cases.values()))
    return dict(pilot=PILOT, source=POLL_ROWS, attempts=attempts, success=success,
                discoveries=cases, summary=summary, **GUARDS)


def report(root=DEFAULT_ROOT, *, save=False, progress=False):
    data = index(root, progress=progress)
    proof = preserve(TARGET, "polls", data, save=save)
    return dict(proof=proof, **data["summary"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
