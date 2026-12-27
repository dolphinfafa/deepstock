"""Reconcile accounting records and decision-time exclusions for all 200 original development events."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json

from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_amendment_calendar import PROOF as AMENDMENTS
from scripts.report_sec_assuming_pair import PAIRED
from scripts.report_sec_cutoff_margins import RESULT, packet, read_tables
from scripts.report_sec_exhibit_history import CHECKS, FIRST, fixed
from scripts.report_sec_exhibit_only import PROOF as EXHIBITS
from scripts.report_sec_filing_day import PROOF as DAYS, evidence
from scripts.report_sec_incomplete_alignment import SAFETY
from scripts.report_sec_incomplete_publication import REVIEW as PARTIAL
from scripts.report_sec_markup_publication import REVIEW as MARKUP
from scripts.report_sec_primary_windows import PROOF as PRIMARY, locked
from scripts.report_sec_prior_readings import READINGS
from scripts.report_sec_release_window import require
from scripts.report_sec_repeat_publication import PROOF as REPEAT
from scripts.report_sec_spacing_publication import PROOF as SPACING


PROOF = "f0366080bfeadbcb18e5796e56dd4569a854eacfa85da45bcedd3a718eee348f"
SUPPLEMENTS = {"spacing": SPACING, "markup": MARKUP, "incomplete": PARTIAL}
KINDS = ("basic", "diluted")
ROLES = ("current", "copy", "prior")


def reason(row):
    """Use one primary explanation, retaining all individual checks in the original record."""
    if not row["form"]:
        return "unmapped"
    if not row["possible"]:
        return "late"
    if not row["single"]:
        return "multiple_registrants"
    if not row["minute"]:
        return "missing_minute"
    if row["tier"]:
        if row["joint"]:
            return "complete"
        return "separate_page" if row["signed"] else "incomplete_sign"
    if row["earlier"] not in (None, "verified"):
        return "earlier_" + row["earlier"]
    if any(state != "unique" for values in row["accounting"].values() for state in values):
        return "missing_signed_facts"
    return "original_" + row["original"]


def alternative(row):
    if row["additional"] == "repeated_tables":
        require(row["reason"] == "original_repeated" and row["alternative_joint"], "Lost the repeated-table veto")
        return "repeated_tables"
    return row["reason"]


def changes(notices):
    marks = {(item["role"], v["record"]["accession"], v["timing"])
             for item in notices["searches"] for v in item["amendments"]}
    for kind in ("same_day_item", "non_reliance"):
        marks.update((kind, v["record"]["accession"], v["timing"]) for v in notices[kind])
    return [list(m) for m in sorted(marks)]


def origins(i, event, pair, original, primary, history, facts, source, day, notice):
    when = datetime.fromisoformat(event["results_accepted_utc"])
    require(i == int(event["index"]) == pair["index"] == original["i"] == primary["i"] == history["i"]
            == facts["index"] == source["i"] == day["i"] == notice["i"]
            and primary["accession"] == original["accession"] == event["accession"] == source["accession"]
            == notice["anchor"]["accession"] and when == datetime.fromisoformat(original["acceptance"])
            == datetime.fromisoformat(notice["anchor"]["accepted"])
            and int(primary["cik"]) == int(event["cik"]) == int(original["cik"]) == int(notice["anchor"]["cik"])
            == history["cik"] and event["session"] == source["day"] == pair["session"]
            and primary["sec"] == source["sec"] and primary["possible"] == bool(day["joint"])
            and day["initial"] == pin(source) and day["possible"] == bool(day["periodic"]),
            "Different event, issuer or cutoff")
    report = pair["current"]
    if report:
        require(report["form"] == event["form"] == facts["form"] and int(report["cik"]) == history["cik"]
                and report["filed"] == event["filed"] and report["accepted"] == event["accepted_utc"]
                and report["accession"] == event["report_accession"] == day["report"]
                and report["url"] == event["source"], "Different current mapping")
    else:
        require(not any(event[k] for k in ("form", "report_accession", "accepted_utc", "filed"))
                and not day["possible"] and day["state"] == "unmatched" and not pair["candidates"],
                "Missing filing was silently replaced")
    confirmed = [r for r in history["comparisons"] if r["group"] == "original" and r["status"] == "verified"]
    require(bool(confirmed) == primary["eligible_37"] and len(confirmed) <= 1
            and (not confirmed or confirmed[0]["form"] == event["form"]
                 and primary["forms"][event["form"]]["compared"] == "matched")
            and bool(primary["three"]) == primary["joint"], "Different earlier accounting duration")
    readings = {r["form"]: r["status"] for r in history["comparisons"] if r["group"] == "original"}
    mapped = event["form"]
    status = original["checks"][mapped]["current"] if mapped else None
    states = {}
    if mapped:
        require(facts["paired"] == bool(pair["candidates"]), "Missing historical reference")
        for kind in KINDS:
            require(all((role in facts[kind]) == (role == "current" or facts["paired"]) for role in ROLES),
                    "Incomplete role inventory")
            states[kind] = [facts[kind][role]["state"] if role in facts[kind] else "unmapped" for role in ROLES]
    return dict(i=i, cik=history["cik"], session=pair["session"], accession=event["accession"], form=mapped,
                filing=event["report_accession"], day=day["state"], possible=day["possible"], minute=source["timed"],
                single=primary["single"], label=primary["label"], original=status, accounting=states,
                earlier=readings.get(mapped), durations=primary["durations"], covered=primary["eligible_37"],
                original_joint=primary["three"], window=day["joint"], notices=changes(notice),
                tier="original" if primary["eligible_37"] else None, signed=primary["signed"],
                signed_page=bool(primary["shared"]), joint=primary["three"], diagnostics=[], additional=None,
                alternative_joint=None, sources=[pin(o) for o in (event, pair, original, primary, history, facts,
                                                                  source, day, notice)])


def additional(row, name, item):
    require(row["i"] == item["i"] and row["cik"] == item["cik"], "Changed event or registrant")
    match = item["form"] == row["form"]
    if name == "spacing":
        active, signed, timed = item["accounting"], item["signed"], item["signed"]
        possible, joint = item["clocks"]["joint"], item["joint"]
        require(item["overlap"] == bool(row["durations"]) and not (item["overlap"] and row["covered"]),
                "Original attachment overlap is not accounting overlap")
    else:
        active, signed, timed = item["verified"], item["signed"], item["matching_timed_page"]
        possible, joint = item["notice_joint"], item["table_joint"]
    require(possible == row["window"], "Different timing or release minute")
    row["diagnostics"].append([name, item["form"], match, active, item["earlier"], signed, timed, pin(item)])
    if active:
        require(match and row["tier"] is None and row["single"] and row["label"]
                and item["earlier"] == "verified" and joint == (row["window"] if signed and timed else None),
                "Unexpected duplicate, unsupported duration or fabricated joint window")
        row.update(tier=name, signed=signed, signed_page=bool(signed and timed), joint=joint, earlier=item["earlier"])
    elif match:
        require(not row["earlier"] or item["earlier"] == row["earlier"], "Different earlier veto")
        row["earlier"] = item["earlier"]


def annotate(rows, repeats, assumed):
    """Keep the original repeat veto and alternative statement reading out of every earlier tier."""
    pdf, wire = repeats
    a, b, c = (rows[i] for i in (81, 124, 149))
    require(a["i"] == pdf["i"] == 81 and b["i"] == wire["i"] == 124 and c["i"] == assumed["i"] == 149
            and pdf["original_excluded"] and wire["original_excluded"] and pdf["signed"] and not pdf["timed"]
            and not pdf["joint"] and a["tier"] == "spacing" and not a["signed"] and not a["joint"]
            and wire["signed"] and wire["timed"] and wire["joint"] == b["window"] and not b["tier"]
            and not c["tier"] and assumed["retained_veto"] and not assumed["calendar"]["timely"]
            and c["earlier"] == "statement" and c["cik"] == assumed["cik"] and not c["possible"],
            "Alternative readings cannot remove a veto or provide a clock")
    a.update(additional="pdf_without_time", alternative=pin(pdf))
    b.update(additional="repeated_tables", alternative=pin(wire), alternative_joint=wire["joint"])
    c.update(additional="dilution_labels", alternative=pin(assumed))
    for row in rows:
        require(not row["joint"] or row["joint"] == row["window"] and row["tier"] and row["signed_page"],
                "Joint clock requires all sources to be verified on the same duration")
        row["reason"] = reason(row)
        row["extended"] = alternative(row)


def measure(output):
    primary = locked(output / "primary-windows", PRIMARY)
    original = locked(output / "exhibit-only", EXHIBITS)
    prior = locked(output / "exhibit-earlier-readings", READINGS)
    notices = locked(output / "amendment-calendar", AMENDMENTS)
    extension = locked(output / "repeat-publication", REPEAT)
    assumed = locked(output / "assuming-pair", PAIRED)
    _, table = read_tables()
    _, _, statements = fixed(output)
    clock, periodic = packet(), evidence(output)
    require(pin(clock) == RESULT and pin(periodic) == DAYS and not prior["current_periodic_inputs"]
            and not original["periodic_inputs"], "Changed early evidence or timing")
    inputs = zip(table, frozen(), original["events"], primary["records"], prior["records"], statements["events"],
                 clock["records"], periodic["records"], notices["records"], strict=True)
    rows = [origins(i, *values) for i, values in enumerate(inputs)]
    require(len(rows) == len({r["accession"] for r in rows}) == 200
            and len({r["cik"] for r in rows}) == 174, "Changed event population")
    for name, digest in SUPPLEMENTS.items():
        checks = locked(output / (name + "-publication"), digest)["records"]
        require(len({(q["i"], q["form"]) for q in checks}) == len(checks), "Duplicate comparison")
        for check in checks:
            additional(rows[check["i"]], name, check)
    annotate(rows, extension["records"], assumed)
    return dict(records=rows, inputs=[PRIMARY, EXHIBITS, READINGS, AMENDMENTS, REPEAT, PAIRED, FIRST, CHECKS, RESULT,
                                      DAYS, *SUPPLEMENTS.values()], **SAFETY)


def describe(rows):
    def summary(selected):
        return dict(events=len(selected), issuers=len({r["cik"] for r in selected}))
    possible = [r for r in rows if r["possible"]]
    dated = [r for r in rows if r["tier"]]
    with_times = [r for r in dated if r["signed_page"]]
    complete = [r for r in rows if r["joint"]]
    extended = [r for r in rows if r["joint"] or r["alternative_joint"]]
    by_source = defaultdict(list)
    vetoes = defaultdict(list)
    for row in dated:
        by_source[row["tier"]].append(row)
    for row in possible:
        vetoes[row["reason"]].append(row["i"])
    return dict(all=summary(rows), original_pairs=sum(r["durations"] for r in rows),
                mapped=summary([r for r in rows if r["form"]]), possible=summary(possible),
                release_minute=summary([r for r in possible if r["minute"]]), accounting=summary(dated),
                timed=summary(with_times), joint=summary(complete), alternative=summary(extended),
                by_source={name: [len(v), sum(r["signed_page"] for r in v), sum(bool(r["joint"]) for r in v)]
                           for name, v in by_source.items()}, vetoes=vetoes,
                reasons=Counter(r["reason"] for r in rows),
                margins=[[r["i"], r["joint"] or r["alternative_joint"]] for r in extended],
                calendar=[r["i"] for r in rows if r["notices"]])


def report(output=OUTPUT, *, save=False):
    data = measure(output)
    require(pin(data) == PROOF, "Different reconciliation")
    return dict(proof=preserve(output, "joint-gaps", data, save=save), **describe(data["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
