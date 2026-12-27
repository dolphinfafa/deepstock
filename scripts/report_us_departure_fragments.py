"""Check each eligible, explicitly separated citation against its own SEC item and full body, locally."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json

from scripts.report_us_departure_omissions import PUBLIC, disposition, ordering
from scripts.report_us_departure_passages import (
    AREA, CHECKED, GUARDS, KEYS, MATCHES, NATIVE, ROOT, compare, counts, load, persist, pin, prefix,
    require, source, validate,
)


RESULT = "019b016a9162fa3fde568369c171276efd072e4ce3f77805c7d8e000c0fabb68"


def positions(accession, body, references):
    """Keep up to two locations per distinct reference. An overlap or duplicate remains ambiguous."""
    wanted = defaultdict(set)
    matches = {}
    for pair in references:
        validate(pair)
        n, key = pair
        matches[n, key] = []
        wanted[n].add(key)
    domain = prefix(accession, "support")
    for length, keys in wanted.items():
        for offset in range(len(body)-length+1):
            digest = domain.copy()
            digest.update(body[offset:offset+length].encode())
            key = digest.hexdigest()
            if key in keys:
                locations = matches[length, key]
                locations.append([offset, offset+length])
                if len(locations) == 2:
                    keys.remove(key)
                    if not keys:
                        break
    return [matches[tuple(r)] for r in references]


def partition(accession, summary, body, original, ref, record):
    validate(ref)
    kind = disposition(record)
    if kind != "conflict":
        require(sum(record[1]) == ref[0], "Missing content from citation")
    require(original in {"section", "body", "unverified"}, "Unknown original citation status")
    result = dict(original=original, kind=kind, pieces=sum(bool(n) for n in record[1]),
                  edge=bool(record[1] and (not record[1][0] or not record[1][-1])))
    if kind != "internal":
        return result
    for region, text in (("section", summary), ("body", body)):
        spans = positions(accession, text, record[2])
        result[region] = ordering(spans)
        result[region + "_locations"] = spans
    return result


def totals(rows):
    entries = [x for r in rows for x in r["observations"]]
    active = [x for x in entries if x["kind"] == "internal"]
    return dict(filings=len(rows), passages=len(entries), distinct=Counter(x["original"] for x in entries),
                files_with_segments=sum(any(x["kind"] == "internal" for x in r["observations"]) for r in rows),
                internal=len(active), pieces=sum(x["pieces"] for x in active), edges=sum(x["edge"] for x in entries),
                status=Counter(x["original"] + "/" + x["kind"] for x in entries),
                locations=Counter(x["original"] + "/" + x["section"] + "/" + x["body"] for x in active),
                files_in_item=sum(any(x.get("section") == "ordered" for x in r["observations"]) for r in rows),
                files_in_body=sum(any(x.get("body") == "ordered" for x in r["observations"]) for r in rows),
                same_section=sum(r["equal"] and x["kind"] == "internal" for r in rows for x in r["observations"]))


def inspect(root):
    base = root / "artifacts/research" / AREA
    native, public, local = source(root, include_text=True)
    originals = load(base / "matches", MATCHES)
    baseline = load(base / "checked", CHECKED)
    source_set = load(base / "partitions", PUBLIC)
    require(pin(native) == NATIVE and pin(public) == KEYS and originals["keys"] == KEYS == source_set["filings"]
            and source_set["previous"] == MATCHES == baseline["requests"]
            and baseline["original"] == NATIVE and len(local) == len(public["filings"]) == 117,
            "Wrong original SEC evidence or source set")
    records = []
    inputs = zip(public["filings"], native["records"], originals["matches"],
                 baseline["records"], source_set["partitions"], strict=True)
    for key, item, previously, outcome, (actual, stats) in inputs:
        require(actual == key == item["filing"] == previously[0] == outcome["filing"], "Different filing")
        acc = key[1]
        require(compare(item, previously, local[acc]) == outcome, "Earlier whole citation result changed")
        comparisons = [partition(acc, *local[acc], result, ref, record) for ref, result, record in
                       zip(previously[2], outcome["passages"], stats, strict=True)]
        records.append(dict(filing=key, equal=outcome["equal"], observations=comparisons))
    review = totals(records)
    require(counts(baseline["records"]) == baseline["results"]["all"]
            and review["passages"] == 228 and review["distinct"] == {"section": 125, "body": 12, "unverified": 91},
            "Changed whole-passage baseline")
    return dict(host="quantitative", previous=CHECKED, partition=PUBLIC, records=records, results=review, **GUARDS)


def report(root=ROOT, *, save=False):
    data = inspect(root)
    require(pin(data) == RESULT, "Different SEC locations for the original citations")
    if save:
        persist(root / "artifacts/research" / AREA / "segments", data)
    return dict(proof=pin(data), results=data["results"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
