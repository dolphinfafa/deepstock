"""Enumerate notices that could supersede a preceding outlook across all eight fixed SEC intersections."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json

from deepstock.strategies.us.sec_events import sessions
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_prior_outlook import (
    CASES, FOLDER, SAFETY, WINDOWS, calendar, locked, pin, preserve, require,
)
from scripts.report_sec_prior_outlook import OUTPUT, SOURCE, TIMING, metadata, report as previous, timed
from scripts.report_sec_prior_outlook_calendar import LAG


PRIOR = "4aadaaa449c138ea2bae65a72429543ccbb923874bab12671f76a2b91c58bdfe"
AREA = FOLDER / "notices"
NOTICE = {"8-K", "8-K/A"}
PERIODIC = {"10-Q", "10-Q/A", "10-K", "10-K/A"}
FOCUS = {"2.02", "4.02", "7.01", "8.01"}


def clocks(row, earlier, event, minute):
    when, first, last = (datetime.fromisoformat(v["accepted"]) for v in (row, earlier, event))
    day, start, end = (date.fromisoformat(v["filed"]) for v in (row, earlier, event))
    require(all(t.utcoffset() == timedelta(0) for t in (when, first, last, minute))
            and first < min(last, minute) and start < end and row["form"] in NOTICE | PERIODIC
            and earlier["form"] == event["form"] == "8-K" and row["cik"] == earlier["cik"] == event["cik"]
            and LAG == timedelta(minutes=30), "Unexpected form, issuer or anchor clock")
    if row["accession"] in {earlier["accession"], event["accession"]}:
        return None
    if not (start <= day <= end or first <= when <= max(last, minute)):
        return None
    known = sessions.sec_public_at(when, row["form"])
    available = max(known, when + LAG)
    boundary = min(t.astimezone(sessions.NEW_YORK).date() for t in (last, minute))
    if when <= first:
        label = "prior_or_tied"
    elif when >= min(last, minute):
        label = "at_or_after_both" if when >= max(last, minute) else "between_event_clocks"
    elif day <= start:
        label = "earlier_day"
    elif day >= boundary:
        label = "event_day_or_later"
    elif available >= min(last, minute):
        label = "insufficient_lag"
    else:
        label = "interior"
    return dict(label=label, public=known.isoformat(), available=available.isoformat(),
                after_previous=when > first, earlier_day=day == start, event_day=day >= boundary,
                before_release=available < minute, before_sec=available < last,
                amendment=row["form"].endswith("/A"), focus=sorted(set(row["items"]) & FOCUS))


def window(entry, archive, mode):
    eligible = [v["row"] for v in entry["calendar"] if v["eligible"]]
    require(len(eligible) == 1, "Missing unique prior release")
    prior, = eligible
    end, issuer = entry["anchor"], entry["cik"]
    minute = datetime.fromisoformat(entry["release"])
    records = {r["accession"]: timed(r, issuer, mode) for r in archive}
    require(len(records) == len(archive) and prior != end
            and all(records.get(k["accession"]) == k for k in (prior, end)), "Duplicate accession or stale anchor")
    found = []
    for raw in archive:
        row = records[raw["accession"]]
        control = clocks(row, prior, end, minute)
        if control is None:
            continue
        doc = document_url(issuer, row["accession"], raw["primary_document"])
        found.append(dict(row=row, timing=control, url=doc))
    found.sort(key=lambda v: (v["row"]["accepted"], v["row"]["accession"]))
    return dict(i=entry["i"], cik=issuer, tier=entry["tier"], period=entry["target"],
                prior=prior, event=end, minute=entry["release"], notices=found)


def inspect():
    history = locked(FOLDER / "windows", WINDOWS)
    guidance = locked(FOLDER / "outlook", PRIOR)
    require(history == calendar() and previous()["proof"] == PRIOR and all(guidance[k] == v for k, v in SAFETY.items()),
            "Different prior statements")
    original = locked(OUTPUT / "timely-reconciliation", TIMING)["records"]
    tables = metadata({r["cik"] for r in original})
    mode = json.loads((SOURCE / "calibration.json").read_bytes())["mode"]
    cases, accessions = [], set()
    for i, item, earlier in zip(CASES, history["records"], guidance["records"], strict=True):
        require(i == item["i"] == earlier["i"] and earlier["earlier"] == pin(item)
                and (i == 124) == (item["tier"] == "repeat"), "Changed intersection")
        case = window(item, tables[str(item["cik"])], mode)
        case["tags"] = earlier["tags"]
        for n in case["notices"]:
            acc = n["row"]["accession"]
            require(acc not in accessions, "Duplicated intervening document")
            accessions.add(acc)
        cases.append(case)
    return dict(records=cases, windows=WINDOWS, prior=PRIOR, events=TIMING, revisions_inferred=False, **SAFETY)


def summary(records):
    all_rows = [n for r in records for n in r["notices"]]
    interior = [n for n in all_rows if n["timing"]["label"] == "interior"]
    active = [n for n in interior if n["row"]["form"] in NOTICE]
    return dict(cases=len(records), total=len(all_rows), unique=len({n["row"]["accession"] for n in all_rows}),
                timing=Counter(n["timing"]["label"] for n in all_rows),
                interior=Counter(n["row"]["form"] for n in interior),
                items=Counter(item for n in active for item in n["row"]["items"]),
                focus=sum(bool(n["timing"]["focus"]) for n in active),
                amendments=sum(n["timing"]["amendment"] for n in interior),
                current_by_case=[sum(n["timing"]["label"] == "interior" and n["row"]["form"] in NOTICE
                                     for n in r["notices"]) for r in records])


def report(*, save=False):
    data = inspect()
    rows = data["records"]
    return dict(proof=preserve(AREA, "calendar", data, save=save), all=summary(rows),
                exact=summary([r for r in rows if r["tags"]["revenue"]]),
                singles=summary([r for r in rows if r["tier"] != "repeat"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
