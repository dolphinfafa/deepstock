"""Validate the seven fixed supplemental accounting and release clocks. Do not infer historical delivery."""
from __future__ import annotations

import argparse
from datetime import datetime
import json

from deepstock.data.store import DataStore
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_amendment_calendar import PROOF as AMENDMENTS
from scripts.report_sec_cutoff_margins import RESULT, packet
from scripts.report_sec_exhibit_history import fixed
from scripts.report_sec_filing_day import PROOF as MARGINS, evidence
from scripts.report_sec_incomplete_alignment import SAFETY
from scripts.report_sec_markup_publication import source
from scripts.report_sec_primary_windows import PROOF as PRIMARY, locked, public_fields
from scripts.report_sec_release_window import DOCS, observations, require, verified
from scripts.report_sec_spacing_publication import dates, filings, summarize
from scripts.report_sec_timely_alignment import EARLY, LAYOUTS, LINES, compare, view


ALIGN = "e7f8e8a35fb4650e5b80f89e81299907810a21629446a9bcd70b4212e5f77675"
FILE = "us-timely-publication-20261227.csv"
PUBLIC = "f1f3d9d628f993a2041ea985595e225c16ddced5f13d0397aebdabb1622ab181"
OPEN = {54: "split_sign", 158: "partial"}


def authorize(row, page, terms):
    i = int(row["index"])
    require(i in LINES and row["reading"] == OPEN.get(i, page["kind"]) and terms["paired"]
            and row["source"] == row["clock_source"] == page["source"] and page["kind"] in {"wire", "syndicated"}
            and row["form"] == "10-Q" and row["end"] == terms["end"]
            and all(cell["end"] == row["prior_end"] for cell in terms["prior"]),
            "Different duration or publication")
    require(source(dict(row, reading=page["kind"]), page), "Different release or minute")
    return public_fields(dict(row, reading="incomplete" if i in OPEN else "signed"), terms)


def calendar(record, event, term, cutoff, pair):
    marks = [s for s in record["searches"] if s["source"] == "frozen"]
    require(event["i"] == record["i"] == pair["index"] and event["accession"] == record["anchor"]["accession"]
            and datetime.fromisoformat(record["cutoff"]) == datetime.fromisoformat(cutoff)
            and [s["role"] for s in marks] == ["current", "prior"]
            and [s["end"] for s in marks] == [term["latest"], term["end"]]
            and all(s["form"] == term["form"] for s in marks)
            and marks[0]["originals"] == [pair["current"]["accession"]]
            and not term["metadata"]["amendments"] and pair["candidates"] == term["metadata"]["originals"]
            and marks[1]["originals"] == [r["accession"] for r in pair["candidates"]],
            "Different amendment or statement reference")
    return dict(amended=[s["role"] for s in marks if s["amendments"]],
                notice=len(record["non_reliance"]), results_amendment=len(record["same_day_item"]), source=pin(record))


def assess(q, linked, complete, single, signed, notice, points):
    valid = bool(q["status"] == "matched" and q["earlier"] == "verified" and linked and complete
                 and single and q["same_file"])
    flagged = any(notice[k] for k in ("amended", "notice", "results_amendment"))
    eligible = valid and not flagged and not q["prior_coverage"]
    return dict(accounting=valid, additional=eligible, signed=signed, both=eligible and signed,
                joint=points["joint"] if eligible and signed else None)


def measure(output, items):
    script = locked(output / "timely-alignment", ALIGN)
    earlier = locked(output / "timely-earlier", EARLY)
    data = locked(output / "timely-layouts", LAYOUTS)
    notices = locked(output / "amendment-calendar", AMENDMENTS)
    primary = locked(output / "primary-windows", PRIMARY)
    require(script == compare(output) and [int(r["index"]) for r in items] == list(LINES),
            "Different earlier agreement or public set")
    windows, later = packet(), evidence(output)
    require(pin(windows) == RESULT and pin(later) == MARGINS, "Different timing controls")
    public, _ = observations()
    pairs = list(frozen())
    _, documents, statements = fixed(output)
    store, result = DataStore(output), []
    sources = [r for r in data["records"] if r["status"] == "paired"]
    for q, page, event, previous in zip(script["records"], items, sources, earlier["records"], strict=True):
        i, term = q["i"], previous["check"]
        doc, eps = documents[i], statements["events"][i]
        cells = view(event, previous)
        first = primary["records"][i]
        require(i == int(page["index"]) == event["i"] == first["i"] and q["cells"] == pin(cells)
                and first["accession"] == event["accession"] == q["accession"] and not first["joint"]
                and q["form"] == page["form"] == term["form"] and q["earlier"] == term["status"]
                and not q["prior_coverage"] and event["visible"], "Different attachment or primary filing")
        signed = authorize(page, public[i], cells)
        points = dates(i, event, q, page, public[i], windows["records"][i], later["records"][i])
        meta = calendar(notices["records"][i], event, term, points["decision"], pairs[i])
        proof = filings(output, store, pairs[i], term, event, doc, q, eps, statements["terms"])
        decision = assess(q, event["visible"], proof["complete"], eps["all_single"], signed, meta, points)
        result.append(dict(i=i, cik=q["cik"], form=q["form"], file=q["same_file"], positions=q["cells"],
                           original=pin(q), earlier=q["earlier"], later=q["status"], notice=meta, evidence=proof,
                           page=pin(page), reading=page["reading"], clocks=points, **decision))
    return dict(records=result, sources=[LAYOUTS, EARLY, ALIGN, AMENDMENTS, PRIMARY, PUBLIC, RESULT, MARGINS],
                **SAFETY)


def report(output=OUTPUT, *, save=False):
    data = measure(output, verified(DOCS / FILE, PUBLIC))
    return dict(proof=preserve(output, "timely-publication", data, save=save), **summarize(data["records"]),
                controls=[[r["i"], r["file"], r["evidence"]["complete"], r["signed"], r["both"],
                           r["clocks"]["sec"], r["clocks"]["release"], r["clocks"]["periodic"]]
                          for r in data["records"]], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
