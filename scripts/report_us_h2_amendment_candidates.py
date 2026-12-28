"""Align all-original and Item 5.02 candidate tests to the 33 fixed H2 assignments."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_amendment_links import (
    AREA, GUARDS, PROOF as EARLIER, ROOT, SUPPORT, inspect as previous, load, persist, pin, require,
)
from scripts.us_h2_amendment_candidates import PROOF as TARGETS, RULES, decision


PROOF = "535001d8f7a98e2e194201ede59b78ac7fd7ee517528fd1128508e43b7f5eb38"


def join(linked, prior, evidence):
    require(pin(linked["filing"]) == evidence["source"] and linked["links"] == prior["flags"],
            "Misaligned original question")
    answers = []
    for old, new in zip(prior["flags"], evidence["amendments"], strict=True):
        require(pin(old) == new["input"] and old["flags"]["same_day"] == new["same_day"]
                and old["flags"]["cover"]["flag"] == new["flag"], "Changed amendment or acceptance")
        items = new["candidates"]
        require(sum(r["origin"] for r in items) == 1 and len({r["source"] for r in items}) == len(items),
                "Missing original or repeated candidate")
        answers.append(dict(same=new["same_day"], flag=new["flag"], all={k: decision(items, k) for k in RULES},
                            item={k: decision(items, k, with_item=True) for k in RULES}))
    return dict(input=pin([prior, evidence]), assignments=prior["assignment"], links=answers)


def inspect(root):
    base = root / "artifacts/research" / AREA
    old = load(base / "amendment-use", EARLIER)
    source = load(base / "amendment-links", SUPPORT)
    evidence = load(base / "amendment-candidates", TARGETS)
    require(old == previous(root) and evidence["host"] == "quantitative" and evidence["inputs"][0] == SUPPORT,
            "Changed assignment source")
    rows = [join(a, b, c) for a, b, c in zip(source["records"], old["records"], evidence["records"], strict=True)]
    require(len(rows) == 117 and sum(len(r["links"]) for r in rows) == 7
            and sum(len(r["assignments"]) for r in rows) == 33, "Changed question count")
    return dict(host="server", inputs=[SUPPORT, EARLIER, TARGETS], records=rows, **GUARDS)


def counts(data):
    summary = {}
    for label in ("all", "ceo", "cfo", "direct", "attached", "other"):
        rows = [r for r in data["records"] if label == "all" or (label == "other" and not r["assignments"])
                or any(x["office"] == label or x.get(label, False) for x in r["assignments"])]
        links = [v for r in rows for v in r["links"]]
        summary[label] = dict(origins=sum(bool(r["links"]) for r in rows), links=len(links),
                              same=sum(r["same"] for r in links), decision=Counter(
                                  r["all"]["period_extended"] for r in links),
                              hidden=sum(not r["flag"] and r["all"]["period_extended"] == "origin" for r in links))
    return summary


def report(root=ROOT, *, save=False):
    data = inspect(root)
    require(pin(data) == PROOF, "Changed H2 candidate selection")
    if save:
        persist(root / "artifacts/research" / AREA / "candidate-use", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
