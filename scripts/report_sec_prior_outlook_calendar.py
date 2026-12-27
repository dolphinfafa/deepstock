"""Rebuild the complete preceding 150-day results windows of the eight SEC intersections from private originals."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json

from deepstock.data.store import digest
from deepstock.strategies.us.sec_events import sessions
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_amendment_calendar import ARCHIVE_CHECKS, HISTORY, OUTPUT, SOURCE, metadata, timed
from scripts.report_sec_other_exhibits import PILOT
from scripts.report_sec_prior_metadata import EVENTS, LAG, locked, pin, require, select
from scripts.report_sec_release_window import comparison, observations
from scripts.report_sec_timely_reconciliation import SAFETY, summarize


TIMING = "0eccc2f610dc5e520f67dcf5869170e80f6214f5a8632f2f362852d2724443a5"
CASES = (65, 95, 120, 121, 124, 129, 186, 188)
FOLDER = OUTPUT / "prior-outlook"
LIMIT = 150


def search(rows, event, stamp, minute):
    """Classify all prior results and amendments independently of any forward metric."""
    target = date.fromisoformat(event["filed"])
    require(LAG == timedelta(minutes=30) and stamp.utcoffset() == timedelta(0) == minute.utcoffset()
            and "2.02" in event["items"] and event["form"] == "8-K"
            and event["accepted"] == stamp.isoformat() and stamp.astimezone(sessions.NEW_YORK).date() <= target,
            "Incorrect event time or results item")
    checked = []
    for r in rows:
        if r["form"] not in ("8-K", "8-K/A") or r["accession"] == event["accession"]:
            continue
        distance = (target - date.fromisoformat(r["filed"])).days
        results = "2.02" in r["items"]
        if not (0 <= distance <= LIMIT and (results or r["form"] == "8-K/A")):
            continue
        accepted = datetime.fromisoformat(r["accepted"])
        require(accepted.utcoffset() == timedelta(0) and r["cik"] == event["cik"], "Different issuer or clock")
        ready = max(accepted + LAG, sessions.sec_public_at(accepted, "8-K"))
        filed = date.fromisoformat(r["filed"])
        valid = (distance > 0 and filed < stamp.astimezone(sessions.NEW_YORK).date()
                 and filed < minute.astimezone(sessions.NEW_YORK).date() and ready < min(stamp, minute))
        checked.append(dict(row=r, days=distance, results=results, same_day=not distance, available=ready.isoformat(),
                            eligible=valid and results and r["form"] == "8-K", usable_clock=valid))
    checked.sort(key=lambda x: (x["row"]["accepted"], x["row"]["accession"]))
    require(len(checked) == len({r["row"]["accession"] for r in checked}), "Repeated prior accession")
    return checked


def calendar():
    source = locked(OUTPUT / "timely-reconciliation", TIMING)
    timing = source["records"]
    original = list(select(SOURCE / EVENTS))
    summary = summarize(timing)
    require(summary["with_repeat"] == [8, 8] and summary["intersections"] == [7, 7] and len(original) == 200
            and all(source[k] == val for k, val in SAFETY.items()), "Changed initial population")
    cal = SOURCE / "calibration.json"
    require(digest(cal) == ARCHIVE_CHECKS[cal.name], "Changed acceptance mode")
    mode = json.loads(cal.read_bytes())["mode"]
    submissions = metadata({r["cik"] for r in timing})
    releases, _ = observations()
    events = {x["accession"]: j for j, x in enumerate(original)}
    records = []
    for i, (r, t) in enumerate(zip(timing, original, strict=True)):
        require(r["accession"] == t["accession"] == releases[i]["accession"] and r["i"] == i
                and int(t["cik"]) == r["cik"] and r["session"] == t["session"]
                and bool(r["intersection"]) == (i in CASES), "Changed event ordering or intersection")
        if i not in CASES:
            continue
        detail, cik = r["intersection"], r["cik"]
        stamp = datetime.fromisoformat(t["acceptance_at"])
        clock = comparison(releases[i], stamp, date.fromisoformat(r["session"]))
        minute = datetime.fromisoformat(clock["begin"])
        deadline = datetime.fromisoformat(detail["cutoff"])
        require(clock["bounds"] and detail["release"][1] == (deadline - minute - LAG).total_seconds()
                and detail["sec"][0] == (deadline - max(stamp + LAG, sessions.sec_public_at(
                    stamp, "8-K"))).total_seconds() and (i == 124) == (detail["tier"] == "repeat"),
                "Changed original publication minute or tier")
        raw = submissions[str(cik)]
        entries = {v["accession"]: v for v in raw}
        verified = {k: timed(v, cik, mode) for k, v in entries.items() if v["form"] in ("8-K", "8-K/A")}
        anchor = verified[r["accession"]]
        require(len(entries) == len(raw) and anchor["filed"] == t["filing_date"], "Changed source day")
        checked = search(verified.values(), anchor, stamp, minute)
        for item in checked:
            record = item["row"]
            acc = record["accession"]
            item["sample"] = events.get(acc)
            item["held_primary"] = any((d / acc[:10] / (acc + ".json.gz")).exists()
                                       for d in SOURCE.glob("documents*") if d.is_dir())
            item["held_exhibit_record"] = (PILOT / "receipts" / (acc + ".json")).is_file()
            item["url"] = document_url(cik, acc, entries[acc]["primary_document"])
        records.append(dict(i=i, cik=cik, anchor=anchor, release=minute.isoformat(), target=detail["end"],
                            tier=detail["tier"], session=r["session"], event=pin(r), calendar=checked))
    require(tuple(r["i"] for r in records) == CASES, "Changed preceding notice windows")
    return dict(records=records, sample=pin(original), source=TIMING, submissions=HISTORY, interval=LIMIT, **SAFETY)


def report(*, save=False):
    data = calendar()
    rows = [v for r in data["records"] for v in r["calendar"]]
    selected = [v for v in rows if v["eligible"]]
    return dict(proof=preserve(FOLDER, "windows", data, save=save), cases=len(data["records"]),
                filings=Counter(r["row"]["form"] for r in rows), eligible=len(selected),
                same_day=sum(r["same_day"] for r in rows), results=sum(r["results"] for r in rows),
                pilot=sum(r["held_exhibit_record"] for r in selected),
                historical_primary=sum(r["held_primary"] for r in selected), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
