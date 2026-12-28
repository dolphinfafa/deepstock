"""Attach amendment evidence to existing development questions without changing any labels."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_later_evidence import PROOF as ORIGINAL, inspect as previous
from scripts.us_h2_amendment_links import (
    AREA, GUARDS, INDEX, PRIOR, PROOF as SUPPORT, RECEIPTS, ROLES, describe, load, persist, pin, require,
)
from scripts.us_h2_later_evidence import ROOT


PROOF = "df2a8f1eb87b8a4481f9b88d4b2b1914a69a15f75d81003b3f2dd0913082d946"


def join(origin, row):
    evidence = origin["evidence"]
    require(evidence["filing"] == row["filing"], "Moved filing")
    links = [v for v in evidence["later"] if v["amendment"]]
    require(len(links) == len(row["links"]), "Changed amendment count")
    for reference, detail in zip(links, row["links"], strict=True):
        require(reference["source"] == detail["source"] and (reference["days"] == 0) == detail["flags"]["same_day"],
                "Same-day link changed")
    return dict(flags=row["links"], assignment=origin["assignments"], input=pin([origin, row]))


def inspect(root):
    base = root / "artifacts/research" / AREA
    earlier = load(base / "later-use", ORIGINAL)
    new = load(base / "amendment-links", SUPPORT)
    require(previous(root) == earlier and new["host"] == "quantitative"
            and new["inputs"] == [PRIOR, INDEX, RECEIPTS], "Different sources")
    records = [join(a, b) for a, b in zip(earlier["records"], new["records"], strict=True)]
    require(len(records) == 117 and sum(len(r["flags"]) for r in records) == 7
            and sum(len(r["assignment"]) for r in records) == 33, "Changed role cohort")
    return dict(host="server", inputs=[ORIGINAL, SUPPORT], records=records, **GUARDS)


def selection(rows, role, condition):
    result = Counter()
    flags = []
    for r in rows:
        original = [a for a in r["assignment"] if a["office"] == role and (not condition or a[condition])]
        if not original:
            continue
        result["assignments"] += len(original)
        result["originals"] += 1
        result["affected_origins"] += bool(r["flags"])
        result["later_origins"] += any(not v["flags"]["same_day"] for v in r["flags"])
        for amendment in r["flags"]:
            item = amendment["flags"]
            result["same_day"] += item["same_day"]
            if item["same_day"]:
                continue
            flags.append(item)
            result["same_office"] += item["office"][role]["mentioned"]
            result["paired"] += item["office"][role]["paired"]
            result["past"] += item["office"][role]["past"]
    return dict(selection=result, later=describe(flags))


def counts(data):
    return {role: {label or "all": selection(data["records"], role, label)
                   for label in (None, "direct", "attached")} for role in ROLES}


def report(root=ROOT, *, save=False):
    data = inspect(root)
    require(pin(data) == PROOF, "Different amendments in the H2 assignment file")
    if save:
        persist(root / "artifacts/research" / AREA / "amendment-use", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
