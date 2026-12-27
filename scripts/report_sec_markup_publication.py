"""Reconcile six distribution sources, two dated issuer pages and the held EPS checks without transferring minutes."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json
from urllib.parse import urlsplit

from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_cutoff_margins import LAG, RESULT, packet, span
from scripts.report_sec_filing_day import PROOF as MARGINS, evidence
from scripts.report_sec_markup_alignment import COMPARISON, OUTPUT, PROOF, SAFETY
from scripts.report_sec_primary_windows import intersect, locked, public_fields
from scripts.report_sec_release_window import DOCS, comparison, observations, pin, require, verified


PUBLIC = "cc7d3317edb8280ae4a80f60a7b964c4f961d053727c5312128b72ef9c9395c2"
FILE = "us-markup-publication-20261227.csv"
REVIEW = "e8e4afef0d6d159f51b33f9e2ee2de902e73c2460a9fecb8783c67d84e5efb29"


def source(row, public):
    key = int(row["index"])
    require(row["index"] == public["index"] and row["publication_day"] == public["publication_day"]
            and row["clock_source"] == public["source"] and row["clock_et"] == public["clock_et"]
            and row["zone"] in {"ET", "EST", "EDT"} and urlsplit(row["source"]).scheme == "https",
            "Different publication or clock")
    stamp = datetime.fromisoformat(row["publication_day"] + "T" + row["clock_et"]).replace(tzinfo=sessions.NEW_YORK)
    require(row["zone"] in {"ET", stamp.tzname()} and ("zone" not in public or public["zone"] == row["zone"]),
            "Wrong publication time zone")
    label = row["reading"]
    if key in (34, 139):
        url = "https://www.microsoft.com/en-us/Investor/earnings/FY-2024-Q" + ("2" if key == 34 else "4")
        require(label == "issuer_date" and row["source"] == url + "/press-release-webcast"
                and public["kind"] == "wire" and public["event"].endswith("_available"),
                "A notice cannot establish the time of its linked table")
        return False
    require(row["source"] == public["source"] and public["kind"] in {"wire", "syndicated"}
            and (label == "split_sign" if (key, row["form"]) == (107, "10-Q") else label == public["kind"]),
            "Wrong wire page, sign or distributor")
    return True


def observation(row, event, assessment, public, margins, later):
    i, form = int(row["index"]), row["form"]
    view = event["checks"][form]
    require(i == event["i"] == assessment["i"] == later["i"] == margins["i"]
            and public["accession"] == margins["accession"] == event["accession"]
            and pin(public) == margins["source"] and pin(margins) == later["initial"]
            and assessment["form"] == form and int(event["cik"]) == assessment["cik"]
            and view["paired"] and assessment["end"] == view["end"] == row["end"]
            and assessment["before"] == row["prior_end"] and not assessment["strict"]
            and margins["sec"] == assessment["sec"] and later["possible"] == assessment["possible"]
            and bool(later["joint"]) == assessment["joint"], "Different exhibit, clock or statement decision")
    same = source(row, public)
    signed = public_fields(dict(row, reading="incomplete" if row["reading"] == "split_sign" else "signed"), view)
    day = date.fromisoformat(margins["day"])
    deadline = sessions.decision_cutoff(day)
    accepted = datetime.fromisoformat(event["acceptance"])
    sec = max(sessions.sec_public_at(accepted, "8-K"), accepted + LAG)
    distribution = comparison(dict(public, zone=row["zone"]), accepted, day)
    first, end = [datetime.fromisoformat(distribution[k]) + LAG for k in ("begin", "stop_exclusive")]
    require(span(deadline, sec) == margins["sec"] and distribution["decision"] == margins["decision"]
            and span(deadline, first, end) == margins["release"], "Different original interval")
    combined, order, all_three = intersect(margins["sec"], margins["release"], later["periodic"])
    require(span(deadline, first, end, sec) == combined and all_three == later["joint"],
            "Different intersection of public times")
    confirmed = assessment["eligible"]
    same_page = bool(confirmed and signed and same)
    return dict(i=i, form=form, cik=assessment["cik"], source=pin(row), earlier=assessment["earlier"],
                periodic=assessment["status"], verified=confirmed, signed=signed, timed_page=same,
                matching_timed_page=same_page, reading=row["reading"], distribution=public["kind"],
                relation=distribution["relation"], order=order, session=margins["day"], sec=margins["sec"],
                possible=assessment["possible"], release=margins["release"], bound=later["periodic"],
                notice_joint=all_three, table_pair=combined if same_page else None,
                table_joint=all_three if same_page else None)


def measure(output, items):
    before = locked(output / "markup-review", PROOF)
    checks = locked(output / "markup-alignment", COMPARISON)
    events = {r["i"]: r for r in before["records"]}
    public, _ = observations()
    margins = packet()
    later = evidence(output)
    require(pin(margins) == RESULT and pin(later) == MARGINS and pin(items) == pin(verified(DOCS / FILE, PUBLIC)),
            "Changed original calendar or public readings")
    rows = [observation(row, events[r["i"]], r, public[r["i"]], margins["records"][r["i"]], later["records"][r["i"]])
            for row, r in zip(items, checks["records"], strict=True)]
    require(len(rows) == len({(r["i"], r["form"]) for r in rows}) == 9
            and len({r["clock_source"] for r in items}) == 6
            and sum(r["verified"] for r in rows) == 5, "Different event coverage")
    return dict(records=rows, sources=[PROOF, COMPARISON, RESULT, MARGINS, PUBLIC], **SAFETY)


def totals(rows):
    eligible = [r for r in rows if r["verified"]]
    return dict(events=len({r["i"] for r in rows}), durations=len(rows), signed=sum(r["signed"] for r in rows),
                signed_on_page=sum(r["signed"] and r["timed_page"] for r in rows),
                status=Counter(r["reading"] for r in rows), eligible=len(eligible),
                matched=Counter(r["reading"] for r in eligible), common=sum(bool(r["table_pair"]) for r in rows),
                possible=[r["i"] for r in eligible if r["possible"]], all_three=sum(bool(r["table_joint"]) for r in rows),
                issuer_count=len({r["cik"] for r in eligible if r["possible"]}))


def report(output=OUTPUT, *, save=False):
    result = measure(output, verified(DOCS / FILE, PUBLIC))
    require(pin(result) == REVIEW, "Changed signed pages or original window")
    return dict(proof=preserve(output, "markup-publication", result, save=save),
                **totals(result["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
