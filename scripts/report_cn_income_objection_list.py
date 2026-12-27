"""Reconstruct the full statement rejection list from the server evidence before local quarter inspection."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.capture_cn_comparative_documents import DEFAULT, ROOT
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_issuer import FIELDS
from scripts.report_cn_income_controls import REGISTRY
from scripts.report_cn_income_months import CONTROL
from scripts.report_cn_income_objections import SUBJECTS


EXPECTED = "d32ef235201d9975f4c08f03208e30153b7a5ee98e4f0d2cc07e2230ac71cf16"


def selected(rows, papers):
    seen = []
    for path, row in sorted(rows.items()):
        if row.get("reasons") or row["result"] in ("attribution", "different_position"):
            paper = papers[path]
            require(row["period"] == paper["period"] and row["scope"] == "additional" and row["pair"] is None
                    and row["original"] == paper["source_record"], "Changed position or unresolved veto")
            seen.append([path, row["scope"], row["period"], row.get("page"), row.get("reasons", row["result"]),
                         row.get("quarter"), row.get("competing"), paper["code"]])
    return seen


def report(base):
    packet = load(base / ROOT / REGISTRY, CONTROL)
    papers = load(base / ROOT / "fields", FIELDS)["records"]
    rows = packet["records"]
    require(packet["fields"] == FIELDS and len(rows) == 2061 and not packet["provider_values_used"]
            and all(packet[k] == v for k, v in LOCKS.items()), "Changed unshared column population")
    seen = selected(rows, papers)
    require(pin(seen) == EXPECTED and tuple(a[0] for a in seen) == SUBJECTS, "Different quarter selection")
    return dict(proof=pin(seen), total=len(rows), selected=len(seen), results=Counter(
        rows[p]["status"] for p in SUBJECTS), annuals=Counter(
        v[5] for v in seen if v[5] in ("different_sum", "partial_quarters")), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
