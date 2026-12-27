"""Bind eight amendment leads to their event, fiscal original and available Item 4.02 primary evidence."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta
import gzip
import json

from deepstock.data.store import DataStore, ROOT
from deepstock.strategies.us.sec_events import rules
from scripts.capture_sec_periodic_pairs import document_url, verified
from scripts.report_sec_amendment_calendar import (
    LOCKS, OUTPUT, PROOF as CALENDAR, SOURCE, locked, metadata, pin, preserve, require,
)
from scripts.report_sec_prior_control import CONTROL


LINKS = {
    "0001628280-24-008055": (9, "non_reliance", "0001628280-24-003716"),
    "0001193125-24-037988": (35, "current", "0000829224-24-000013"),
    "0000950170-23-062419": (55, "prior", "0000950170-23-017233"),
    "0000813672-24-000091": (80, "same_day_item", "0000813672-24-000083"),
    "0001393612-24-000074": (92, "current", "0001393612-24-000032"),
    "0001193125-24-265265": (92, "non_reliance", "0001393612-24-000028"),
    "0001156039-23-000102": (112, "prior", "0001156039-23-000088"),
    "0000007084-24-000034": (175, "non_reliance", "0000007084-24-000056"),
}
CONTEXT = {
    9: ("annual_release_financial_position_and_cash_flows", (
        "balance sheet and statement of cash flows",
        "earnings release and related materials for the year ended December 31, 2023",
        "should no longer be relied upon related to these specific matters")),
    92: ("quarter_in_list_of_prior_periods", (
        "fiscal quarters ended March 31, 2023", "March 31, 2024 and June 30, 2024",
        "should no longer be relied upon and should be restated")),
    175: ("earlier_segment_disclosures", (
        "fiscal year 2023 Form 10-K", "first and second quarters of 2024",
        "restate the segment information disclosure", "should no longer be relied upon", "intersegment")),
}


def identify(rows, key, expected=None):
    originals = [r for r in rows if r["accession"] == key]
    require(len(originals) == 1, "Missing or duplicate record")
    row, = originals
    if expected is not None:
        require(pin(row) == expected["source"] and int(row["cik"]) == expected["cik"]
                and row["form"] == expected["form"] and row["report_date"] == expected["period"]
                and row["filing_date"] == expected["filed"], "Wrong metadata or period")
    return document_url(int(row["cik"]), key, row["primary_document"])


def scope(i, section):
    label, phrases = CONTEXT[i]
    normalized = " ".join(section.casefold().split())
    positions = [normalized.find(s.casefold()) for s in phrases]
    require(positions[0] >= 0 and all(b > a for a, b in zip(positions, positions[1:])),
            "Scope phrases missing or changed")
    return dict(description=label, section=pin(section), offsets=positions)


def primary(i, target, url, base, store):
    acc = target["accession"]
    require(target["form"] == "8-K" and "4.02" in target["items"] and i in CONTEXT, "Wrong notice or issue")
    path = base / "documents" / acc[:10] / (acc + ".json.gz")
    data = json.loads(gzip.decompress(path.read_bytes()))
    require(data["accession"] == acc and data["url"] == url and data["cik"] == target["cik"]
            and sorted(data["items"]) == target["items"], "Wrong primary identity")
    body, ref = verified(store, url, data["capture_version"])
    observed = datetime.fromisoformat(data["observed_at"])
    require(observed.utcoffset() == timedelta(0) and observed == datetime.fromisoformat(ref["observed_at"])
            and observed >= datetime.fromisoformat(target["accepted"])
            and rules.html_to_text(body) == data["text"], "Different primary receipt, text or time")
    section = rules.item_section(data["text"], "4.02")
    return dict(original=pin(data), receipt=ref, **scope(i, section))


def links(event):
    for search in event["searches"]:
        for term in search["amendments"]:
            require(term["link"] == "unique" and term["preceding"] == search["originals"]
                    and len(term["preceding"]) == 1 and term["record"]["period"] == search["end"]
                    and term["record"]["form"] == search["form"] + "/A", "Ambiguous amendment")
            yield search["role"], term, term["preceding"][0], search["source"]
    for kind in ("non_reliance", "same_day_item"):
        for term in event[kind]:
            yield kind, term, event["anchor"]["accession"], "issuer"


def match(event, control, role, term, original, rows):
    i = event["i"]
    row = term["record"]
    key = row["accession"]
    anchor = event["anchor"]
    require(LINKS.get(key) == (i, role, original) and i == control["i"] and row["cik"] == anchor["cik"],
            "Unexpected notice, reference or event")
    if role in {"current", "prior"}:
        require(row["form"] == "10-Q/A" and any(v["accession"] == original and int(v["cik"]) == row["cik"]
                and v["report_date"] == row["period"] and v["form"] == "10-Q" for v in rows),
                "Different periodic original")
    else:
        require(original == anchor["accession"] and (role != "same_day_item" or row["form"] == "8-K/A"
                and row["period"] == anchor["period"] and "2.02" in row["items"]), "Inconsistent results notice")
    return dict(i=i, event=anchor["accession"], role=role, accession=key,
                url=identify(rows, key, row), reference=identify(rows, original), term=pin(term),
                filed=row["filed"], period=row["period"], timing=term["timing"], days=term["day_delta"],
                earlier=bool(control["matched"]), timed=control["timed"], joint=control["joint"])


def measure():
    data = locked(OUTPUT / "amendment-calendar", CALENDAR)
    controls = locked(OUTPUT / "exhibit-earlier-control", CONTROL)
    records = data["records"]
    group = controls["records"]
    require(len(group) == len(records) == 200 and sum(bool(r["matched"]) for r in group) == 37
            and all(bool(r["matched"]) == r["full"] for r in group)
            and sum(r["timed"] for r in group) == 35 and sum(r["joint"] for r in group) == 4,
            "Different pre-event comparison set")
    issuers = metadata({r["anchor"]["cik"] for r in records})
    store = DataStore(ROOT)
    findings = {}
    for i, (event, control) in enumerate(zip(records, group, strict=True)):
        require(event["i"] == control["i"] == i, "Different event ordering")
        rows = issuers[str(event["anchor"]["cik"])]
        for role, term, original, source in links(event):
            entry = match(event, control, role, term, original, rows)
            key = entry["accession"]
            require(key not in findings, "Unexpected repeated lead")
            detail = primary(i, term["record"], entry["url"], SOURCE, store) if role == "non_reliance" else None
            findings[key] = dict(entry, source=source, primary=detail)
    require(findings.keys() == LINKS.keys() and {x["i"] for x in findings.values() if x["primary"]} == CONTEXT.keys(),
            "Missing or changed primary coverage")
    return dict(findings=findings, sources=[CALENDAR, CONTROL], outcomes_examined=False, eps_revisions_inferred=0,
                **dict(LOCKS, current_periodic_inputs=True))


def report(*, save=False):
    data = measure()
    require(pin(data) == "bff9b58bdcaf466a4534161948f10379db14a1e4db1988b9bf4d6bba7284048a", "Different primary or prior-only checks")
    rows = list(data["findings"].values())
    return dict(proof=preserve(OUTPUT, "amendment-context", data, save=save), leads=len(rows),
                events=len({r["i"] for r in rows}), primary=sum(bool(r["primary"]) for r in rows),
                overlaps={k: sorted({r["i"] for r in rows if r[k]}) for k in ("earlier", "timed", "joint")},
                outcomes_examined=False, eps_revisions_inferred=0, **dict(LOCKS, current_periodic_inputs=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
