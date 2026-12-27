"""Reconstruct the SEC pilot's amendment links and first-event groups from original, immutable receipts."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date, timedelta
import json
from pathlib import Path
import sqlite3

from deepstock.strategies.us.sec_events import events
from deepstock.strategies.us.sec_events.taxonomy import classify_items, trigger_items
from scripts.report_sec_pilot_delivery import (
    DEFAULT_ROOT, END_UTC, PILOT, DataStore, _read_only, first_cut, history, parse_utc,
    pin, replay, require, sec_edgar, sessions, snapshot, verified,
)
from scripts.report_us_feed_redundancy import GUARDS, TARGET, locked, preserve

ISSUERS = "a177380ff167bcea724b4029b71abd1ddf82901ff69448afb01004867921ab43"
IMPORTED = "c80816614daf4f5c726bf0c7124fe069ef54b98067af433eced0f4bccaf4777e"
OBSERVED = "beb744dfa02650ca9f16f0cd4795ab878380019b291c9909cd9650580f0980c3"
PERIOD = 3
INITIAL = date(2026, 12, 4)


def source(root):
    with closing(_read_only(root / "events.sqlite3")) as original:
        links = [dict(r) for r in original.execute(
            "SELECT * FROM sec_amendment_link WHERE linked_at_utc < ? ORDER BY accession,cik", (END_UTC,))]
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(root, db)
        rows = [dict(r) for r in db.execute("SELECT * FROM sec_event ORDER BY assigned_at_utc,accession,cik")]
        files = {r["accession"]: dict(r) for r in db.execute("SELECT * FROM sec_filing ORDER BY accession")}
    require(pin(links) == IMPORTED and pin(rows) == OBSERVED and len(files) == 3155, "Pilot rows changed")
    return files, links, rows


def facts(db, files, headers, parties, *, progress=False):
    """Keep the original parse state. Read periods and acceptance directly from the retained headers."""
    store = DataStore()
    output = {}
    require(files.keys() == headers.keys() == parties.keys(), "Disconnected filing evidence")
    for i, (code, filing) in enumerate(files.items(), 1):
        original = parties[code]
        header = headers[code]
        raw, checksum, url = replay._load_capture(db, store, header["header_capture_version"], code)
        parsed = sec_edgar.parse_filing_header(raw["body"], code)
        require(checksum == original["evidence"] == header["capture_raw_sha256"] and url == header["header_url"]
                and header["filer_ciks"] == original["filers"] and parsed["items"] == header["items"]
                and parsed["status"] == header["replay_status"] and parsed["form"] == filing["form"]
                and (filing["status"] == "complete") == (original["header"] == "stored"), "Changed raw evidence")
        if filing["status"] != "complete":
            require(filing["status"] == "unparsed" and not original["linked"], "Live links for failed header")
            continue
        require(filing["period_of_report"] == parsed["period_of_report"]
                and filing["filed_date"] == parsed["filed_date"]
                and filing["is_amendment"] == int(parsed["is_amendment"])
                and json.loads(filing["items_json"]) == parsed["items"]
                and classify_items(parsed["items"]) == filing["event_type"]
                and parse_utc(filing["updated_at_utc"]) >= parse_utc(header["captured_at_utc"]),
                "Stored document facts changed")
        output[code] = dict(filers=original["filers"], period=parsed["period_of_report"],
                            form=parsed["form"], accepted=filing["acceptance_at_utc"],
                            public=filing["sec_public_at_utc"], details=filing["details_available_at_utc"],
                            parsed=filing["updated_at_utc"], items=parsed["items"], kind=filing["event_type"],
                            amendment=bool(filing["is_amendment"]), sample=original["sample"])
        if progress and i % 1000 == 0:
            print("periods", i, flush=True)
    require(len(output) == 3116, "Changed original completion set")
    return output


def candidates(current, originals, at):
    """No inferred historical parents and no linkage using an unseen original."""
    if not current["period"]:
        return "no_period_of_report", []
    ref = set(current["items"]) - {"7.01", "9.01"}
    keys = []
    for key, earlier in originals:
        if (not earlier["amendment"] and current["period"] == earlier["period"]
                and ref.intersection(earlier["items"])
                and parse_utc(earlier["accepted"]) <= parse_utc(current["accepted"])
                and (not at or parse_utc(earlier["parsed"]) <= at)):
            keys.append(key)
    label = "cik_item_period" if len(keys) == 1 else "ambiguous_original" if keys else "original_not_found"
    return label, sorted(keys)


def qualify(info):
    return info["kind"] is not None and info["form"] in history.EVENT_FORMS


def links(values, stored):
    by_filer = defaultdict(list)
    expected = set()
    for key, entry in values.items():
        for c in entry["filers"]:
            if not entry["amendment"]:
                by_filer[c].append((key, entry))
            elif qualify(entry):
                expected.add((key, c))
    results = {}
    for row in stored:
        key, c = row["accession"], row["cik"]
        require((key, c) in expected and (key, c) not in results, "Missing or duplicated amendment")
        record = values[key]
        linked = parse_utc(row["linked_at_utc"])
        require(parse_utc(record["parsed"]) <= linked, "Link before parse")
        label, original = candidates(record, by_filer[c], linked)
        final, at_end = candidates(record, by_filer[c], None)
        parent = original[0] if len(original) == 1 else None
        require(label == row["rule"] and parent == row["original_accession"], "Different amendment link")
        public_later = [k for k in original if parse_utc(values[k]["public"]) > linked]
        results[key, c] = dict(key=key, cik=c, rule=label, original=parent, choices=original,
                               completed=final, later=at_end, unreleased=public_later,
                               kind=record["kind"], sample=record["sample"])
    require(results.keys() == expected, "Incomplete amendment check")
    return results


def stamp(t):
    return parse_utc(t).astimezone(sessions.NEW_YORK).date()


def elapsed(start, end):
    require(start <= end, "Inverted EDGAR dates")
    return sum(sessions.is_edgar_business_day(start + timedelta(days=n)) for n in range(1, (end - start).days+1))


def anchor(rows, order):
    """Model insertion, public-time and earliest availability order. Only strictly earlier public times count."""
    require(order in ("assigned", "public", "ready") and events.CLUSTER_WINDOW_DAYS == PERIOD,
            "Unapproved cluster definition")
    groups = defaultdict(list)
    counts = Counter((r["cik"], r["kind"], r[order]) for r in rows if not r["amendment"])
    public = Counter((r["cik"], r["kind"], r["public"]) for r in rows if not r["amendment"])
    output = {}
    for r in sorted(rows, key=lambda x: (parse_utc(x[order]), x["key"], x["cik"])):
        k = r["key"], r["cik"]
        require(k not in output, "Duplicate event identity")
        day = stamp(r["public"])
        code = (r["cik"], r["kind"])
        existing = groups[code]
        prior = [t for t in existing if parse_utc(t["public"]) < parse_utc(r["public"])
                 and elapsed(stamp(t["public"]), day) <= PERIOD] if not r["amendment"] else []
        first = not prior and not r["amendment"]
        output[k] = dict(first=first, parents=sorted(x["key"] for x in prior),
                         tied=counts[code + (r[order],)] > 1 or public[code + (r["public"],)] > 1,
                         left=not r["amendment"] and (day < INITIAL or elapsed(INITIAL, day) < PERIOD))
        if first:
            existing.append(r)
    return output

def read_events(records, amendments, actual, cases):
    expected = {(code, c) for code, entry in records.items() if qualify(entry) for c in entry["filers"]
                if not entry["amendment"] or not amendments[code, c]["original"]}
    results = []
    for row in actual:
        key, c = row["accession"], row["cik"]
        require((key, c) in expected and key in cases, "Unexpected live event")
        expected.remove((key, c))
        v = records[key]
        case = cases[key]
        ready = max(parse_utc(row[k]) for k in ("first_observed_at_utc", "details_available_at_utc", "sec_public_at_utc"))
        public, time = parse_utc(v["public"]), parse_utc(row["assigned_at_utc"])
        day, prior, timing = sessions.assign_session(ready)
        require(public == parse_utc(case["public"]) == parse_utc(row["sec_public_at_utc"])
                and parse_utc(row["details_available_at_utc"]) == parse_utc(v["details"]) == parse_utc(case["details"])
                and parse_utc(row["first_observed_at_utc"]) == parse_utc(case["first"])
                and ready == parse_utc(row["availability_at_utc"]) == parse_utc(case["ready"])
                and day == first_cut(ready) and day.isoformat() == row["session_date"] == case["session"]
                and case["public_day"] == first_cut(public).isoformat() == row["public_session_date"]
                and time >= parse_utc(v["parsed"]) >= parse_utc(v["details"])
                and timing == row["timing"] and case["channel"] == row["first_channel"]
                and row["event_type"] == v["kind"] and row["items"] == ",".join(trigger_items(v["items"])),
                "Wrong availability or event attribution")
        if v["amendment"]:
            label = "amendment_only"
        elif row["first_channel"] == "daily_index":
            label = "recovered_late"
        elif first_cut(public) != day:
            label = "late_observed"
        else:
            label = timing
        require(row["bucket"] == label and row["cluster_first"] in (0, 1), "Changed event category")
        tags = [i for i in ("2.02", "5.02") if i in v["items"]]
        results.append(dict(key=key, cik=c, public=public.isoformat(), assigned=time.isoformat(),
                            ready=ready.isoformat(), amendment=v["amendment"], kind=v["kind"],
                            bucket=label, sample=v["sample"], original=bool(row["cluster_first"]), tags=tags,
                            preassigned=time < ready, session=day.isoformat(), before_cut=time < sessions.decision_cutoff(day)))
    require(not expected, "Missing live issuer link")
    return results


def reconcile(rows):
    checks = {order: anchor(rows, order) for order in ("assigned", "public", "ready")}
    for row in rows:
        key = row["key"], row["cik"]
        row["checks"] = {name: values[key] for name, values in checks.items()}
        prior = row["checks"]["assigned"]
        row["tied"] = any(v["tied"] for v in row["checks"].values())
        require(prior["first"] == row["original"], "Different assigned-order first")
        row["changes"] = [order for order in ("ready", "public") if
                          prior["parents"] != row["checks"][order]["parents"]]
    return rows


def summary(rows):
    groups = Counter(r["bucket"] for r in rows)
    return dict(links=len(rows), filings=len({r["key"] for r in rows}), issuers=len({r["cik"] for r in rows}),
                first=sum(r["original"] for r in rows), filings_first=len({r["key"] for r in rows if r["original"]}),
                subsequent=sum(not r["amendment"] and not r["original"] for r in rows), buckets=groups,
                by_kind=Counter(r["kind"] for r in rows), before_ready=sum(r["preassigned"] for r in rows),
                after_decision=sum(not r["before_cut"] for r in rows), same_clock=sum(r["tied"] for r in rows),
                multiple=sum(len(r["checks"]["assigned"]["parents"]) > 1 for r in rows),
                changed=Counter(x for r in rows for x in r["changes"]),
                changed_first=Counter(x for r in rows for x in r["changes"]
                                      if r["checks"][x]["first"] != r["original"]),
                left=sum(r["checks"]["assigned"]["left"] for r in rows),
                left_first=sum(r["checks"]["assigned"]["left"] and r["original"] for r in rows))


def report(root=DEFAULT_ROOT, *, save=False, progress=False):
    files, old, events_ = source(root)
    findings, days, cases, headers, _ = verified(root, progress=progress)
    require(findings["pilot"] == PILOT and len(days) == 14, "Pilot history changed")
    parties = locked(TARGET / "issuers", ISSUERS)["observations"]
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(root, db)
        known = facts(db, files, headers, parties, progress=progress)
    changes = links(known, old)
    rows = reconcile(read_events(known, changes, events_, cases))
    sample = [r for r in rows if r["sample"] == "included"]
    results = dict(all=summary(rows), included=summary(sample))
    for tag in ("2.02", "5.02", "both"):
        results[tag] = summary([r for r in sample if tag in r["tags"] or (tag == "both" and len(r["tags"]) == 2)])
    results["amendments"] = dict(links=len(changes), forms=Counter(v["form"] for v in files.values() if v["is_amendment"]),
                                 samples=Counter(r["sample"] or "linked" for r in changes.values()),
                                 rules=Counter(r["rule"] for r in changes.values()),
                                 by_type=Counter(r["kind"] for r in changes.values() if not r["original"]),
                                 changed=sum(r["later"] != r["choices"] for r in changes.values()),
                                 unreleased=sum(bool(r["unreleased"]) for r in changes.values()))
    output = dict(sources=[PILOT, ISSUERS, IMPORTED, OBSERVED], links=list(changes.values()), events=rows,
                  periods=pin(known), summary=results, **GUARDS)
    proof = preserve(TARGET, "groups", output, save=save)
    return dict(proof=proof, **results, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
