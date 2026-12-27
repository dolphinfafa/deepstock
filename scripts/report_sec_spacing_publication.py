"""Check every supplementary empty-cell duration against statements, amendments and the page with the minute."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from deepstock.data.store import DataStore
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin, receipt
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_amendment_calendar import PROOF as AMENDMENTS
from scripts.report_sec_cutoff_margins import LAG, RESULT, packet, span
from scripts.report_sec_exhibit_history import fixed, period_support
from scripts.report_sec_filing_day import PROOF as MARGINS, evidence
from scripts.report_sec_incomplete_alignment import SAFETY
from scripts.report_sec_markup_alignment import support
from scripts.report_sec_markup_publication import source
from scripts.report_sec_primary_windows import PROOF as PRIMARY, intersect, locked, public_fields
from scripts.report_sec_prior_readings import statement_check
from scripts.report_sec_release_window import DOCS, comparison, observations, require, verified
from scripts.report_sec_spacing_alignment import COMPARISON, EARLY, SPACING, compare as registered


FILE = "us-spacing-publication-20261227.csv"
PUBLIC = "6f85c56ec94f6f0cf010f60cefcf9ed8ee7e9bcb49e52a83119bfed4a6ee2335"
PROOF = "744eb1bd390c0ea42d4e55a3990db23e85db1e109c8299e04b2bd100dd62f4c2"
OPEN = {28: "split_sign", 75: "partial", 81: "split_sign"}
INDICES = [1, 28, 52, 65, 66, 75, 79, 80, 81, 92, 97, 108, 143]


def authorize(row, page, terms):
    """Only a complete display at the exact recorded URL can supply the four signed numbers."""
    i = int(row["index"])
    require(i in INDICES and row["reading"] == OPEN.get(i, page["kind"])
            and row["source"] == row["clock_source"] == page["source"] and page["kind"] in {"wire", "syndicated"}
            and row["end"] == terms["end"] and all(t["end"] == row["prior_end"] for t in terms["prior"])
            and row["form"] == ("10-K" if i == 1 else "10-Q") and terms["paired"],
            "Different publication, duration, end or eligibility")
    require(source(dict(row, reading=page["kind"]), page), "Different clock page")
    return public_fields(dict(row, reading="incomplete" if i in OPEN else "signed"), terms)


def dates(i, entry, review, current, page, original, filing):
    day = date.fromisoformat(original["day"])
    when = datetime.fromisoformat(entry["acceptance"])
    cutoff = sessions.decision_cutoff(day)
    require(i == entry["i"] == review["i"] == original["i"] == filing["i"]
            and entry["accession"] == page["accession"] == original["accession"]
            and original["source"] == pin(page) and filing["initial"] == pin(original)
            and review["sec"] == original["sec"] and review["timing"] == filing["possible"]
            and review["joint"] == bool(filing["joint"]) and original["timed"],
            "Changed SEC, publication or periodic clock")
    sec = max(sessions.sec_public_at(when, "8-K"), when + LAG)
    release = comparison(dict(page, zone=current["zone"]), when, day)
    first, last = [datetime.fromisoformat(release[k]) + LAG for k in ("begin", "stop_exclusive")]
    require(span(cutoff, sec) == original["sec"] and release["decision"] == original["decision"]
            and span(cutoff, first, last) == original["release"], "Changed acceptance or printed minute")
    both, order, joint = intersect(original["sec"], original["release"], filing["periodic"])
    require(both == span(cutoff, first, last, sec) and joint == filing["joint"], "Changed intersection")
    return dict(session=original["day"], decision=cutoff.isoformat(), sec=original["sec"], release=original["release"],
                joined=both, order=order, periodic=filing["periodic"], joint=joint, filing=pin(filing))


def calendar(record, filing, term, cutoff):
    require(record["i"] == filing["i"] and record["anchor"]["accession"] == filing["accession"]
            and datetime.fromisoformat(record["cutoff"]) == datetime.fromisoformat(cutoff), "Different amendment index")
    marks = [s for s in record["searches"] if s["source"] == "spacing"]
    require([s["role"] for s in marks] == ["current", "prior"] and [s["end"] for s in marks]
            == [term["latest"], term["end"]] and all(s["form"] == term["form"] for s in marks)
            and not term["metadata"]["amendments"] and marks[1]["originals"] ==
            [t["accession"] for t in term["metadata"]["originals"]], "Changed previous version or reference")
    return dict(amended=[s["role"] for s in marks if s["amendments"]],
                notice=len(record["non_reliance"]), results_amendment=len(record["same_day_item"]), source=pin(record))


def filings(output, store, pair, term, event, original, previous, eps, terms):
    current = pair["current"]
    if not current:
        require(not pair["candidates"] and term["status"] == "unavailable" and event["i"] == 92
                and previous["status"] == "no_report", "Lost a periodic comparison")
        return dict(complete=False, available=False)
    require(len(pair["candidates"]) == 1 and term["metadata"]["originals"] == pair["candidates"],
            "Different earlier original")
    prior, = pair["candidates"]
    require(current["form"] == prior["form"] == term["form"] == original["form"] == eps["form"]
            and int(current["cik"]) == int(prior["cik"]) == event["cik"] == int(original["cik"])
            and current["period"] == term["latest"] == original["period"] and prior["period"] == term["end"]
            and current["accepted"] == original["periodic_accepted"] and current["filed"] == original["filed"]
            and prior["accepted"] < current["accepted"] and pin(prior) == term["key"],
            "Different period, subject or filing")
    proofs = period_support(output, store, current, eps, terms, {"current": term["latest"], "copy": term["end"]})
    proofs.update(period_support(output, store, prior, eps, terms, {"prior": term["end"]}))
    return dict(available=True, **support(proofs))


def measure(output, items):
    script = locked(output / "spacing-alignment", COMPARISON)
    prior = locked(output / "spacing-earlier", EARLY)
    rows = locked(output / "exhibit-spacing", SPACING)
    notices = locked(output / "amendment-calendar", AMENDMENTS)
    first = locked(output / "primary-windows", PRIMARY)
    require(not prior["current_periodic_inputs"] and prior["source"] == SPACING and not rows["periodic_inputs"]
            and not script["outcomes_examined"] and registered(output) == script
            and [int(t["index"]) for t in items] == INDICES, "Different earlier registration or supplementary set")
    pages, _ = observations()
    bounds, later = packet(), evidence(output)
    require(pin(bounds) == RESULT and pin(later) == MARGINS, "Changed timing controls")
    pairs = frozen()
    _, documents, statements = fixed(output)
    store = DataStore(output)
    result = []
    for q, page, event in zip(script["records"], items, prior["records"], strict=True):
        i = q["i"]
        term, = event["comparisons"]
        numbered = first["records"][i]
        doc, eps = documents[i], statements["events"][i]
        form = q["form"]
        view = rows["records"][i]["checks"][form]
        require(i == numbered["i"] == int(page["index"]) == doc["index"] == eps["index"] == pairs[i]["index"]
                and event["accession"] == doc["accession"] == numbered["accession"]
                and int(doc["cik"]) == int(numbered["cik"]) == q["cik"] == event["cik"]
                and datetime.fromisoformat(event["acceptance"]) == datetime.fromisoformat(doc["accepted"])
                and page["form"] == term["form"] == form and view["strict"] == q["strict"]
                and page["end"] == term["latest"] and page["prior_end"] == term["end"]
                and not numbered["joint"] and q["prior_coverage"] == (i == 1)
                and q["earlier"] == term["status"] and term["visible"], "Different filing, link or scope")
        signed = authorize(page, pages[i], view)
        points = dates(i, event, q, page, pages[i], bounds["records"][i], later["records"][i])
        meta = calendar(notices["records"][i], event, term, points["decision"])
        if term["status"] != "unavailable":
            original, = term["metadata"]["originals"]
            raw, ref = receipt(output, store, original)
            require(prior["files"][term["key"]] == dict(statement_check(raw, original), original=pin(ref)),
                    "Earlier statement or receipt changed")
        checked = filings(output, store, pairs[i], term, event, doc, q, eps, statements["terms"])
        valid = bool(q["status"] == "matched" and term["status"] == "verified" and checked["complete"]
                     and eps["all_single"] and q["same_file"] and event["single"])
        eligible = valid and not q["prior_coverage"]
        result.append(dict(i=i, cik=q["cik"], form=form, overlap=q["prior_coverage"], file=q["same_file"],
                           page=pin(page), original=pin(q), earlier=q["earlier"], later=q["status"], notice=meta,
                           evidence=checked, accounting=valid, additional=eligible, positions=pin(view),
                           reading=page["reading"], signed=signed, clocks=points, both=eligible and signed,
                           joint=points["joint"] if eligible and signed else None))
    return dict(records=result, sources=[SPACING, EARLY, COMPARISON, AMENDMENTS, PRIMARY, PUBLIC, RESULT, MARGINS],
                **SAFETY)


def summarize(rows):
    joint = [r for r in rows if r["joint"]]
    return dict(events=len(rows), complete=sum(r["evidence"]["complete"] for r in rows),
                signed=sum(r["signed"] for r in rows), accounting=sum(r["accounting"] for r in rows),
                new=sum(r["additional"] for r in rows), both=sum(r["both"] for r in rows),
                reading=Counter(r["reading"] for r in rows),
                coverage=Counter(r["earlier"] + "/" + r["later"] for r in rows),
                potential=[r["i"] for r in rows if r["clocks"]["joint"]],
                flagged=[r["i"] for r in rows if any(r["notice"][k] for k in ("amended", "notice", "results_amendment"))],
                joint=[[r["i"], r["joint"]] for r in joint], issuers=len({r["cik"] for r in joint}))


def report(output=OUTPUT, *, save=False):
    data = measure(output, verified(DOCS / FILE, PUBLIC))
    require(pin(data) == PROOF, "Changed public labels, statements or windows")
    return dict(proof=preserve(output, "spacing-publication", data, save=save),
                **summarize(data["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
