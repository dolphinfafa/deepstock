"""Check fixed amendment associations and preserve the original development questions."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_amendment_candidates import PROOF as OLD, inspect as previous
from scripts.us_h2_amendment_primaries import (
    AREA, GUARDS, LINKS, PROOF as SECTIONS, RECEIPTS, ROOT, TARGETS, load, persist, pin, require, summarize,
)


PROOF = "386f861aa3210fda4f0e4bcf61670da359c75d707d03d4aec5dccecf75dd9846"


def classify(result, later):
    require(result["same"] == later["same_day"] and result["item"]["period"] in ("origin", "different"),
            "Order or uniqueness changed")
    item = result["item"]["period"]
    other = item == "different"
    first, candidate = later["initial"], later["candidate"]
    require(later["distinct"] == 1+int(other) and other == (first["primary"] != candidate["primary"])
            and (other or first == candidate), "Moved primary or alternative")
    return dict(input=pin([result, later]), status=result["all"]["period_extended"], other=other,
                same=result["same"], initial=first, candidate=candidate)


def inspect(root):
    base = root / "artifacts/research" / AREA
    source = load(base / "amendment-candidates", TARGETS)
    usage = load(base / "candidate-use", OLD)
    sections = load(base / "amendment-sections", SECTIONS)
    require(previous(root) == usage and sections["inputs"] == [TARGETS, LINKS, RECEIPTS]
            and sections["host"] == "quantitative", "Different development evidence")
    rows = []
    for part, queries, record in zip(source["records"], usage["records"], sections["records"], strict=True):
        require(record["input"] == pin(part), "Wrong original reference")
        matched = []
        for key, result, later in zip(part["amendments"], queries["links"], record["links"], strict=True):
            require(pin(key) == later["source"], "Wrong amendment order")
            matched.append(classify(result, later))
        rows.append(dict(input=pin(queries), assignments=queries["assignments"], links=matched))
    require(len(rows) == 117 and sum(len(r["links"]) for r in rows) == 7
            and sum(len(r["assignments"]) for r in rows) == 33, "Changed filing scope")
    return dict(host="server", inputs=[OLD, SECTIONS, TARGETS], records=rows, **GUARDS)


def counts(data):
    rows = [v for r in data["records"] for v in r["links"]]
    result = {k: summarize([r["candidate"] for r in rows if r["status"] == k]) for k in ("origin", "different", "none")}
    uses = Counter()
    for r in data["records"]:
        for a in r["assignments"]:
            for link in r["links"]:
                uses[a["office"]+"_"+link["status"]] += 1
                uses["direct"] += a["direct"]
                uses["attached"] += a["attached"]
    return dict(status=result, uses=uses, alternative=sum(v["other"] for v in rows),
                all_primaries=len({v[k]["primary"] for v in rows for k in ("initial", "candidate")}))


def report(root=ROOT, *, save=False):
    data = inspect(root)
    require(pin(data) == PROOF, "Changed primary comparison")
    if save:
        persist(root / "artifacts/research" / AREA / "section-use", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
