"""Reconcile the residual addition evidence without creating an admission flag or rewriting any original."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_advance_positions import AREA as ADVANCE, AUDIT as TRANSITIONS
from scripts.report_cn_development_evidence import (
    ADDED, EVIDENCE, RESULT, TARGET, conditions, grid, keyed, load, pin, require,
)
from scripts.report_cn_primary_links import AUDIT as LINKS, DEFAULT, DESTINATION, SAFETY, persist
from scripts.report_cn_primary_positions import AREA, AUDIT as POSITIONS, PAGES

AUDIT = "a50903f42dfbfdb7636340ded96d9b4667d45658e0bfb52326bb75516b698ab5"
RESIDUAL = "62f01858d15a9694dd25718f341c05579638f8ee5b8f1187a56ea523de4d3d13"
EXTRA = "8e0e757cf2615a7850a030df7ab523185329fde1713247d45fa13564cbd07488"
PRIMARY = {"primary_incomplete", "primary_release"}
OTHER = {"earlier_day", "later_only", "coarse_statement", "coarse_listing"}


def primary(current, old, decision):
    tests = current["tests"]
    require(old["source"] == current["source"] and (old["category"] == "identity") == bool(decision),
            "Unaligned summary and issuer readings")
    if decision:
        require(current["category"] == "identity" and decision["source"] == pin(old)
                and decision["normal"] == current["normal"] and not tests["linked"]
                and current["fields"] == old["fields"], "Earlier identity not applicable")
    additional = bool(decision and decision["resolved"]["combined"])
    linked = tests["linked"] or additional
    checked = tests["clear"] or (additional and decision["fields"])
    sole = current["category"] == "single" or (additional and decision["fields"] and decision["single"])
    require(int(sole) <= int(checked) <= int(linked) <= int(tests["same"])
            and not (tests["previous_dispute"] and checked), "Lost a limitation")
    if tests["same"]:
        finding = "primary_amounts"
    else:
        require(current["category"] in {"incomplete", "missing_day"}, "Unexpected incomplete term")
        finding = "no_stamped_report" if current["category"] == "missing_day" else "unread"
    return dict(finding=finding, numerical=tests["same"], linked=linked, checked=checked, sole=sole,
                additional=additional, dispute=tests["previous_dispute"], revised=tests["changed"],
                earlier=tests["earlier"], marked=tests["marked"], tied=tests["tied"])


def advance(row):
    outcomes = {t["exact"] for t in row["roles"].values()}
    equal = outcomes == {"equal"}
    require(equal == row["agreement"]["exact"] and outcomes <= {"equal", "conflict", "absent"}
            and not {"conflict", "absent"} <= outcomes, "Undefined advanced evidence")
    finding = "advanced_amounts" if equal else "disagreeing_versions" if "conflict" in outcomes else "no_stamped_report"
    return dict(finding=finding, numerical=equal)


def summary(rows, broad):
    distribution = Counter(r["facts"]["finding"] for r in rows)
    uses = [r["facts"] for r in rows if r["layer"] in PRIMARY]
    levels = Counter(k for item in uses for k, v in item.items() if k != "finding" and v)
    residual = [r for r in rows if not r["facts"]["numerical"]]
    supplement = distribution["primary_amounts"] + distribution["advanced_amounts"]
    require(len(rows) == supplement + len(residual) and distribution["primary_amounts"] == levels["numerical"],
            "Crossed layers of evidence")
    return dict(total=broad+len(rows), original=broad, outside=len(rows), sources=distribution,
                primary=levels, additional_numerical=supplement, uncovered=len(residual),
                issuers=len({r["code"] for r in residual}), cutoffs=len({r["cutoff"] for r in residual}))


def inspect(base):
    old_rows = load(base / AREA / "pages", PAGES)["records"]
    positions = load(base / DESTINATION / "positions", POSITIONS)["records"]
    overrides = load(base / DESTINATION / "links", LINKS)["records"]
    advanced = load(base / ADVANCE / "positions", TRANSITIONS)["records"]
    history = load(base / TARGET / "review", RESULT)["retrospective"]
    observations = grid(base)["entries"]
    normal = conditions(observations)["normal_quoted"]
    old = keyed(old_rows, "code", "cutoff")
    present = keyed(positions, "code", "cutoff")
    links = keyed(overrides, "code", "cutoff")
    shift = keyed(advanced, "issuer", "cutoff")
    other = [row for row in positions if row["category"] == "identity" and (row["code"], row["cutoff"]) not in links]
    require(len(other) == 26 and pin(other) == EXTRA and not (shift.keys() & present.keys()),
            "Unverified secondary identity scope")
    residual = [r for r in history if r[1] in ADDED and r[3] not in EVIDENCE]
    broad = [r[0] for r in history if r[1] in ADDED and r[3] in EVIDENCE]
    covered = set(broad)
    require(pin(residual) == RESIDUAL and len(broad) == len(covered) == 5262
            and sum(bool(normal[i]) for i in broad) == 4313, "Unexpected coverage baseline")
    records = []
    for i, earlier, _, level, flags in residual:
        code, cut, group = observations[i][:3]
        key = code, cut
        require(earlier == group and i not in covered, "Wrong issuer, cutoff or prior group")
        if level in PRIMARY:
            row = present.pop(key)
            require(row["normal"] == bool(normal[i]) and row["level"] == level, "Wrong original analysis")
            facts = primary(row, old.pop(key), links.pop(key, None))
        elif level == "advanced_incomplete":
            facts = advance(shift.pop(key))
        else:
            require(level in OTHER, "Unknown additional caution")
            facts = dict(finding=level, numerical=False)
        records.append(dict(code=code, cutoff=cut, layer=level, flags=flags, normal=bool(normal[i]), facts=facts))
    require(not any((old, present, links, shift)) and len(records) == len(keyed(records, "code", "cutoff")) == 810,
            "Incomplete reconciliation")
    totals = dict(all=summary(records, len(broad)), normal=summary([r for r in records if r["normal"]], 4313))
    return dict(inputs=[RESULT, PAGES, POSITIONS, LINKS, TRANSITIONS, RESIDUAL, EXTRA],
                records=records, totals=totals, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == AUDIT, "Changed addition evidence")
    if save:
        persist(base / DESTINATION / "reconciliation", packet)
    return dict(proof=pin(packet), totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
