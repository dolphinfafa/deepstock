"""Verify complete normalized passage receipts on the original SEC host. No text leaves the local archive."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json

from scripts.capture_us_departure_sources import AREA, GUARDS, KEYS, ROOT, SHA, load, persist, pin, require
from scripts.report_us_departure_extracts import CAPTURE, MINIMUM, RECEIPTS, fingerprint, prefix
from scripts.report_us_departure_sample import NATIVE, source

MATCHES = RECEIPTS
CHECKED = "4ba373722e7ce3b76b0c883a7643e4418f2f62dad3650a50c09a032c6637eb27"
GROUPS = ("direct", "negated", "conditional", "board", "appointment", "shared")


def validate(ref):
    require(type(ref) is list and len(ref) == 2 and type(ref[0]) is int and ref[0] >= MINIMUM
            and isinstance(ref[1], str) and SHA.fullmatch(ref[1]), "Unusable excerpt digest")


def contained(acc, full, references):
    """Search only a supplied body at the specified lengths for complete normalized passages."""
    wanted = defaultdict(set)
    for pair in references:
        validate(pair)
        n, proof = pair
        wanted[n].add(proof)
    domain = prefix(acc, "support")
    result = set()
    for n, checks in wanted.items():
        for start in range(len(full) + 1 - n):
            digest = domain.copy()
            digest.update(full[start:start+n].encode())
            key = digest.hexdigest()
            if key in checks:
                result.add((n, key))
                checks.remove(key)
                if not checks:
                    break
    return result


def compare(row, packet, evidence):
    key, section_ref, refs = packet
    sec, full = evidence
    require(row["filing"] == key and pin(sec) == row["section"] and pin(full) == row["body"]
            and full and sec, "Changed local identity or normalized extract")
    if section_ref is not None:
        validate(section_ref)
    for pair in refs:
        validate(pair)
    require(refs == sorted(refs) and len({tuple(p) for p in refs}) == len(refs), "Repeated passage receipt")
    acc = key[1]
    same = section_ref is not None and fingerprint(acc, "section", sec) == section_ref
    inside = contained(acc, sec, refs)
    remaining = [r for r in refs if tuple(r) not in inside]
    elsewhere = contained(acc, full, remaining)
    outcomes = ["section" if tuple(r) in inside else "body" if tuple(r) in elsewhere else "unverified" for r in refs]
    require(len(inside) + len(elsewhere) == len(refs) - outcomes.count("unverified"), "Wrong evidence count")
    return dict(filing=key, available=section_ref is not None, equal=same,
                groups=[k for k in GROUPS if row[k]], passages=outcomes)


def counts(rows):
    review = Counter(x for r in rows for x in r["passages"])
    metrics = Counter()
    for r in rows:
        states = set(r["passages"])
        require(states <= {"section", "body", "unverified"} and (not r["equal"] or r["available"]),
                "Invalid comparison outcome")
        metrics.update(filings=1, supplied=int(r["available"]), equal=int(r["equal"]),
                       queries=int(bool(states)), in_section=int("section" in states),
                       anywhere=int(bool(states & {"section", "body"})),
                       other_only=int("body" in states and "section" not in states),
                       all_in_section=int(states == {"section"}),
                       all_verified=int(bool(states) and "unverified" not in states),
                       any_unverified=int("unverified" in states),
                       none_verified=int(states == {"unverified"}))
    require(metrics["queries"] == metrics["anywhere"] + metrics["none_verified"]
            == metrics["all_verified"] + metrics["any_unverified"]
            and metrics["anywhere"] == metrics["in_section"] + metrics["other_only"],
            "Passage and filing totals disagree")
    return dict(observations=metrics, distinct_within_filing=review)


def replay(root, *, progress=False):
    native, public, local = source(root, include_text=True)
    request = load(root / "artifacts/research" / AREA / "matches", MATCHES)
    require(pin(native) == NATIVE and pin(public) == KEYS and request["host"] == "server"
            and request["source"] == CAPTURE and request["keys"] == KEYS
            and [ref[0] for ref in request["matches"]] == public["filings"]
            and len(request["matches"]) == len(local) == 117, "Unbound filing comparison")
    rows = []
    for row, receipt in zip(native["records"], request["matches"], strict=True):
        item = compare(row, receipt, local[row["filing"][1]])
        rows.append(item)
        if progress and len(rows) % 20 == 0:
            print("checked", len(rows), flush=True)
    summary = {"all": counts(rows)}
    for k in GROUPS:
        summary[k] = counts([item for item in rows if k in item["groups"]])
    return dict(host="quantitative", original=NATIVE, requests=MATCHES, records=rows, results=summary, **GUARDS)


def report(root=ROOT, *, save=False, progress=False):
    data = replay(root, progress=progress)
    require(pin(data) == CHECKED, "Changed passage or section comparison")
    if save:
        persist(root / "artifacts/research" / AREA / "checked", data)
    return dict(proof=pin(data), results=data["results"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
