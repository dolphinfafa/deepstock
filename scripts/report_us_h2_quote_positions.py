"""Keep each H2 provider tag beside the literal original fragment for the same filing and question."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_disclosure_roles import (
    AREA, GUARDS, OUTPUT as TAGS, ROOT, inspect as labels, load, persist, pin, require,
)
from scripts.us_h2_quote_positions import CHECKED, MATCHES, OUTPUT, POSITIONS, ROLES

TRACE = "44b02ed608bc8cfe438b71223696cb9b5b2fe07264583b9cb3b58e01d4826304"


def join(request, earlier, restored, source):
    key, _, refs = request
    require(earlier["filing"] == restored["filing"] == source["filing"] == key, "Different original SEC record")
    index = {}
    for i, (ref, comparison, observation) in enumerate(zip(refs, earlier["passages"], restored["readings"], strict=True)):
        same = observation["location"] == comparison
        n = observation["occurrences"]
        unique = n == 1 and observation["status"] == "unique"
        require(same and type(n) is int and n >= 0 and (n == 0) == (comparison == "unverified")
                and (observation["status"] == "missing") == (n == 0)
                and (observation["status"] == "multiple") == (n > 1)
                and unique == ("literal" in observation) and tuple(ref) not in index, "Unverified citation position")
        index[tuple(ref)] = (i, observation)
    uses = set()
    rows = []
    for original in source["rows"]:
        token = tuple(original["citation"])
        require(token in index, "Unmatched supporting passage")
        i, answer = index[token]
        uses.add(i)
        office = original["label"]
        require(original["location"] == answer["location"] and (office in ROLES or office is None),
                "Changed category or quotation")
        note = dict(question=i, source=pin(original), office=office, location=answer["location"], status=answer["status"])
        if "literal" in answer:
            lit = answer["literal"]
            changes = {}
            for y in ROLES:
                left, right = original["offices"][y], lit["offices"][y]
                require(left.keys() == right.keys(), "Different wording tests")
                changes[y] = sorted(k for k in left if left[k] != right[k])
            note.update(changes=changes, prefix=lit["prefix"], outside=lit["outside_roles"],
                        negated=lit["negated"], conditional=lit["conditional"], segments=lit["segments"])
            if office:
                note.update(original=lit["offices"][office], provider=original["offices"][office],
                            context=source["offices"][office])
        rows.append(note)
    require(uses == set(range(len(index))), "Dropped or extra reference")
    return dict(filing=key, records=rows)


def inspect(root):
    folder = root / "artifacts/research" / AREA
    old = load(folder / "role-support", TAGS)
    current = load(folder / "quote-evidence", OUTPUT)
    prior = load(folder / "checked", CHECKED)
    queries = load(folder / "matches", MATCHES)
    require(old == labels(root) and current["host"] == "quantitative" and current["positions"] == POSITIONS
            and current["prior"] == CHECKED and prior["requests"] == MATCHES, "Changed earlier support checks")
    rows = [join(*args) for args in zip(queries["matches"], prior["records"], current["records"], old["records"],
                                       strict=True)]
    require(len(rows) == 117 and sum(len(v["records"]) for v in rows) == 230 and
            sum(len({x["question"] for x in v["records"]}) for v in rows) == 228, "Incomplete population")
    return dict(host="server", inputs=[MATCHES, CHECKED, OUTPUT, TAGS], records=rows, **GUARDS)


def flags(row):
    terms = {row["location"], row["status"], "all"}
    if row["status"] != "unique":
        return terms
    if any(row["changes"].values()):
        terms.add("different")
    if row["prefix"]:
        terms.add("prefix")
    if row["outside"]:
        terms.add("adjacent")
    if row["negated"]:
        terms.add("negative")
    if row["conditional"]:
        terms.add("conditional")
    if row["office"]:
        inside = row["location"] == "section"
        direct = row["original"]["explicit"]
        terms.update(k for k, v in row["original"].items() if v)
        if row["changes"][row["office"]]:
            terms.add("tagged_changes")
        if direct and inside:
            terms.add("located_direct")
            if row["provider"]["explicit"]:
                terms.add("matched_direct")
            for k, v in row["context"].items():
                if v:
                    terms.add("direct_" + k)
            terms.update("direct_" + t for t in ("adjacent", "negative", "conditional", "prefix") if t in terms)
    return terms


def counts(packet):
    result = {y: Counter() for y in ("all", "tagged", "ceo", "cfo")}
    terms = Counter()
    for pub in packet["records"]:
        for row in pub["records"]:
            for key in (["all", "tagged", row["office"]] if row["office"] else ["all"]):
                result[key].update(flags(row))
            for y, changed in row.get("changes", {}).items():
                terms.update(y + "/" + f for f in changed)
    return dict(uses=result, differences=terms)


def report(root=ROOT, *, save=False):
    packet = inspect(root)
    require(pin(packet) == TRACE, "Different supporting text link")
    if save:
        persist(root / "artifacts/research" / AREA / "quote-verification", packet)
    return dict(proof=TRACE, counts=counts(packet), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
