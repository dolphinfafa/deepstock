"""Describe existing role assignments with later development evidence only. No H2 reclassification."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_h2_expression_dates import RESULT as ORIGINAL, inspect as previous
from scripts.us_h2_later_evidence import (
    AREA, DATES, DAYS, END, GUARDS, POSITIONS, PROOF as SUPPORT, ROLES, ROOT, load, persist, pin, population,
    require, roles,
)


PROOF = "fbffad990ade1198ae5b333de1a766d1e65c1a0e259ee0ab92dd2a139228784f"


def join(old, new):
    require(old["filing"] == new["filing"] and 0 <= new["days"] <= DAYS, "Changed H2 filing")
    assignments = []
    for row in old["uses"]:
        office = row["role"]
        if not office:
            continue
        require(office in ROLES, "Different assigned role")
        direct = row.get("timing", [])
        attached = any(e["attached"] for e in direct)
        require((not direct or new["original"][office]) and (not attached or new["dated"][office]),
                "Direct or dated role absent from original section")
        assignments.append(dict(question=row["question"], office=office, direct=bool(direct),
                                named=bool(direct and row["named"]), attached=attached,
                                status=row["status"]))
    return dict(evidence=new, assignments=assignments)


def inspect(root):
    base = root / "artifacts/research" / AREA
    claims = load(base / "quote-dates-check", ORIGINAL)
    data = load(base / "later-evidence", SUPPORT)
    require(previous(root) == claims and data["inputs"] == [DATES, POSITIONS] and data["host"] == "quantitative"
            and data["end"] == END.isoformat() and data["followup_days"] == DAYS, "Changed follow-up or source")
    results = [join(a, b) for a, b in zip(claims["records"], data["records"], strict=True)]
    counts = Counter(v["office"] for row in results for v in row["assignments"])
    require(len(results) == 117 and counts == {"ceo": 12, "cfo": 21}
            and sum(len(r["uses"]) for r in claims["records"]) == 230, "Changed H2 assignments")
    return dict(host="server", inputs=[ORIGINAL, SUPPORT], records=results, **GUARDS)


def summarize(data, office, selection):
    records = []
    uses = 0
    for group in data:
        tags = [v for v in group["assignments"] if v["office"] == office and
                (selection == "all" or selection == "indirect" and not v["direct"] or v.get(selection))]
        if tags:
            records.append(group["evidence"])
            uses += len(tags)
    complete = [r for r in records if r["days"] == DAYS]
    return dict(uses=uses, coverage=population(records), evidence=roles(records, office),
                full=population(complete), full_evidence=roles(complete, office),
                outside=sum(row["outside"][office] for row in records))


def counts(data):
    return {office: {key: summarize(data["records"], office, key)
                     for key in ("all", "indirect", "direct", "named", "attached")} for office in ROLES}


def report(root=ROOT, *, save=False):
    data = inspect(root)
    require(pin(data) == PROOF, "Different later role support")
    if save:
        persist(root / "artifacts/research" / AREA / "later-use", data)
    return dict(proof=PROOF, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
