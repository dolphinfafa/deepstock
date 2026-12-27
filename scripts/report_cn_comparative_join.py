"""Reconcile 17,432 dated uses after all independent reads, including every missing or conflicting role."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DATES, DEFAULT, ROOT
from scripts.cn_comparative_day import DIRECTORY, supplement
from scripts.cn_comparative_fields import LEVELS
from scripts.cn_comparative_reports import SPELLINGS
from scripts.cn_comparative_titles import chronology
from scripts.cn_comparative_validation import ROLES, dated_cases, overlay, summary
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_comparative_register import validated
from scripts.report_cn_comparative_replay import CONTROL, observe
from scripts.report_cn_dated_repairs import AREA, load, pin, require


def source_only(base, keys, register):
    """Load and cross-check frozen positions before reproducing the issuer-day evidence."""
    require(pin(keys) == register, "Different source registers")
    data = validated(base, keys)
    papers = data["fields"]["records"]
    active, terms, inventory, _, _ = supplement(base)
    require(pin(inventory) == DIRECTORY and data["fields"]["titles"] == DATES, "Different dated titles")
    archive = load(base / ROOT / "dates", DATES)
    require(chronology(active, terms, inventory, SPELLINGS) == archive and papers.keys() == archive["titles"].keys(),
            "Wrong report paths or cutoffs")
    for path, paper in papers.items():
        require([paper[k] for k in ("code", "period", "stamp", "label")] == archive["titles"][path][:4],
                "Different registered identity, period or day")
    records = dated_cases(archive["records"], papers, data["adjustments"]["records"], data["repetition"]["records"])
    require(Counter(r["group"] for r in records) == archive["groups"], "Changed month histories")
    return dict(records=records, titles=DATES, register=register, keys=keys, arithmetic_joined=False, **LOCKS)


def agreement(entries, controls):
    """Reject duplicate event keys and check all 309 sign-sensitive observations after the full pass."""
    tagged = overlay(entries, controls)
    changed = [r for r, t in zip(entries, tagged, strict=True) if t["result"] == "opposite"]
    require(len(changed) == 309 and len({r["pair"] for r in changed}) == 82
            and len({r["symbol"] for r in changed}) == 59 and all(r["order"] == "same" for r in changed),
            "Different opposite-sign population")
    return tagged


def review(base, packet):
    # Preserve both the stored and independently regenerated documentary arithmetic.
    control = load(base / AREA / "comparative-control", CONTROL)
    require(not packet["arithmetic_joined"] and observe(base) == control, "Changed provider arithmetic")
    terms = agreement(packet["records"], control["records"])
    return dict(controls=terms, cohort=pin(packet), source=CONTROL, **LOCKS)


def subsets(records, controls):
    require(len(records) == len(controls) == 17432, "Different denominator")
    yield "all", records
    yield "opposite", [r for r, v in zip(records, controls, strict=True) if v["result"] == "opposite"]
    yield "other_sign", [r for r, v in zip(records, controls, strict=True) if v["result"] == "same_sign"]
    yield "single", [r for r in records if r["group"] == "all_sole"]
    yield "versions", [r for r in records if r["group"] == "versions"]
    yield "date_gaps", [r for r in records if r["group"] in {"no_exact", "absent"}]
    yield "split_day", [r for r in records if r["order"] != "same"]
    yield "transition", [r for r in records if r["reorganization"]]


def compact(group):
    """Report the key counts for all four levels without printing document paths or signed values."""
    result = dict(months=group["months"], pairs=group["pairs"], issuers=group["issuers"],
                  prior=group["prior"], order=group["order"], repeats=group["repeats"])
    levels = group["levels"]
    result["joint"] = {k: levels[k]["support"]["exact"] for k in LEVELS}
    signed = levels["signed"]
    result["signed"] = dict(**signed["support"], mixed=signed["mixed_history"],
                            all_months=signed["all_months"]["exact"], any_month=signed["any_month"]["exact"],
                            individual={k: signed["roles"][k]["available"]["exact"] for k in ROLES})
    return result


def report(base, fields, adjustments, repetition, register, *, save=False):
    keys = dict(fields=fields, adjustments=adjustments, repetition=repetition)
    packet = source_only(base, keys, register)
    first = pin(packet)
    if save:
        require(persist(base / ROOT / "dated-fields", packet) == first, "Unverified source-only result")
    arithmetic = review(base, packet)
    records = packet["records"]
    summaries = {label: summary(group, details=True) for label, group in subsets(records, arithmetic["controls"])}
    check = dict(arithmetic, summaries=summaries)
    second = pin(check)
    if save:
        require(persist(base / ROOT / "joined-fields", check) == second, "Different arithmetic control")
    return dict(proof=second, dated=first, register=register, groups={k: compact(s) for k, s in summaries.items()},
                **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    for key in ("fields", "adjustments", "repetition", "register"):
        cli.add_argument("--" + key, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
