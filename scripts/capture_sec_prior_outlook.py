"""Bind eight earlier public results filings to the retained windows before any exhibit selection."""
from __future__ import annotations

import argparse
from datetime import datetime
import json

from scripts.capture_sec_intervening import links
from scripts.capture_sec_spacing_supplement import acquire, inspect_folder, preserve
from scripts.report_sec_prior_outlook_calendar import CASES, FOLDER, SAFETY, calendar, locked, pin, require


WINDOWS = "e8efd79a9f5b5f91c4a764f233141d1841c520e03a68a614f96f35cfb4e3b77d"
PAPERS = FOLDER / "primary"


def chosen(entries):
    rows = []
    for item in entries:
        prior = [r for r in item["calendar"] if r["results"]]
        require(len(prior) == 1 and prior[0]["eligible"] and prior[0]["sample"] is None
                and not prior[0]["held_exhibit_record"] and not prior[0]["held_primary"],
                "Ambiguous, late or already held results announcement")
        candidate, = prior
        record = candidate["row"]
        require(record["form"] == "8-K" and item["cik"] == record["cik"] and "2.02" in record["items"]
                and record["accession"] != item["anchor"]["accession"], "Unexpected issuer or form")
        rows.append(dict(i=item["i"], cik=item["cik"], accession=record["accession"], form=record["form"],
                         filed=record["filed"], accepted=record["accepted"], url=candidate["url"]))
    require(tuple(r["i"] for r in rows) == CASES and len({r["url"] for r in rows}) == 8
            and len({r["accession"] for r in rows}) == 8, "Changed earlier selection")
    return rows


def queue():
    windows = locked(FOLDER / "windows", WINDOWS)
    require(calendar() == windows, "Changed original calendar")
    return chosen(windows["records"])


def collect(*, fetch=False, progress=False):
    rows = queue()
    expected = [pin(row) for row in rows]
    allowed = set(expected)
    held = inspect_folder(PAPERS, allowed)
    require(held == set(expected[:len(held)]), "Incomplete prior primary prefix")
    records = []
    for row in rows:
        html, ref = acquire(PAPERS, row, allowed, fetch=fetch and pin(row) not in held)
        require(datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(row["accepted"]),
                "Nonhistorical primary receipt")
        records.append(dict(request=row, receipt=ref, links=links(html)))
        if progress:
            print(json.dumps(dict(primary=len(records), total=len(rows))), flush=True)
    require(inspect_folder(PAPERS, allowed) == allowed, "Missing primary response")
    return dict(records=records, windows=WINDOWS, **SAFETY)


def report(*, fetch=False, save=False, progress=False):
    data = collect(fetch=fetch, progress=progress)
    return dict(proof=preserve(FOLDER, "originals", data, save=save), filings=len(data["records"]),
                visible=[sum(bool(v[2]) for v in r["links"]) for r in data["records"]], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
