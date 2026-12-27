"""Keep the earlier H2 name grammar at exact original offsets. All names and offsets stay local."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json

from scripts.report_sec_role_links import BOARD, NAMED, POST, PRE
from scripts.us_h2_literal_context import RECEIPTS, STUDY, all_files, displayed, read
from scripts.us_h2_quote_positions import (
    AREA, BASE, GUARDS, OUTPUT as EARLIER, POSITIONS, ROLES, ROOT, SOURCE, DataStore, checked_section,
    cohort, load, normalize, original_text, persist, pin, replay, require, rules,
)


CHECK = "65f829bc3be5e43fb1702078a4113e34a28eaf5b42c0f1bae6bcd87f195b8305"


def links(text):
    names = [m for expr in NAMED for m in expr.finditer(text)]
    hits = []
    for expr in (PRE, POST):
        for m in expr.finditer(text):
            attached = [(v.start(), v.end(), normalize(v["name"])) for v in names
                        if v.start() <= m.start() and m.end() <= v.end()]
            for role, term in rules.ROLE.items():
                if term.search(m[0]):
                    hits.append((role, m.start(), m.end(), attached))
    require(all(any(a <= i and j <= b and name for _, i, j, group in hits for a, b, name in group
                    if (a, b) == v.span()) for v in names), "Orphaned name expression")
    return hits


def names(matches):
    return {key for _, _, _, found in matches for _, _, key in found}


def compare(hits, nearby, other, start, stop, role):
    common = [(i+start, j+start) for label, i, j, _ in nearby if label == role]
    prior = [(label, i, j, raw) for label, i, j, raw in hits if label == role and (i, j) in common]
    actual = {key for _, _, _, group in prior for a, b, key in group if start <= a and b <= stop}
    outside = any(a < start or b > stop for _, _, _, group in prior for a, b, _ in group)
    exhibits = [r for r in other if r[0] == role]
    attached = names(exhibits)
    repeated = bool(actual & attached)
    return dict(literal=bool(common), stable=bool(prior), competing=len(prior) > 1,
                clipped=len(common) != len(prior), named=bool(actual), outside=outside, multiple_names=len(actual) > 1,
                exhibit=bool(exhibits), named_exhibit=bool(attached), repeated=repeated,
                unique_both=repeated and len(actual) == len(attached) == 1,
                different_names=bool(actual and attached and not repeated))


def item(text, hits, attachments, ref, public):
    require(ref["location"] == public["location"] and len(ref["offsets"]) == public["occurrences"],
            "Wrong original quote")
    result = dict(status=public["status"], location=public["location"])
    if public["status"] != "unique":
        return result
    (status, (a, b)), = ref["offsets"]
    require(status == "unique" and 0 <= a < b <= len(text), "Missing verified quotation")
    clip = text[a:b]
    seen = links(clip)
    by_office = {r: compare(hits, seen, attachments, a, b, r) for r in ROLES}
    require(all(c["literal"] == public["literal"]["offices"][r]["explicit"] for r, c in by_office.items()),
            "Different role on original words")
    result.update(offices=by_office, board=bool(BOARD.search(clip)))
    return result


def inspect():
    intervals, evidence = replay()
    require(pin(intervals) == POSITIONS and pin(evidence) == EARLIER
            and intervals == load(BASE / AREA / "quote-offsets", POSITIONS)
            and evidence == load(BASE / AREA / "quote-evidence", EARLIER), "Changed original SEC positions")
    study = load(BASE / AREA / "exhibit-language", STUDY)
    metadata, docs = all_files()
    require(study == read() and pin(metadata) == RECEIPTS and len(docs) == 67, "Changed exhibit evidence")
    attachments = defaultdict(dict)
    for html, record in docs:
        ix = record["request"]["i"]
        require(record["evidence"] not in attachments[ix], "Repeated attachment")
        attachments[ix][record["evidence"]] = links(displayed(html))
    sources, keys = cohort(SOURCE)
    store, answers = DataStore(ROOT), []
    for ix, (row, key, controls, local, public) in enumerate(zip(
            sources, keys, study["records"], intervals["records"], evidence["records"], strict=True)):
        require(key == controls["filing"] == local["filing"] == public["filing"]
                and attachments[ix].keys() == controls["attachments"].keys(), "Unmatched original filing")
        text, _ = original_text(SOURCE, store, row)
        section = checked_section(text, row)
        require(pin([section, text]) == local["original"], "Different text or section bounds")
        exhibits = [o for group in attachments[ix].values() for o in group]
        sec_hits, body_hits = links(section), links(text)
        facts = []
        for loc, obs in zip(local["readings"], public["readings"], strict=True):
            target, hits = (section, sec_hits) if loc["location"] == "section" else (text, body_hits)
            facts.append(item(target, hits, exhibits, loc, obs))
        answers.append(dict(filing=key, comparisons=facts))
    require(len(answers) == 117 and sum(len(r["comparisons"]) for r in answers) == 228, "Missing question")
    return dict(host="quantitative", inputs=[POSITIONS, EARLIER, RECEIPTS, STUDY], records=answers, **GUARDS)


def counts(data):
    positions = Counter()
    claims = {k: Counter() for k in ROLES}
    for filing in data["records"]:
        for r in filing["comparisons"]:
            positions.update([r["location"] + "/" + r["status"]])
            for role, flags in r.get("offices", {}).items():
                if flags["literal"]:
                    claims[role].update(k for k, v in flags.items() if v)
                    claims[role].update([r["location"]])
                    if r["board"]:
                        claims[role].update(["board"])
    return dict(positions=positions, explicit=claims)


def report(*, save=False):
    data = inspect()
    require(pin(data) == CHECK, "Changed role or grammar")
    if save:
        persist(BASE / AREA / "quote-grammar", data)
    return dict(proof=CHECK, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
