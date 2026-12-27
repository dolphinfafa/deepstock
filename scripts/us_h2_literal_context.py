"""Literal punctuation and word overlap controls for the held 2024 H2 documents."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import re

from deepstock.strategies.us.sec_events import rules
from scripts.report_sec_departure_context import CONTINGENCY, NEGATION
from scripts.report_sec_role_links import APPOINTMENT, BOARD, POST, PRE
from scripts.report_us_h2_exhibit_language import (
    AREA, BASE, GUARDS, RECEIPTS, ROOT, SOURCE, STUDY, DataStore, all_files, checked_section, cohort, displayed,
    load, original_text, persist, phrases, pin, read, require,
)


LITERAL = "cd2596a5df28be8d8b407dd418d6f0162b3b126ea27e80ed8f5fd5b28655acc9"
FAMILIES = dict(resign="resignation", terminat="termination", depart="departure",
                step="step_down", separat="separation", dismiss="dismissal")
PUNCT = re.compile(r"[\n\r.!?:;]")
SHORT = re.compile(r"(?:\b(?:mr|mrs|dr|ms|prof|sr|jr)|\b[A-Z]|\b(?:[A-Z]\.)+[A-Z])\Z", re.I | re.ASCII)
BUSINESS = re.compile(r"\b(?:spin[- ]?off|spun[- ]off|separation\s+(?:of|into)\s+(?:the\s+)?"
                      r"(?:[a-z-]+\s+){0,3}(?:companies|business(?:es)?|units?|segments?|divisions?)|"
                      r"(?:business|corporate|operational)\s+separation)\b", re.I | re.ASCII)
CONTRACT = re.compile(r"\b(?:termination\s+of|terminate[ds]?)\s+(?:(?:a|the|its|an|their|his|her|our)\s+)?"
                      r"(?:[a-z-]+\s+){0,3}(?:agreement|contract|plan|lease|arrangement|merger|benefits?)\b",
                      re.I | re.ASCII)


def segments(text, *, join=False):
    """Split without stitching source documents. The second view ignores line breaks only."""
    if join:
        text = re.sub(r"[\n\r]+", " ", text)
    offset = 0
    for m in PUNCT.finditer(text):
        i = m.start()
        if m[0] == "." and ((i and text[i-1].isdecimal() and text[i+1:i+2].isdecimal())
                             or SHORT.search(text[max(offset, i-16):i])):
            continue
        if prefix := text[offset:i].strip():
            yield prefix
        offset = i + 1
    if suffix := text[offset:].strip():
        yield suffix


def family(m):
    label, = [v for k, v in FAMILIES.items() if m[0].lower().startswith(k)]
    return label


def disjoint(x, y):
    return x.end() <= y.start() or y.end() <= x.start()


def scope(text):
    result = set()
    terms = list(rules.DEPARTURE.finditer(text))
    causes = list(rules.ABRUPT.finditer(text))
    if any(NEGATION.search(text, 0, m.start()) for m in terms + causes):
        result.add("negation")
    if any(CONTINGENCY.search(text, 0, m.start()) for m in terms + causes):
        result.add("contingency")
    if any(not disjoint(a, b) for a in terms for b in causes):
        result.add("shared_token")
    if any(disjoint(a, b) for a in terms for b in causes):
        result.add("separate_marker")
    for k, rx in (("planned", rules.PLANNED), ("appointment", APPOINTMENT), ("board", BOARD),
                  ("business", BUSINESS), ("contract", CONTRACT)):
        if rx.search(text):
            result.add(k)
    return result


def spans(text, *, join=False):
    pairs, flags, direct = set(), set(), set()
    for part in segments(text, join=join):
        positions = [role for role, r in rules.ROLE.items() if r.search(part)]
        words = [family(m) for m in rules.DEPARTURE.finditer(part)]
        if not (positions and words):
            continue
        pairs.update(role + "/" + word for role in positions for word in words)
        found = scope(part)
        flags.update(found)
        if PRE.search(part) or POST.search(part):
            direct.update(found | {"linked"})
    return dict(pairs=sorted(pairs), warnings=sorted(flags), direct=sorted(direct))


def examine(text, old=None):
    prior = phrases(text)
    require(old is None or old == prior, "Original role or direct grammar changed")
    words = sorted({family(m) for m in rules.DEPARTURE.finditer(text)})
    require(bool(words) == prior["departure"], "Lost departure term")
    return dict(roles=prior["roles"], explicit=prior["explicit"], words=words, complete=sorted(scope(text)),
                split=spans(text), joined=spans(text, join=True))


def replay():
    earlier = load(BASE / AREA / "exhibit-language", STUDY)
    require(read() == earlier, "Different filing or exhibit language")
    ledger, files = all_files()
    require(pin(ledger) == RECEIPTS, "Different SEC exhibits")
    groups = defaultdict(dict)
    for html, record in files:
        instance = groups[record["request"]["i"]]
        require(record["evidence"] not in instance, "Repeated exhibit")
        instance[record["evidence"]] = displayed(html)
    originals, keys = cohort(SOURCE)
    rows, store = [], DataStore(ROOT)
    for i, (row, key, prior) in enumerate(zip(originals, keys, earlier["records"], strict=True)):
        text, _ = original_text(SOURCE, store, row)
        section = checked_section(text, row)
        attachments = prior["attachments"]
        require(key == prior["filing"] and groups[i].keys() == attachments.keys(), "Different document identity")
        primary = examine(section, prior["primary"])
        supplemental = [examine(groups[i][tag], attachments[tag]["visible"]) for tag in sorted(attachments)]
        rows.append(dict(filing=key, primary=primary, supplemental=supplemental))
    require(len(rows) == 117 and sum(len(v["supplemental"]) for v in rows) == len(files) == 67,
            "Incomplete public cohort")
    return dict(host="quantitative", prior=STUDY, records=rows, **GUARDS)


def flags(result):
    labels = {"documents"}
    if result["roles"] and result["words"]:
        labels.add("both")
        labels.update("document_" + v for v in result["complete"])
    if result["explicit"]:
        labels.add("direct")
    for view in ("split", "joined"):
        row = result[view]
        if row["pairs"]:
            labels.add(view)
        labels.update(view + "_" + v for v in row["warnings"])
        labels.update(view + "_direct_" + v for v in row["direct"])
    if result["split"]["pairs"] != result["joined"]["pairs"]:
        labels.add("different_pairs")
    return labels


def counts(rows):
    totals = {}
    for k, source in (("primary", [r["primary"] for r in rows]),
                      ("supplemental", [d for r in rows for d in r["supplemental"]])):
        totals[k] = Counter(flag for entry in source for flag in flags(entry))
    return totals


def report(*, save=False):
    packet = replay()
    require(pin(packet) == LITERAL, "Different literal observations")
    if save:
        persist(BASE / AREA / "literal", packet)
    return dict(proof=LITERAL, counts=counts(packet["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
