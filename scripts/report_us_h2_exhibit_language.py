"""Local comparisons of original Item 5.02 and its retained Exhibit 99 documents, with no new event labels."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
import json
import re

from deepstock.strategies.us.sec_events import rules
from scripts.capture_us_h2_exhibits import (
    AREA, BASE, EVIDENCE, GUARDS, RECEIPTS, ROOT, SOURCE, all_files, load, persist, pin, require, sessions,
)
from scripts.report_sec_periodic_sections import structural
from scripts.report_sec_role_links import NAMED, links
from scripts.report_us_departure_sample import (
    DataStore, LEDGER, NATIVE, PINS, RESULTS, checked_section, cohort, descriptors, digest, normalize, original_text,
)
from scripts.report_us_h2_exhibit_inventory import parse

STUDY = "65cf1711d13e9cafd062d0028f5393143ea0def9a192b4348001757fe4725fad"
MONTHS = "january february march april may june july august september october november december".split()
STAMP = re.compile(r"\b(" + "|".join(MONTHS + [m[:3] for m in MONTHS] + ["sept"]) +
                   r")\.?\s+([0-3]?[0-9])(?:st|nd|rd|th)?\s*,?\s+([12][0-9]{3})\b", re.I)
CLOCK = re.compile(r"\b(?:[01]?[0-9]|2[0-3])(?::[0-5][0-9])?\s*(?:[ap]\.?m\.?)\s*"
                   r"(?:(?:[ecmp][sd]?t|utc|gmt)\b|(?:eastern|central|mountain|pacific)\b)", re.I)


def displayed(html):
    """Mirror the structural reader, additionally excluding template content."""
    if not re.search(r"<template\b", html, re.I):
        return structural(html)["text"]
    from lxml import etree

    document = parse(html)
    for node in document.xpath("//template"):
        node.clear(keep_tail=True)
    return structural(etree.tostring(document, encoding="unicode", method="html"))["text"]


def dates(text, accepted):
    opening = text[:1000]
    found = []
    for m in STAMP.finditer(opening):
        month = next(j for j, s in enumerate(MONTHS, 1) if s.startswith(m[1].lower()[:3]))
        try:
            when = date(int(m[3]), month, int(m[2]))
        except ValueError:
            continue
        found.append(when.isoformat())
    stamp = datetime.fromisoformat(accepted)
    require(stamp.utcoffset() is not None, "Unknown acceptance zone")
    day = stamp.astimezone(sessions.NEW_YORK).date().isoformat()
    distinct = sorted(set(found))
    if not distinct:
        status = "no_day"
    elif len(distinct) > 1:
        status = "ambiguous"
    else:
        status = "earlier" if distinct[0] < day else "later" if distinct[0] > day else "same_day"
    return dict(positions=len(found), days=distinct, relation=status, clock=bool(CLOCK.search(opening)))


def phrases(text):
    base = links(text)
    roles = sorted(k for k, pattern in rules.ROLE.items() if pattern.search(text))
    attached = [k for k in roles if base[k]]
    return dict(roles=roles, departure=bool(rules.DEPARTURE.search(text)), planned=bool(rules.PLANNED.search(text)),
                abrupt_marker=bool(rules.ABRUPT.search(text)), appointment=bool(base["appointment"]),
                board=bool(base["director"]), explicit=attached, named=bool(base["named_officer"]))


def paired(text):
    """Keep full literal matches in memory only, separately by attached office."""
    matches = set()
    for rx in NAMED:
        for m in rx.finditer(text):
            roles = [r for r, pat in rules.ROLE.items() if pat.search(m[0][m.end("name")-m.start():])]
            if len(roles) == 1:
                name = normalize(m["name"])
                if name:
                    matches.add((name, roles[0]))
    return matches


def compare(original, html, accepted, indication):
    native = rules.html_to_text(html)
    visible = displayed(html)
    first = phrases(original)
    old = phrases(native)
    new = phrases(visible)
    common = sorted(set(first["explicit"]) & set(new["explicit"]))
    matches = paired(original) & paired(visible)
    require(all(k in common for _, k in matches), "Unverified office linkage")
    return dict(native=old, visible=new, same_flags=old == new, same_letters=normalize(native) == normalize(visible),
                nonempty=bool(normalize(visible)), release=indication, dates=dates(visible, accepted),
                office=common, same_person=sorted({k for _, k in matches}), data=pin([pin(native), pin(visible)]))


def read():
    stored = load(BASE / AREA / "exhibit-receipts", RECEIPTS)
    observed, pairs = all_files()
    require(observed == stored, "Different SEC exhibit evidence")
    assignments = load(BASE / AREA / "exhibit-inventory", EVIDENCE)["records"]
    groups = defaultdict(list)
    for html, record in pairs:
        q = record["request"]
        assigned = assignments[q["i"]]
        label = assigned["links"]["documents"][q["url"].rsplit("/", 1)[-1]]
        require(label["status"] == "label" and pin(label) == q["label"]
                and assigned["filing"] == [q["cik"], q["accession"], q["filed"]], "Different primary attachment")
        groups[q["i"]].append((html, record, label["release"]))
    original, keys = cohort(SOURCE)
    store = DataStore(ROOT)
    results, evidence = [], []
    for index, row in enumerate(original):
        text, receipt = original_text(SOURCE, store, row)
        old = descriptors(row, text, receipt)
        evidence.append(old)
        section = checked_section(text, row)
        primary = phrases(section)
        require(old["filing"] == keys[index] == assignments[index]["filing"]
                and bool(primary["explicit"]) == old["direct"] and old["appointment"] == primary["appointment"],
                "Different primary or prior interpretation")
        files = {}
        for html, record, release in groups[index]:
            result = compare(section, html, record["request"]["accepted"], release)
            files[record["evidence"]] = result
        results.append(dict(filing=keys[index], primary=primary, attachments=files))
    expected = dict(source=PINS[RESULTS], ledger=PINS[LEDGER], records=evidence, **GUARDS)
    require(pin(expected) == NATIVE and digest(SOURCE / LEDGER) == PINS[LEDGER] and len(results) == 117
            and sum(len(r["attachments"]) for r in results) == 67, "Different 2024 evidence")
    return dict(host="quantitative", source=RECEIPTS, native=NATIVE, records=results, **GUARDS)


def labels(v):
    f = v["visible"]
    return dict(documents=True, release=v["release"], visible=v["nonempty"], office=bool(f["roles"]),
                departure=f["departure"], together=bool(f["roles"] and f["departure"]),
                explicit=bool(f["explicit"]), planned=f["planned"], named=f["named"], board=f["board"],
                appointment=f["appointment"], appointment_no_explicit=f["appointment"] and not f["explicit"],
                shared=bool(v["office"]), same_person=bool(v["same_person"]),
                changed=v["same_flags"] is False, different_text=v["same_letters"] is False)


def count(records):
    primary, docs, filings, subset = Counter(), Counter(), Counter(), Counter()
    dates_summary, matrix = Counter(), Counter()
    for r in records:
        old = r["primary"]
        primary.update({k: int(bool(v)) for k, v in old.items()})
        papers = list(r["attachments"].values())
        states = [labels(p) for p in papers]
        for v, flags in zip(papers, states, strict=True):
            docs.update({k: int(f) for k, f in flags.items()})
            if v["release"]:
                subset.update({k: int(f) for k, f in flags.items()})
            dates_summary[v["dates"]["relation"]] += 1
            dates_summary["clock"] += int(v["dates"]["clock"])
        filings.update({k: int(any(f[k] for f in states)) for k in states[0]} if states else {})
        relation = ("missing" if not papers else "same_office" if any(v["shared"] for v in states)
                    else "other_explicit" if any(f["explicit"] for f in states) else "no_explicit")
        matrix[("direct" if old["explicit"] else "no_direct") + "_" + relation] += 1
    return dict(events=len(records), original=primary, documents=docs, with_release_label=subset,
                filings=filings, dates=dates_summary, paired=matrix)


def report(*, save=False):
    packet = read()
    require(pin(packet) == STUDY, "Different SEC language review")
    if save:
        persist(BASE / AREA / "exhibit-language", packet)
    return dict(proof=pin(packet), summary=count(packet["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
