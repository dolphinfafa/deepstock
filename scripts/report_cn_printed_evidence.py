"""Apply printed evidence to all original exact report paths, retaining every independent limitation."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_issuer_printed_fields import (
    AUDIT as PRINTED, DEFAULT, LOCATION, PROOF, ROOT, SAFETY, load, persist, pin, require, resolve_fields, scope,
)
from scripts.report_cn_issuer_notice_evidence import (
    AUDIT, DESTINATION, FOLDER, RESULT, assemble, compare_layers, metrics, summary, supplement,
)


REVIEW = "10ec98a8eadb14454ca8cea4c3f3496200828909a437632385caabc01159e572"


def project(records, pending, accepted):
    """Reconcile a path count and a full reassembly. No case can be upgraded on incomplete evidence."""
    by_key = {(row["code"], row["cutoff"]): row for row in pending}
    require(len(by_key) == len(pending), "Repeated pending observation")
    unresolved = []
    for row in records:
        if row["prior"]:
            require(row["now"], "Lost earlier identity")
            continue
        before = by_key.pop((row["code"], row["cutoff"]))
        require(row["normal"] == before["normal"] and before["pending"]
                and set(before["pending"]) <= set(row["paths"]), "Different prior report path or cohort")
        needs = sorted(set(before["pending"]) - set(accepted))
        require(row["now"] == (not needs), "A partial match cannot resolve an issuer-month")
        if needs:
            unresolved.append(dict(before, reasons=row["reasons"], pending=needs))
    require(not by_key, "Missing issuer-month")
    return unresolved


def apply(positions, docs, former, history, outcomes, baseline, previous, pending, old, accepted):
    require(not old.keys() & accepted.keys(), "Repeated identity support")
    previous_paths = {p for row in pending for p in row["pending"]}
    require(accepted.keys() <= previous_paths, "Unregistered identity evidence")
    updated = dict(outcomes)
    for p, label in (old | accepted).items():
        decision = outcomes[p]
        require(not decision["routes"]["combined"] and bool(label), "Previously linked identity")
        updated[p] = dict(decision, result=label, routes=dict(decision["routes"], combined=True))
    rows, merged = assemble(positions, docs, former, updated, baseline["records"], history["inventory"]["possible"])
    records = compare_layers(rows, previous["records"])
    left = project(records, pending, accepted)
    totals = {}
    for label, n in (("all", 5262), ("normal", 4313)):
        sample = [r for r in records if label == "all" or r["normal"]]
        checked = summary([r for r in merged if label == "all" or r["normal"]], n)
        prior = previous["totals"][label]["primary"]
        current = checked["primary"]
        changes = metrics(sample)
        require(checked["sources"] == baseline["totals"][label]["sources"] and
                current["linked"] == prior["linked"] + changes["transitions"]["newly_linked"]
                and current["checked"] == prior["checked"] + changes["fields"]
                and current["sole"] == prior["sole"] + changes["sole"]
                and all(current[k] == prior[k] for k in prior if k not in {"linked", "additional", "checked", "sole"}),
                "Changed original numerical evidence or independent warning")
        changes["routes"] = Counter(label for r in sample if not r["prior"] and r["now"]
                                     for label in {accepted[p] for p in r["paths"] if p in accepted})
        totals[label] = dict(changes, primary=current)
    return dict(inherited=old, confirmed=accepted, records=records, pending=left, totals=totals, **SAFETY)


def base_run(base, previous, pending, old, accepted):
    positions, docs, former, history, outcomes, _, _, _ = supplement(base)
    baseline = load(base / DESTINATION / "reconciliation", AUDIT)
    return apply(positions, docs, former, history, outcomes, baseline, previous, pending, old, accepted)


def detail(base):
    original = load(base / FOLDER / "interval-links", RESULT)
    previous = load(base / ROOT / "links", PROOF)
    printed = load(base / LOCATION / "printed", PRINTED)
    pending, targets, names, _, register = scope(base)
    require(printed["cases"] == pending and printed["selected"] == targets and printed["source"] == PROOF
            and printed["records"].keys() == printed["decisions"].keys() == targets.keys(),
            "Unverified physical readings")
    accepted = {}
    for p, item in targets.items():
        record = printed["records"][p]
        decision = register["decisions"][p]
        result = resolve_fields(item, record, decision, names)
        require(result == printed["decisions"][p] and record["earlier"] == pin(decision),
                "Different original evidence test")
        if result["accepted"]:
            accepted[p] = record["previous"]
    old = {p: "previous_interval" for p in original["confirmed"]} | previous["confirmed"]
    data = base_run(base, previous, pending, old, accepted)
    return dict(source=PROOF, inspection=PRINTED, **data)


def report(base=DEFAULT, *, save=False):
    packet = detail(base)
    require(pin(packet) == REVIEW, "Different combined field results")
    if save:
        persist(base / LOCATION / "review", packet)
    return dict(proof=pin(packet), documents=len(packet["confirmed"]), totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
