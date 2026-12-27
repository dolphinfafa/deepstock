"""Cross-check employer syntax in the frozen quote assignments, with no source reclassification."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_quote_grammar import PROOF as ASSIGNMENTS, inspect as earlier
from scripts.us_h2_quote_owner import (
    AREA, CHECK, EARLIER, GUARDS, POSITIONS, PROOF, ROLES, ROOT, load, persist, pin, require, stats,
)


RESULT = "8452420bf7bc3eb6180aad4ea7149e6707dbc2ab8802ad84b8082d59e17644fb"


def joined(assignment, original):
    require(assignment["filing"] == original["filing"], "Changed accession or issuer")
    used = set()
    rows = []
    for claim in assignment["records"]:
        index, key = claim["question"], claim["role"]
        require(type(index) is int and 0 <= index < len(original["questions"]), "Unknown quotation")
        seen = original["questions"][index]
        used.add(index)
        require(claim["status"] == seen["status"] and claim["location"] == seen["location"],
                "Wrong location or unresolved original")
        row = dict(question=index, office=key, location=seen["location"], status=seen["status"])
        if key and seen["status"] == "unique":
            values = seen["offices"][key]
            earlier_link = claim["findings"][key]
            require(bool(values) == claim["direct"] == earlier_link["literal"]
                    and any(v["original"] for v in values) == earlier_link["stable"],
                    "Changed original syntax")
            row.update(expressions=values, named=earlier_link["named"], paired=earlier_link["unique_both"],
                       earlier=claim["earlier"], headline=claim["headline"], corroborating=earlier_link["exhibit"])
        rows.append(row)
    require(used == set(range(len(original["questions"]))), "Discarded original support")
    return dict(filing=original["filing"], scope=original["scope"], records=rows)


def inspect(root):
    base = root / "artifacts/research" / AREA
    old = load(base / "quote-grammar-check", ASSIGNMENTS)
    current = load(base / "quote-owner", PROOF)
    require(old == earlier(root) and current["host"] == "quantitative"
            and current["inputs"] == [CHECK, POSITIONS, EARLIER], "Changed evidence or source")
    results = [joined(a, b) for a, b in zip(old["records"], current["records"], strict=True)]
    require(len(results) == 117 and sum(len(r["records"]) for r in results) == 230, "Missing classification use")
    return dict(host="server", inputs=[ASSIGNMENTS, PROOF], records=results, **GUARDS)


def counts(data):
    counts, scopes, checks = Counter(), Counter(), []
    for row in data["records"]:
        observed = set()
        for r in row["records"]:
            counts["uses"] += 1
            if not r["office"]:
                continue
            counts[r["office"]] += 1
            counts[r["status"]] += 1
            direct = r.get("expressions", [])
            if not direct:
                continue
            observed.add(r["office"])
            counts.update(["direct", r["office"]+"_direct"])
            counts.update(k for k in ("named", "paired", "earlier", "headline", "corroborating") if r[k])
            for v in direct:
                checks.append(v)
                if r["named"]:
                    counts.update(["named_"+v["modifier"], "named_"+v["syntax"]])
                if r["paired"]:
                    counts.update(["paired_"+v["modifier"], "paired_"+v["syntax"]])
        for kind in ("section", "body"):
            for job in ROLES:
                if row["scope"][kind][job]:
                    scopes[kind+"_"+job] += 1
                    if job not in observed:
                        scopes[kind+"_"+job+"_without_direct"] += 1
        counts["filings"] += bool(observed)
    return dict(uses=counts, source=scopes, flags=stats(checks))


def report(root=ROOT, *, save=False):
    data = inspect(root)
    require(pin(data) == RESULT, "Changed employer comparison")
    if save:
        persist(root / "artifacts/research" / AREA / "quote-owner-check", data)
    return dict(proof=RESULT, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
