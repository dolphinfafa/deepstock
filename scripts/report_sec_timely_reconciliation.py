"""Keep each SEC evidence revision distinct and verify the exact event, exhibit, reports and retained clocks."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from scripts import report_sec_joint_gaps as initial
from scripts import report_sec_observed_clocks as local
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_cutoff_margins import RESULT, packet, span
from scripts.report_sec_filing_day import PROOF as DAYS, clock, evidence, last_window
from scripts.report_sec_incomplete_alignment import SAFETY
from scripts.report_sec_primary_windows import locked
from scripts.report_sec_prior_metadata import displayed
from scripts.report_sec_release_window import require
from scripts.report_sec_repeat_publication import EXHIBIT, REPEATS
from scripts.report_sec_timely_exceptions import PUBLICATION
from scripts.report_sec_timely_labels import IDS
from scripts.report_sec_timely_publication import ALIGN, LAYOUTS, LINES


EXCEPTIONS = "708fbe23ec2cee5689aed58431f18ce5dcf4015ae2ee5b3e4ff59bf044255fa9"
NATIVE = ("primary", "chosen", "additional", "current", "prior")


def disposition(row, layout, item, exception):
    """Report source-qualified outcomes while preserving every original exclusion."""
    i = row["i"]
    require(i == layout["i"] and i in IDS and row["reason"] == "original_absent"
            and row["cik"] == layout["cik"] and row["form"] == layout["form"]
            and row["accession"] == layout["accession"] and row["single"] and row["label"] and row["minute"]
            and row["possible"] and row["window"] and not row["tier"] and not row["additional"]
            and not row["joint"] and not row["alternative_joint"], "Changed or counted earlier")
    if layout["status"] != "paired":
        require(i not in LINES and not item and not exception, "Incomplete display has a match")
        return "layout_" + layout["status"]
    require(i in LINES and layout["visible"] and i == item["i"] and item["cik"] == row["cik"]
            and item["form"] == row["form"] and item["clocks"]["session"] == row["session"]
            and item["clocks"]["joint"] == row["window"] and not row["notices"]
            and not any(item["notice"][k] for k in ("amended", "notice", "results_amendment")),
            "Different linked filing, notice or clock")
    valid = bool(item["later"] == "matched" and item["earlier"] == "verified" and item["file"]
                 and item["evidence"]["complete"])
    require(valid == item["accounting"] == item["additional"] and item["both"] == (valid and item["signed"])
            and item["joint"] == (row["window"] if item["both"] else None), "Changed original financial tests")
    if item["signed"] and not item["both"]:
        require(exception and exception["i"] == i and exception["veto"] == pin(item), "Changed signed exception")
        return {11: "unequal_duration", 111: "heading", 165: "prior_adjustment"}[i]
    require(not exception, "Unrelated exception")
    if not item["both"]:
        require(not item["signed"] and item["reading"] in ("split_sign", "partial"), "Missing signed result")
        return "release_" + item["reading"]
    return "additional_comparison"


def supplement(output, rows):
    tables = locked(output / "timely-layouts", LAYOUTS)["records"]
    records = locked(output / "timely-publication", PUBLICATION)["records"]
    checks = locked(output / "timely-exceptions", EXCEPTIONS)["records"]
    matches = locked(output / "timely-alignment", ALIGN)["records"]
    require(tuple(x["i"] for x in tables) == tuple(x["i"] for x in rows if x["reason"] == "original_absent") == IDS
            and [v["i"] for v in records] == list(LINES) == [v["i"] for v in matches]
            and [v["i"] for v in checks] == [11, 111, 165], "Missing or repeated original veto")
    by_event = {r["i"]: r for r in records}
    exceptions = {r["i"]: r for r in checks}
    for r, match in zip(records, matches, strict=True):
        require(r["original"] == pin(match) and match["accession"] == rows[r["i"]]["accession"]
                and r["positions"] == match["cells"] and not match["prior_coverage"], "Changed duration or overlap")
    result = {}
    for layout in tables:
        i = layout["i"]
        item = by_event.get(i)
        outcome = disposition(rows[i], layout, item, exceptions.get(i))
        result[i] = dict(status=outcome, layout=pin(layout), public=pin(item) if item else None,
                         accounting=bool(item and item["additional"]), signed=bool(item and item["both"]),
                         joint=item["joint"] if item else None)
    return result, {t["i"]: t for t in tables}


def exhibition(row, kind, exhibits, spacing, repeated, later):
    """Bind the version actually read and the two printed dates. Do not infer it from an attachment count."""
    i, form = row["i"], row["form"]
    if kind == "timely":
        doc = later[i]
        return [doc["version"], *[r["end"] for r in doc["readings"]]]
    if kind == "repeat":
        checks = repeated[i]["forms"][form]["checks"]
        require(len(checks) == 2 and row["additional"] == "repeated_tables", "Changed repeated controls")
    else:
        require(kind in ("original", "spacing") and kind == row["tier"], "Wrong verification group")
        source = exhibits if kind == "original" else spacing
        checks = [source[i]["checks"][form]]
    spans = [displayed(c, form) for c in checks]
    require(all(d == spans[0] for d in spans), "Repeated tables disagree")
    return [spans[0][k] for k in ("version", "latest", "end")]


def restrictive(sec, period, release):
    require(len(sec) == len(period) == len(release) == 2 and sec[0] == sec[1] and period[0] == period[1]
            and release[1] - release[0] == 60 and all(type(n) is int for n in sec + period + release),
            "Lost clock precision or minute")
    return last_window(sec[0], period[0], release)


def observed(receipts, version):
    """An unmatched, missing or repeated attachment cannot be counted as a dated report."""
    copies = [(k, r) for k in ("chosen", "additional") for r in receipts[k] if r[0] == version]
    require(version and len(copies) == 1 and all(len(receipts[k]) == 1 for k in ("primary", "current", "prior")),
            "No unique receipt for actual evidence")
    source, attachment = copies[0]
    fields = {k: receipts[k][0] for k in ("primary", "current", "prior")}
    fields["exhibit"] = attachment
    require(len({v[0] for v in fields.values()}) == 4 and all(v[0] and local.status(
            v[1], local.utc(receipts["cutoff"])) == v[2] == "later" for v in fields.values()),
            "Delivery evidence changed, review outside the retrospective screen")
    return dict(attachment=source, observations={k: v[2] for k, v in fields.items()},
                days={k: v[1][:10] for k, v in fields.items()}, proof=pin(fields))


def verify(row, tier, dates, pair, original, filing, receipts):
    version, end, prior = dates
    i = row["i"]
    require(i == pair["index"] == original["i"] == filing["i"] == receipts["i"]
            and row["accession"] == original["accession"] == receipts["accession"]
            and row["session"] == pair["session"] == original["day"]
            and len(pair["candidates"]) == 1 and row["single"] and row["label"] and not row["notices"]
            and filing["initial"] == pin(original) and receipts["joint"] and row["possible"] and row["minute"],
            "Different decision, issuer, amendment or event")
    a, b = pair["current"], pair["candidates"][0]
    cutoff = local.utc(receipts["cutoff"])
    require(a["form"] == b["form"] == row["form"] and int(a["cik"]) == int(b["cik"]) == row["cik"]
            and len({a["accession"], b["accession"], row["accession"]}) == 3
            and a["accession"] == filing["report"] == row["filing"]
            and a["period"] == end and b["period"] == prior and prior < end
            and b["filed"] < a["filed"] and b["accepted"] < a["accepted"], "Wrong report pair")
    state, current = clock(datetime.fromisoformat(a["accepted"]), date.fromisoformat(a["filed"]))
    old_state, before = clock(datetime.fromisoformat(b["accepted"]), date.fromisoformat(b["filed"]))
    require(before < current < cutoff and filing["periodic"] == span(cutoff, current) and state == filing["state"],
            "Earlier periodic clock is not strictly earlier")
    interval, source = restrictive(original["sec"], filing["periodic"], original["release"])
    require(source == filing["latest"] and interval == row["window"] == filing["joint"],
            "Different binding input")
    checked = observed(receipts, version)
    return dict(tier=tier, end=end, earlier=prior, prior_accession=b["accession"], prior_clock=old_state,
                prior_seconds=span(cutoff, before)[0], cutoff=receipts["cutoff"], sec=original["sec"],
                release=original["release"], periodic=filing["periodic"], seconds=interval,
                latest=source, local=checked, version=version, evidence=pin([original, filing, pair, receipts]))


def measure(output):
    previous = locked(output / "joint-gaps", initial.PROOF)
    require(previous == initial.measure(output), "Earlier evidence changed")
    rows = previous["records"]
    added, layouts = supplement(output, rows)
    first = locked(output / "exhibit-only", initial.EXHIBITS)["events"]
    spacing = locked(output / "exhibit-spacing", EXHIBIT)["records"]
    repeated = locked(output / "exhibit-repeats", REPEATS)["events"]
    pairs, origin, calendar = frozen(), packet(), evidence(output)
    require(pin(origin) == RESULT and pin(calendar) == DAYS, "Changed clocks")
    receipts = local.sec(output)
    require(pin(local.count(receipts, NATIVE)) == local.PROOFS["sec"], "Changed actual observations")
    records = []
    for i, (row, pair, start, stamp, seen) in enumerate(zip(rows, pairs, origin["records"], calendar["records"],
                                                         receipts, strict=True)):
        new = added.get(i, {})
        options = [k for k, v in ((row["tier"], row["joint"]), ("repeat", row["alternative_joint"]),
                                   ("timely", new.get("joint"))) if v]
        require(row["i"] == i and len(options) <= 1 and row["accession"] == seen["accession"]
                and not (row["tier"] and new.get("accounting")), "Overlapping supplements or event order")
        detail = None
        if options:
            kind, = options
            dates = exhibition(row, kind, first, spacing, repeated, layouts)
            detail = verify(row, kind, dates, pair, start, stamp, seen)
        records.append(dict(i=i, accession=row["accession"], cik=row["cik"], session=row["session"],
                            original=pin(row), reason=row["reason"], tier=row["tier"], timed=row["signed_page"],
                            possible=row["possible"], extended=new, intersection=detail))
    return dict(records=records, controls=[initial.PROOF, LAYOUTS, PUBLICATION, EXCEPTIONS, ALIGN, EXHIBIT,
                                         REPEATS, RESULT, DAYS, local.PROOFS["sec"]], **SAFETY)


def summarize(rows):
    require(len(rows) == len({r["accession"] for r in rows}) == 200 and len({r["cik"] for r in rows}) == 174,
            "Changed original event denominator")

    def count(selected):
        return [len(selected), len({v["cik"] for v in selected})]

    accounting = [r for r in rows if r["tier"] or r["extended"].get("accounting")]
    signed = [r for r in accounting if r["timed"] or r["extended"].get("signed")]
    cases = [r for r in rows if r["intersection"]]
    single = [r for r in cases if r["intersection"]["tier"] != "repeat"]
    return dict(total=count(rows), possible=count([r for r in rows if r["possible"]]),
                accounting=count(accounting), signed=count(signed), intersections=count(single),
                with_repeat=count(cases), session_count=len({r["session"] for r in cases}),
                changed=Counter(v["extended"]["status"] for v in rows if v["extended"]),
                latest=Counter(x["intersection"]["latest"] for x in cases),
                cases=[[v["i"], v["session"], *[v["intersection"][k] for k in
                        ("tier", "sec", "release", "periodic", "seconds", "latest", "prior_seconds")]] for v in cases],
                late={k: sum(r["intersection"]["local"]["observations"][k] == "later" for r in cases)
                      for k in ("primary", "exhibit", "current", "prior")})


def report(output=OUTPUT, *, save=False):
    data = measure(output)
    stats = summarize(data["records"])
    return dict(proof=preserve(output, "timely-reconciliation", data, save=save), **stats, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
