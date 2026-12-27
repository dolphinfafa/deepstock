"""Recover original punctuation at the fixed normalized H2 support positions on the filing host."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import unicodedata

from scripts.report_us_departure_passages import (
    AREA, CHECKED, GUARDS, MATCHES, NATIVE, ROOT, compare, load, persist, pin, prefix, require, validate,
)
from scripts.report_us_departure_sample import descriptors, normalize
from scripts.report_us_h2_disclosure_roles import ROLES, evidence
from scripts.us_h2_literal_context import (
    BASE, CONTINGENCY, NEGATION, SOURCE, DataStore, checked_section, cohort, examine, original_text, rules, segments,
)

POSITIONS = "9eb8ed707de18cafbb33cf6c1400440d8663792e7945f19f9eaa8deb4dfdc61a"
OUTPUT = "21006c6234412c12f29627de661d322f152a572ec75d7d969dd431bedec3383e"


def indices(text):
    """Offset of the source character for each emitted alphanumeric, or no mapping for joint normalization."""
    converted = [normalize(c) for c in text]
    combined = normalize(text)
    if "".join(converted) != combined:
        return combined, None
    return combined, [i for i, s in enumerate(converted) for _ in s]


def locations(acc, whole, queries):
    wanted = defaultdict(dict)
    found = [[] for _ in queries]
    for j, ref in enumerate(queries):
        validate(ref)
        n, proof = ref
        require(proof not in wanted[n], "Repeated question in the same filing")
        wanted[n][proof] = j
    base = prefix(acc, "support")
    for n, proof_to_row in wanted.items():
        for start in range(len(whole) + 1 - n):
            h = base.copy()
            h.update(whole[start:start+n].encode())
            index = proof_to_row.get(h.hexdigest())
            if index is not None:
                found[index].append([start, start + n])
    return found


def lift(text, full, mapping, start, end):
    require(0 <= start < end <= len(full), "Invalid quotation range")
    if mapping is None:
        return "composition", None
    a, b = mapping[start], mapping[end-1] + 1
    if (start and mapping[start-1] == a) or (end < len(full) and mapping[end] == b-1):
        return "expansion", None
    if normalize(text[a:b]) != full[start:end]:
        return "roundtrip", None
    if (a and (text[a-1].isalnum() or unicodedata.combining(text[a-1]))) or (
            b < len(text) and (text[b].isalnum() or unicodedata.combining(text[b]))):
        return "partial", [a, b]
    return "unique", [a, b]


def edges(text):
    at = 0
    parts = []
    for part in segments(text):
        i = text.find(part, at)
        require(i >= at, "Lost source segment")
        at = i + len(part)
        parts.append((i, at))
    return parts


def literal(text, positions):
    a, b = positions
    fragment = text[a:b]
    result = examine(fragment)
    same = [(lo, hi) for lo, hi in edges(text) if lo < b and hi > a]
    require(same, "Missing punctuation scope")
    begin, end = same[0][0], same[-1][1]
    nearby = text[begin:a] + "\n" + text[b:end]
    new_roles = sorted(k for k, expr in rules.ROLE.items() if expr.search(nearby) and k not in result["roles"])
    cut = set()
    for lo, hi in same:
        if lo >= a:
            continue
        for match in rules.DEPARTURE.finditer(text, lo, hi):
            if a <= match.start() and match.end() <= b:
                for label, pattern in (("negative", NEGATION), ("conditional", CONTINGENCY)):
                    word = pattern.search(text, lo, match.start())
                    if word and word.start() < a:
                        cut.add(label)
    return dict(offices={role: evidence(result, role) for role in ROLES},
                expanded=any(len(normalize(c)) > 1 for c in fragment),
                outside_roles=new_roles, prefix=sorted(cut), segments=len(same),
                negated="negation" in result["complete"], conditional="contingency" in result["complete"])


def restore(acc, queries, answers, section, body):
    require(len(queries) == len(answers), "Missing location result")
    short = indices(section)
    sec = locations(acc, short[0], queries)
    other = [j for j, hits in enumerate(sec) if not hits]
    long = indices(body) if other else ("", None)
    rest = dict(zip(other, locations(acc, long[0], [queries[i] for i in other]), strict=True))
    evidence_rows, reports = [], []
    for i, location in enumerate(answers):
        source = section if sec[i] else body
        plain, mapping = short if sec[i] else long
        hits = sec[i] or rest[i]
        expected = "section" if sec[i] else "body" if hits else "unverified"
        require(location == expected, "Different complete quotation location")
        readings = [list(lift(source, plain, mapping, *hit)) for hit in hits]
        state = "missing" if not hits else readings[0][0] if len(hits) == 1 else "multiple"
        evidence_rows.append(dict(location=location, normalized=hits, offsets=readings))
        entry = dict(location=location, status=state, occurrences=len(hits))
        if state == "unique":
            entry["literal"] = literal(source, readings[0][1])
        reports.append(entry)
    return evidence_rows, reports


def replay(*, progress=False):
    area = BASE / AREA
    old = load(area / "checked", CHECKED)
    request = load(area / "matches", MATCHES)
    source = load(area / "native", NATIVE)
    originals, keys = cohort(SOURCE)
    local, reports, store = [], [], DataStore(ROOT)
    for r, key, ref, prior, previous in zip(originals, keys, request["matches"], source["records"],
                                           old["records"], strict=True):
        text, receipt = original_text(SOURCE, store, r)
        part = checked_section(text, r)
        require(descriptors(r, text, receipt) == prior and key == ref[0] == previous["filing"]
                and compare(prior, ref, (normalize(part), normalize(text))) == previous,
                "Different original source or prior comparison")
        positions, facts = restore(key[1], ref[2], previous["passages"], part, text)
        local.append(dict(filing=key, original=pin([part, text]), questions=pin(ref), readings=positions))
        reports.append(dict(filing=key, readings=facts))
        if progress and len(local) % 20 == 0:
            print("verified", len(local), flush=True)
    require(len(local) == 117 and sum(len(row["readings"]) for row in local) == 228, "Changed question coverage")
    private = dict(host="quantitative", inputs=[NATIVE, MATCHES, CHECKED], records=local, **GUARDS)
    summary = dict(host="quantitative", prior=CHECKED, positions=pin(private), records=reports, **GUARDS)
    return private, summary


def counts(packet):
    rows = [v for r in packet["records"] for v in r["readings"]]
    return dict(questions=len(rows), positions=Counter(r["location"] + "/" + r["status"] for r in rows),
                occurrences=sum(r["occurrences"] for r in rows),
                expanded=sum(r["literal"]["expanded"] for r in rows if "literal" in r),
                prefixes=Counter(x for r in rows if "literal" in r for x in r["literal"]["prefix"]),
                adjacent=Counter(x for r in rows if "literal" in r for x in r["literal"]["outside_roles"]))


def report(*, save=False, progress=False):
    private, public = replay(progress=progress)
    require(pin(private) == POSITIONS and pin(public) == OUTPUT, "Changed original support boundaries")
    if save:
        persist(BASE / AREA / "quote-offsets", private)
        persist(BASE / AREA / "quote-evidence", public)
    return dict(proof=OUTPUT, local=POSITIONS, counts=counts(public), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
