"""Two independent publication controls for an earlier veto, without filling any clock or display."""
from __future__ import annotations

import argparse
import json

from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_cutoff_margins import RESULT, packet, read_tables
from scripts.report_sec_filing_day import PROOF as FILING, evidence
from scripts.report_sec_incomplete_alignment import SAFETY
from scripts.report_sec_markup_publication import source
from scripts.report_sec_primary_windows import PROOF as PRIMARY, locked, public_fields
from scripts.report_sec_prior_readings import READINGS
from scripts.report_sec_release_window import DOCS, observations, require, verified
from scripts.report_sec_repeat_check import COMPARISON as REPEATED, REPEATS
from scripts.report_sec_spacing_publication import PROOF as SPACING, dates
from scripts.report_sec_spacing_alignment import SPACING as EXHIBIT


FILE = "us-repeat-publication-20261227.csv"
PUBLIC = "b1cb4495f740f314630177b9bf7fcf7adf8f868986576674c792612591cc1661"
PDF = "https://ir.iff.com/static-files/18b024cd-0226-4c15-bb8d-e2e3849b4d5a#page=7"
WIRE = "https://www.prnewswire.com/news-releases/jacobs-reports-fiscal-third-quarter-2024-earnings-302214965.html"
PROOF = "9b9cdd6ae526e4fec587e951129a2eb8a953e7115be70ec413808f0594eec4f2"


def compare(row, view):
    require(row["form"] == "10-Q" and row["end"] == view["end"]
            and row["end"] > row["prior_end"], "Different quarter or year")
    return public_fields(dict(row, reading="signed"), view)


def separate_pdf(row, page, view, checks):
    require(row["index"] == page["index"] == "81" and checks["i"] == 81 and checks["accounting"]
            and checks["additional"] and checks["reading"] == "split_sign" and not checks["signed"]
            and checks["joint"] is None and checks["clocks"]["joint"] and not checks["both"],
            "Earlier split-sign exclusion changed")
    require(row["source"] == PDF and row["source"] != page["source"] and row["reading"] == "issuer_date"
            and row["publication_day"] == page["publication_day"] == "2024-05-06"
            and not any(row[k] for k in ("clock_source", "clock_et", "zone"))
            and checks["positions"] == pin(view), "Do not assign another document's time to the PDF")
    return dict(i=81, page=pin(row), separation=pin(checks), signed=compare(row, view), timed=False,
                shared=None, joint=None, original_excluded=True)


def both_tables(row, page, view, earlier, proof):
    require(row["index"] == page["index"] == "124" and row["reading"] == page["kind"] == "wire"
            and row["source"] == WIRE and source(row, page), "Different timed distribution")
    require(view["accepted"] and view["status"] == "multiple" and row["end"] == view["latest"]
            and row["prior_end"] == view["earlier"] and earlier["group"] == "repeat"
            and earlier["status"] == "verified" and earlier["form"] == row["form"]
            and earlier["latest"] == row["end"] and earlier["end"] == row["prior_end"]
            and earlier["visible"] and earlier["locations"] == len(view["checks"]) == 2,
            "Different earlier duration or table multiplicity")
    detail = proof["checks"]
    later = detail["result"]
    require(proof["i"] == 124 and all(proof[key] for key in ("single", "item", "shared", "same_period", "displayed"))
            and detail["direct"] and detail["visible"] and later["status"] == "matched"
            and later["form"] == row["form"] and later["end"] == row["end"] and later["before"] == row["prior_end"]
            and set(later["values"]) == {"current", "prior", "copy"}
            and all(v == {"basic": "same", "diluted": "same"} for v in later["values"].values()),
            "Missing statement, dates, links or signed comparisons")
    tables, markup = [], []
    for columns in view["checks"]:
        cells = columns["main"] + columns["prior"]
        keys = {c["table"] for c in cells}
        require(len(keys) == 1 and compare(row, dict(columns, paired=True, end=view["latest"])),
                "Wrong table or display")
        tables.extend(keys)
        require(len(columns["verdicts"]) == 2 and all(t[1] == "verified" for t in columns["verdicts"]),
                "A physical display lost the second markup verdict")
        markup.append(all(t[0] == "verified" for t in columns["verdicts"]))
    require(len(set(tables)) == 2 and sum(markup) == 1 and not view["strict"]
            and sorted(tables) == detail["tables"], "Duplicate or omitted display")
    return sorted(tables)


def measure(output, items):
    require([v["index"] for v in items] == ["81", "124"], "Missing or extra publication")
    pages, _ = observations()
    spacing = locked(output / "spacing-publication", SPACING)
    original = locked(output / "exhibit-spacing", EXHIBIT)
    veto, = [r for r in spacing["records"] if r["i"] == 81]
    pdf = separate_pdf(items[0], pages[81], original["records"][81]["checks"]["10-Q"], veto)

    i = 124
    case, = locked(output / "exhibit-repeat-check", REPEATED)["records"]
    before = locked(output / "exhibit-earlier-readings", READINGS)
    prior = before["records"][i]
    earlier, = prior["comparisons"]
    primary = locked(output / "primary-windows", PRIMARY)["records"][i]
    views = locked(output / "exhibit-repeats", REPEATS)["events"][i]
    pair = frozen()[i]
    now = pair["current"]
    previous, = pair["candidates"]
    _, events = read_tables()
    event = events[i]
    require(views["i"] == i == primary["i"] == prior["i"] == pair["index"] == int(event["index"])
            and now["accession"] == event["report_accession"] and now["form"] == previous["form"] == "10-Q"
            and now["period"] == earlier["latest"] and previous["period"] == earlier["end"]
            and now["accepted"] == event["accepted_utc"] and now["filed"] == event["filed"]
            and prior["cik"] == int(primary["cik"]) == int(now["cik"]) == int(previous["cik"]) == int(event["cik"])
            and primary["single"] and primary["label"] and not primary["durations"]
            and not primary["eligible_37"] and not primary["joint"] and case["timing"]["earlier_possible"]
            and event["accession"] == primary["accession"], "Different issuer, duration or initial veto")
    tables = both_tables(items[1], pages[i], views["forms"]["10-Q"], earlier, case)
    bounds, periods = packet(), evidence(output)
    require(pin(bounds) == RESULT and pin(periods) == FILING, "Changed clocks")
    entry = dict(i=i, accession=event["accession"], acceptance=event["results_accepted_utc"])
    review = dict(i=i, sec=primary["sec"], timing=case["timing"]["possible"], joint=case["periodic_clock"])
    window = dates(i, entry, review, items[1], pages[i], bounds["records"][i], periods["records"][i])
    require(pair["session"] == event["session"] == window["session"], "Moved decision date")
    wire = dict(i=i, page=pin(items[1]), separate=pin(case), prior=pin(prior), tables=tables, signed=True,
                timed=True, clocks=window, shared=window["joined"], joint=window["joint"], original_excluded=True)
    return dict(records=[pdf, wire], sources=[SPACING, EXHIBIT, REPEATED, REPEATS, PRIMARY, READINGS,
                                              PUBLIC, RESULT, FILING], **SAFETY)


def report(output=OUTPUT, *, save=False):
    data = measure(output, verified(DOCS / FILE, PUBLIC))
    require(pin(data) == PROOF, "Changed supplemental publication check")
    pdf, wire = data["records"]
    return dict(proof=preserve(output, "repeat-publication", data, save=save), signed=2, timed=1,
                original_changes=0, untimed=pdf["i"], alternative=wire["i"], tables=wire["tables"],
                shared=wire["shared"], joint=wire["joint"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
