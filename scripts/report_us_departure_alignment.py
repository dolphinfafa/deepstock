"""Compare a heading-spacing diagnostic with local 2024 SEC evidence, keeping every prior result."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from scripts.report_us_departure_headings import AREA, GUARDS, KEYS, PUBLIC, RECEIPTS, ROOT, load, persist, pin, require
from scripts.report_us_departure_passages import CHECKED, NATIVE, counts, fingerprint, replay, source, validate


ALIGNMENT = "6606bc17f831155c1a6f74b73d3964649dc5f3a52978f4ca46405d3fff449f57"


def difference(old, new, expected):
    for receipt in (old, new):
        if receipt is not None:
            validate(receipt)
    require(expected, "Unusable SEC reference")
    if old == new:
        return "stable_match" if old == expected else "stable_other"
    if old == expected:
        return "loss"
    if new == expected:
        return "gain"
    return "changed_other"


def location(row):
    states = set(row["passages"])
    require(states <= {"section", "body", "unverified"}, "Unknown passage evidence")
    if not states:
        return "unclassified"
    if states == {"unverified"}:
        return "unverified"
    return "mixed" if "unverified" in states else "located"


def aggregate(rows):
    joint = Counter((r["baseline"], r["update"]) for r in rows)
    changes = Counter(r["change"] for r in rows)
    earlier = Counter(r["baseline"] for r in rows)
    later = Counter(r["update"] for r in rows)
    groups = {k: counts([r["item"] for r in rows if r["baseline"] == k])
              for k in ("matched", "other", "absent")}
    subset = {k: [r for r in rows if r["quality"] == k]
              for k in ("unclassified", "unverified", "mixed", "located")}
    uncertain = {k: dict(filings=len(v), unverified=sum(t["item"]["passages"].count("unverified") for t in v))
                 for k, v in subset.items()}
    require(earlier["matched"] + changes["gain"] == later["matched"] + changes["loss"]
            and sum(v["unverified"] for v in uncertain.values()) == 91 and sum(earlier.values()) == len(rows) == 117,
            "Incomplete heading comparison")
    return dict(before=earlier, after=later, separation=changes,
                joint={"_to_".join(k): v for k, v in joint.items()}, original_positions=groups,
                originals=uncertain)


def audit(root):
    base = root / "artifacts/research" / AREA
    earlier = replay(root)
    native, public, local = source(root, include_text=True)
    before = load(base / "matches", RECEIPTS)
    after = load(base / "headings", PUBLIC)
    require(pin(earlier) == CHECKED and earlier == load(base / "checked", CHECKED)
            and pin(native) == NATIVE and pin(public) == KEYS
            and after["source"] == RECEIPTS and after["keys"] == KEYS and after["host"] == "server",
            "Different prior local or supplied evidence")

    def state(value, truth):
        return "absent" if value is None else "matched" if value == truth else "other"

    rows = []
    for key, item, left, right in zip(public["filings"], earlier["records"], before["matches"],
                                       after["sections"], strict=True):
        require(item["filing"] == left[0] == right[0] == key, "Different original filing")
        truth = fingerprint(key[1], "section", local[key[1]][0])
        change = difference(left[1], right[1], truth)
        baseline, update = state(left[1], truth), state(right[1], truth)
        require(item["available"] == (baseline != "absent") and item["equal"] == (baseline == "matched"),
                "Changed local baseline")
        rows.append(dict(item=item, change=change, baseline=baseline, update=update, quality=location(item)))
    return dict(host="quantitative", inputs=[CHECKED, RECEIPTS, PUBLIC, NATIVE],
                records=rows, summary=aggregate(rows), **GUARDS)


def report(root=ROOT, *, save=False):
    packet = audit(root)
    require(pin(packet) == ALIGNMENT, "Changed ordering, headings or original comparisons")
    if save:
        persist(root / "artifacts/research" / AREA / "alignment", packet)
    return dict(proof=pin(packet), results=packet["summary"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
