"""Offline measurement of joined filing headings and the evidence in leadership departure tags."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re

from scripts.report_us_departure_extracts import (
    AREA, ENDPOINTS, EXTRACTS, GUARDS, KEYS, RECEIPTS, ROOT, STRICT, RELAXED, build, fingerprint,
    load, normalize, persist, pin, read_all, require, rules, select,
)

PUBLIC = "d79ed349a00bb1a04511d5fc31d840a503883af8b6757a15ee8bbc1e9fd713cf"
RESULT = "d1b44adb071609d7133affda9137f1e4fbd7f280e09000e79311f5c36f047317"
JOINED = re.compile(r"(\bitems?\s*\d{1,2}\.\d{2})(?=[a-z])", re.I | re.ASCII)
TAGS = {"ceo_departure", "cfo_departure"}
OTHER = {"director_departure", "executive_officer_departure", "ceo_appointment", "cfo_appointment",
         "director_appointment", "executive_officer_appointment", "executive_compensation_change"}


def diagnostic(accession, text):
    before = rules.item_section(text, "5.02")
    copy, count = JOINED.subn(r"\1 ", text)
    after = rules.item_section(copy, "5.02")
    require(normalize(copy) == normalize(text), "Diagnostic changed more than spacing")
    old, new = normalize(before), normalize(after)
    reason = "literal" if STRICT.search(text) else "joined" if RELAXED.search(text) else "none"
    return dict(before=fingerprint(accession, "section", old), after=fingerprint(accession, "section", new),
                original=bool(before), extracted=bool(after), reason=reason, alterations=count, changed=old != new)


def categories(records):
    totals, overlap = Counter(), Counter()
    terms = {tag: Counter() for tag in sorted(TAGS)}
    for item in records:
        tags = [row["taxonomy"][2] for row in item["labels"]]
        visible = set(tags)
        wanted = TAGS & visible
        if not wanted:
            continue
        totals.update(filings=1, both=int(wanted == TAGS), body_direct=int(item["text"]["direct"]),
                      section_direct=int(item["section"]["direct"]))
        overlap.update(visible & (OTHER | TAGS))
        for row, label in zip(item["labels"], tags, strict=True):
            if label not in TAGS:
                continue
            details = row["checks"]
            state = "matched" if details["in_section"] else "body_only" if details["in_text"] else "not_located"
            role = details[label.split("_")[0]]
            terms[label].update(rows=1, short=details["short"], empty=details["empty"],
                                role=role, direct=details["direct"], exit=details["departure"],
                                role_and_exit=role and details["departure"], appointment=details["appointment"],
                                neither=not role and not details["departure"])
            terms[label][state] += 1
    for result in terms.values():
        require(result["rows"] == sum(result[k] for k in ("matched", "body_only", "not_located"))
                == result["role"] + result["exit"] - result["role_and_exit"] + result["neither"],
                "Inconsistent tag rows")
    require(totals["filings"] + totals["both"] == sum(overlap[tag] for tag in TAGS),
            "Inconsistent tag coverage")
    return dict(filings=totals, intersections=overlap, cited_passages=terms)


def aggregate(rows):
    summary, missing = Counter(), Counter()
    for item in rows:
        before, after = item["original"], item["extracted"]
        summary.update(filings=1, spaces=item["alterations"], affected=item["alterations"] > 0,
                       original=before, extracted=after, fresh=after and not before, lost=before and not after,
                       changed_existing=before and after and item["changed"],
                       unchanged_existing=before and after and not item["changed"])
        if not before:
            missing[item["reason"]] += 1
    require(summary["filings"] == summary["original"] + sum(missing.values())
            and summary["extracted"] == summary["original"] + summary["fresh"] - summary["lost"],
            "Inconsistent diagnostic counts")
    return dict(sections=summary, missing=missing)


def comparison(root):
    base = root / "artifacts/research" / AREA
    original, details = build(root)
    require(pin(original) == RECEIPTS and pin(details) == EXTRACTS and details == load(base / "results", EXTRACTS)
            and original == load(base / "matches", RECEIPTS), "Change to provider evidence")
    keys, old, added, _ = read_all(root)
    responses = old | added
    observations, requests = [], []
    path = ENDPOINTS[1]
    for key, existing in zip(keys, original["matches"], strict=True):
        acc = key[1]
        texts, _ = select(key, responses[path, acc], path)
        require(len(texts) == 1 and texts[0]["form_type"] == "8-K", "Missing original text")
        separated = diagnostic(acc, texts[0]["items_text"])
        require(existing[:2] == [key, separated["before"]], "Baseline receipt changed")
        observations.append(separated)
        requests.append([key, separated["after"]])
    public = dict(host="server", source=RECEIPTS, keys=KEYS, sections=requests, **GUARDS)
    packet = dict(host="server", original=EXTRACTS, public=pin(public), diagnostics=observations,
                  counts=dict(**aggregate(observations), categories=categories(details["details"])), **GUARDS)
    return public, packet


def report(root=ROOT, *, save=False):
    public, results = comparison(root)
    require(pin(public) == PUBLIC and pin(results) == RESULT, "Different analysis of 2024 originals")
    if save:
        base = root / "artifacts/research" / AREA
        persist(base / "headings", public)
        persist(base / "separation", results)
    return dict(proof=pin(results), public=pin(public), results=results["counts"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
