"""Reassemble original issuer-month roles using only qualified, strictly earlier reports."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_printed_counterparts import EXTRA, FOLDER, LEDGER, REQUESTS, assignment, size
from scripts.report_cn_printed_earlier_evidence import (
    DEFAULT, LOCATION, PAGES, PRECHECK, REVIEW, SAFETY, checks, combine, detail as preflight, estimate, load,
    persist, pin, require, validate,
)
from scripts.report_cn_printed_evidence import base_run


FINAL = "f4c269449970a8eff753b1aff04eb2cc4d83e72cab6d45fa39558adc09f690ad"


def reconcile(plan, pre, held, packet):
    require(packet["host"] == "quantitative" and packet["source"] == PAGES and packet["earlier"] == PRECHECK
            and packet["records"] == pre["requests"] == assignment() and pin(packet["records"]) == REQUESTS
            and packet["covers"].keys() == packet["ledger"].keys() == packet["records"].keys()
            and not packet["covers"].keys() & held.keys() and pin(packet["ledger"]) == LEDGER
            and size(packet["ledger"]) == 1880753, "Unexpected report acquisition or held copy")
    for p, cover in packet["covers"].items():
        require(plan["files"][p] == packet["records"][p] and cover["valid"] == validate(cover, plan["files"][p]),
                "Different earlier document")
    return held | packet["covers"]


def detail(base):
    plan = load(base / LOCATION / "earlier-plan", PAGES)
    pre = load(base / LOCATION / "preflight", PRECHECK)
    require(pre == preflight(base), "Unverified prior evidence")
    packet = load(base / FOLDER / "review", EXTRA)
    covers = reconcile(plan, pre, combine(base, plan), packet)
    decisions = checks(base, plan, covers)
    after = estimate(plan, decisions)
    previous = load(base / LOCATION / "review", REVIEW)
    new = {p: "earlier_after_context" for p in after["confirmed"]}
    require(set(pre["confirmed"]) <= new.keys() and not after["requests"] and not after["potential"],
            "Lost prior corroboration or missed earlier reports")
    combined = base_run(base, previous, previous["pending"], previous["inherited"] | previous["confirmed"], new)
    return dict(source=REVIEW, inputs=[PAGES, PRECHECK, EXTRA], decisions=decisions,
                reinstated=after["confirmed"], **combined)


def report(base=DEFAULT, *, save=False):
    packet = detail(base)
    require(pin(packet) == FINAL, "Unverified earlier issuer evidence")
    if save:
        persist(base / LOCATION / "linked", packet)
    return dict(proof=pin(packet), totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
