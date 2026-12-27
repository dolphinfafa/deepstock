"""Measure role-specific support in fixed provider disclosures, with complete citations only."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_departure_extracts import (
    AREA, ENDPOINTS, EXTRACTS, GUARDS, RECEIPTS, ROOT, build, disclosure, load, persist, pin, read_all, require, select,
)
from scripts.report_us_departure_passages import CHECKED
from scripts.report_us_h2_literal_news import JOINED, inspect as news
from scripts.us_h2_literal_context import LITERAL, examine


OFFICES = {
    "c580f63ec8365a1bd33ca71d02fd799ea11324efb41612d463b7478dc2502365": "ceo",
    "a57fd0c128c611078a46695983ed975c285060140cd55c82776626c63c3505c5": "cfo",
}
ROLES = ("ceo", "cfo")
OUTPUT = "3413649254eb10688d4656341a4367bef78116f75f5cd024bfb86663f754720a"


def identify(taxonomy):
    require(len(taxonomy) == 3, "Changed category depth")
    return OFFICES.get(pin(taxonomy[2]))


def includes(result, office, view="split"):
    return any(token.startswith(office + "/") for token in result[view]["pairs"])


def evidence(result, office):
    require(office in ROLES, "Unknown office")
    named = office in result["roles"]
    return dict(office=named, exit=bool(result["words"]), cooccurrence=named and bool(result["words"]),
                span=includes(result, office), joined=includes(result, office, "joined"),
                explicit=office in result["explicit"], other_explicit=bool(set(result["explicit"]) - {office}))


def subject(y, public, stories):
    primary = public["primary"]
    return dict(primary_direct=y in primary["explicit"], primary_span=includes(primary, y),
                exhibit_direct=any(y in d["explicit"] for d in public["supplemental"]),
                exhibit_span=any(includes(d, y) for d in public["supplemental"]),
                news_before=any(v["clock"] == "before" for v in stories["articles"]),
                news_same_span=any(v["clock"] == "before" and includes(record["words"], y)
                                   for v in stories["articles"] for record in v["fields"].values()),
                same_title_before=any(v["clock"] == "before" and v["fields"]["title"]["reused"]
                                      for v in stories["articles"]))


def trace(key, raw, version, question, answer, public, stories):
    require(key == version["key"] == question[0] == answer["filing"] == public["filing"] == stories["key"],
            "Changed issuer, date or accession")
    lookup = {tuple(ref): v for ref, v in zip(question[2], answer["passages"], strict=True)}
    require(set(lookup) == {tuple(row["proof"]) for row in version["labels"]}
            and len(lookup) == len(question[2]) and set(lookup.values()) <= {"section", "body", "unverified"},
            "Unexpected citation or location")
    rows = []
    for original, earlier in zip(raw, version["labels"], strict=True):
        observed = disclosure(key[1], original, "", "")
        require(earlier["taxonomy"] == observed["taxonomy"] and observed["proof"] == earlier["proof"],
                "New category or citation")
        item = examine(original["supporting_text"])
        location = lookup[tuple(earlier["proof"])]
        role = identify(earlier["taxonomy"])
        rows.append(dict(source=pin(original), citation=earlier["proof"], category=pin(earlier["taxonomy"]),
                         label=role, location=location, offices={y: evidence(item, y) for y in ROLES}))
    return dict(filing=key, rows=rows, offices={y: subject(y, public, stories) for y in ROLES})


def inspect(root):
    base = root / "artifacts/research" / AREA
    questions, labels = build(root)
    answers = load(base / "checked", CHECKED)
    issued = load(base / "literal", LITERAL)
    stories = load(base / "news" / "literal", JOINED)
    require(pin(questions) == RECEIPTS and pin(labels) == EXTRACTS and answers["host"] == "quantitative"
            and answers["requests"] == RECEIPTS and stories == news(root), "Changed provider or SEC source")
    keys, old, new, _ = read_all(root)
    merged = old | new
    endpoint = ENDPOINTS[0]
    result = []
    for key, version, request, outcome, public, row in zip(keys, labels["details"], questions["matches"],
            answers["records"], issued["records"], stories["records"], strict=True):
        records, _ = select(key, merged[endpoint, key[1]], endpoint)
        result.append(trace(key, records, version, request, outcome, public, row))
    require(len(result) == 117 and sum(len(v["rows"]) for v in result) == 230
            and sum(len({tuple(x["citation"]) for x in v["rows"]}) for v in result) == 228,
            "Different provider population")
    return dict(host="server", sources=[EXTRACTS, RECEIPTS, CHECKED, LITERAL, JOINED], records=result, **GUARDS)


def labels(row, y):
    facts = row["offices"][y]
    values = {key for key, value in facts.items() if value}
    result = {"tagged", row["location"], *values}
    result.update(row["location"] + "_" + k for k in values)
    return result


def counts(records):
    per_row = {y: Counter() for y in ROLES}
    per_link = {y: Counter() for y in ROLES}
    filings, all_tags, exact = Counter(), Counter(), Counter()
    for item in records:
        metrics = {"filings"}
        if item["rows"]:
            metrics.add("any_category")
        for row in item["rows"]:
            all_tags.update([row["location"]])
        for y, observations in item["offices"].items():
            named = [r for r in item["rows"] if r["label"] == y]
            current = {k for k, v in observations.items() if v}
            if named:
                if len(named) > 1:
                    current.add("multiple_tags")
                for row in named:
                    # A matched quote in one row cannot validate a direct phrase in another row.
                    local = labels(row, y)
                    per_row[y].update(local)
                    current.update(local)
                current.update("tagged_" + k for k, v in observations.items() if v)
                if "section_explicit" in current and observations["primary_direct"]:
                    current.add("located_and_direct")
                if "section_explicit" in current and observations["primary_direct"] and observations["exhibit_direct"]:
                    current.add("located_and_both_direct")
                exact.update(current)
                metrics.update(current)
            elif observations["primary_direct"]:
                current.add("untagged_primary_direct")
                metrics.add("untagged_primary_direct")
            per_link[y].update(current | {"possible"})
        filings.update(metrics)
    return dict(filings=filings, all_rows=all_tags, per_row=per_row, office_filings=per_link, tagged_offices=exact)


def report(root=ROOT, *, save=False):
    packet = inspect(root)
    require(pin(packet) == OUTPUT, "Changed role evidence")
    if save:
        persist(root / "artifacts/research" / AREA / "role-support", packet)
    return dict(proof=OUTPUT, counts=counts(packet["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
