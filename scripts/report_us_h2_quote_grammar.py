"""Check whether a tagged original quote carries the earlier name grammar, without inferring identity."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_quote_positions import TRACE, inspect as earlier
from scripts.us_h2_quote_grammar import AREA, CHECK, EARLIER, GUARDS, POSITIONS, ROOT, load, persist, pin, require


PROOF = "cf001d1abaae7168cc2772a2609c5bcbe6b1052d67ba9699b269b3017c59528a"


def joined(tag, entry):
    require(tag["filing"] == entry["filing"], "Changed public issuer")
    result = []
    used = set()
    for claim in tag["records"]:
        j, job = claim["question"], claim["office"]
        require(0 <= j < len(entry["comparisons"]), "Changed quote sequence")
        q = entry["comparisons"][j]
        require(q["status"] == claim["status"] and q["location"] == claim["location"],
                "Different quote location")
        used.add(j)
        item = dict(question=j, role=job, status=q["status"], location=q["location"])
        if q["status"] == "unique":
            item.update(board=q["board"], findings=q["offices"])
            if job:
                grammar = q["offices"][job]
                require(grammar["literal"] == claim["original"]["explicit"]
                        and grammar["exhibit"] == claim["context"]["exhibit_direct"],
                        "Source quote or exhibit differs")
                item.update(direct=grammar["literal"], matching=claim["provider"]["explicit"],
                            earlier=claim["context"]["news_before"],
                            headline=claim["context"]["same_title_before"])
        result.append(item)
    require(used == set(range(len(entry["comparisons"]))), "Missing support use")
    return dict(filing=entry["filing"], records=result)


def inspect(root):
    base = root / "artifacts/research" / AREA
    original = load(base / "quote-verification", TRACE)
    positions = load(base / "quote-grammar", CHECK)
    require(original == earlier(root) and positions["host"] == "quantitative"
            and positions["inputs"][:2] == [POSITIONS, EARLIER], "Unverified name scope")
    result = [joined(*pair) for pair in zip(original["records"], positions["records"], strict=True)]
    require(len(result) == 117 and sum(len(v["records"]) for v in result) == 230, "Dropped provider observation")
    return dict(host="server", inputs=[CHECK, TRACE], records=result, **GUARDS)


def counts(packet):
    totals, jobs, direct, documents = Counter(), Counter(), Counter(), Counter()
    for item in packet["records"]:
        seen = set()
        for entry in item["records"]:
            key = entry["role"]
            totals.update(["uses", entry["location"]])
            if not key:
                continue
            jobs.update(["tagged", key, entry["status"]])
            if not entry.get("direct"):
                continue
            tag = entry["findings"][key]
            flags = {k for k, v in tag.items() if v}
            flags.update(["direct", key])
            flags.update(k for k in ("board", "matching", "earlier", "headline") if entry[k])
            if tag["named"] and entry["earlier"]:
                flags.add("named_earlier")
            if tag["unique_both"] and entry["earlier"]:
                flags.add("repeated_earlier")
            direct.update(flags)
            seen.update(flags)
        documents.update(seen)
    return dict(uses=totals, roles=jobs, direct=direct, documents=documents)


def report(root=ROOT, *, save=False):
    packet = inspect(root)
    require(pin(packet) == PROOF, "Changed quoted name evidence")
    if save:
        persist(root / "artifacts/research" / AREA / "quote-grammar-check", packet)
    return dict(proof=PROOF, counts=counts(packet), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
