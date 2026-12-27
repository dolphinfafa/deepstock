"""Recover explicit quarter ends from the original results item for six unclear exhibits, before report lookups."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime
import gzip
from hashlib import sha256
import json
import re

from deepstock.strategies.us.sec_events import rules, sessions
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_other_exhibits import (
    PILOT, SOURCE, body, document_url, files, href_names, pin,
)
from scripts.report_sec_periodic_coverage import (
    EVENTS, MONTHS, REVIEW, REVIEW_SHA, TEXT, canonical, require, select, text_sha256,
)
from scripts.report_sec_primary_windows import PRIMARY, OUTPUT, locked
from scripts.report_sec_prior_metadata import LOCKS
from scripts.sec_primary_issuers import check


ORIGINAL = {
    "date_unclear": (23, 50, 70, 92, 171, 174),
    "preliminary": (90, 113, 169, 178),
    "presentation": (26, 99, 181),
    "no_exhibit": (31, 59),
    "subsidiary": (29,),
    "operations": (100,),
}
NAMES = {
    23: "Stanley Black & Decker, Inc.", 50: "Devon Energy Corporation", 70: "Principal Financial Group, Inc.",
    92: "Discover Financial Services", 171: "Citizens Financial Group, Inc.", 174: "Trimble Inc.",
}
ENDING = re.compile(r"\b(quarter|quarterly period) ended (" + "|".join(MONTHS) +
                    r") ([0-9]{1,2}), ([0-9]{4})(?=[., ]|$)", re.I)
BLOCK = re.compile(r"\b(prior|previous|preliminary|expected|anticipates?|estimated|guidance|subsidiary|"
                   r"projected|forecast|unauthorized|not|would|will)\b", re.I)
RESULT = re.compile(r"\b(?:announced|issued|released)\b[^.]{0,140}\b(?:results|financial information)\b", re.I)


def explicit(text, name, session):
    """Match the current announcement clause only. Footnotes, balance dates and calendar inference are excluded."""
    section = " ".join(text.split())
    prefix = re.match(r"^\.? ?Results of Operations and Financial Condition\.? On ", section, re.I)
    require(prefix and section.count(name) == 1 and prefix.end() <= section.index(name) <= 110,
            "Wrong company or item heading")
    first = section.index(name) + len(name)
    sentence = section[first:].split(". ", 1)[0]
    found = list(ENDING.finditer(sentence))
    if not found:
        return None
    require(len(found) == 1 and not BLOCK.search(sentence), "Ambiguous date or announcement status")
    hit, = found
    require(RESULT.search(sentence[:hit.start()]), "Not the results announcement")
    month = MONTHS.index(hit[2].title()) + 1
    end = date(int(hit[4]), month, int(hit[3]))
    require(end < session, "Unfinished reporting period")
    return dict(end=end.isoformat(), form="10-Q", offset=first + hit.start(), phrase=pin(hit[0]),
                sentence=pin(sentence))


def check_event(i, event, item, old, evidence):
    acc = event["accession"]
    require(i == int(old["index"]) == item["n"] == evidence["i"] and event["form"] == "8-K"
            and acc == item["accession"] == evidence["accession"] == old["accession"]
            and event["cik"] == item["cik"] == evidence["cik"] and not old["period"]
            and i in ORIGINAL.get(old["review"], ()), "Changed original or event index")
    session = date.fromisoformat(event["session"])
    require(datetime.fromisoformat(event["decision_cutoff"]) == sessions.decision_cutoff(session),
            "Changed results cutoff")
    primary, others = files(PILOT, acc)
    main = event["primary_document"]
    raw, _, ref = body(PILOT, event, main, primary)
    reading = dict(i=i, cik=event["cik"], accession=acc, primary=pin(ref), **check(raw, event, others))
    require(reading == evidence and reading["single"] and all(reading["item"])
            and all(link["direct"] and link["visible"] for link in reading["links"].values())
            and set(others) <= href_names(raw), "Issuer, item or direct attachment changed")
    name = item["exhibit"] if others else main
    require(len(others) == item["exhibits"] and (not others or name in others)
            and bool(others) == (old["review"] != "no_exhibit")
            and document_url(event["cik"], acc, name) == old["source"], "Attachment selection changed")
    attachments = []
    for filename, identity in sorted(others.items()):
        _, words, receipt = body(PILOT, event, filename, identity)
        chosen = filename == name
        if chosen:
            require(words == item["text"], "Different original exhibit")
        attachments.append(dict(original=chosen, receipt=pin(receipt), version=identity, text=pin(words)))
    section = rules.item_section(rules.html_to_text(raw), "2.02")
    require(section, "No original results section")
    description = old["review"]
    dated = explicit(section, NAMES[i], session) if description == "date_unclear" else None
    return dict(i=i, accession=acc, cik=event["cik"], primary=primary, item=pin(section),
                url=document_url(event["cik"], acc, main), section_chars=len(section),
                attachments=attachments, status=description, date_evidence=dated)


def measure():
    require(text_sha256(REVIEW) == REVIEW_SHA, "Different period review")
    with REVIEW.open(encoding="ascii", newline="") as stream:
        labels = list(csv.DictReader(stream))
    events = list(select(SOURCE / EVENTS))
    selected = json.loads(gzip.decompress((PILOT / "text-01.json.gz").read_bytes()))
    original = locked(OUTPUT / "primary-issuers", PRIMARY)
    require(len(events) == len(selected) == len(labels) == len(original["records"]) == 200
            and sha256(canonical(selected)).hexdigest() == TEXT and not original["periodic_inputs"],
            "Unbound text or parent evidence")
    records = [check_event(i, events[i], selected[i], r, original["records"][i])
               for i, r in enumerate(labels) if not r["period"]]
    require([v["i"] for v in records] == sorted(i for group in ORIGINAL.values() for i in group),
            "Different blanks")
    return dict(sources=[REVIEW_SHA, PRIMARY, TEXT], records=records, original_changed=False,
                submissions_used=False, outcomes_examined=False, **LOCKS)


PROOF = "2bd5d5c65bab85c5e304c68b253888142de9f4121e98373d7053dbf01f89f6fa"


def report(*, save=False):
    evidence = measure()
    require(pin(evidence) == PROOF, "Changed primary dates")
    records = evidence["records"]
    return dict(proof=preserve(OUTPUT, "missing-dates", evidence, save=save),
                reasons=Counter(v["status"] for v in records), checked=len(records),
                attachments=sum(len(v["attachments"]) for v in records),
                explicit={str(v["i"]): v["date_evidence"]["end"] for v in records if v["date_evidence"]},
                submissions_used=False, outcomes_examined=False, **LOCKS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
