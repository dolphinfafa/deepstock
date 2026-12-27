"""Measure direct earlier report evidence and missing counterparts without importing a name from the future."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.cn_primary_intervals import (
    DEFAULT, FOLDER, OUTPUT, SAFETY, SCOPE, eligible, issues, load, permitted, persist, pin, require,
)
from scripts.report_cn_interval_additions import (
    EXTRA, FOLDER as FURTHER, LEDGER, PROSPECTS, REQUESTS, assignment, size,
)
from scripts.report_cn_interval_covers import CHECKS, HELD, MISSING, validate
from scripts.report_cn_introduction_links import (
    AUDIT, DESTINATION, assemble, compare_layers, metrics, summary, supplement,
)


RESULT = "464c2b93d02676daed9221671597792af8bcc5756e401fcfdddb43f82fc2acbf"


def bindings(base, packet):
    inputs = {}
    for host, key in CHECKS.items():
        source = load(base / FOLDER / "interval-covers", key)
        docs = source["covers"]
        require(source["host"] == host and source["source"] == SCOPE and docs.keys() == source["ledger"].keys()
                and docs.keys() == source["records"].keys() and not inputs.keys() & docs.keys(), "Unbound cover")
        if host == "server":
            require(packet["local"] == {p: r[0] for p, r in source["ledger"].items()}, "Different server files")
        else:
            require(pin(source["ledger"]) == HELD
                    and pin(sorted(packet["files"].keys() - packet["local"].keys())) == MISSING,
                    "Different previous files")
        for p, r in docs.items():
            entry = packet["files"][p]
            require(source["records"][p] == entry and r["valid"] == validate(r, entry), "Unbound issuer or role")
        inputs.update(docs)
    return inputs


def known_names(ids, readings, prior, inputs, files):
    names = defaultdict(set)
    for p, item in ids.items():
        issuer = item["code"], item["organization"]
        if item["company"]:
            names[item["company"]].add(issuer)
        if p in readings:
            for view in readings[p]["views"].values():
                for field in view["claims"]:
                    names[field["name"]].add(issuer)
                if key := view["intro"]["legal"]:
                    names[key].add(issuer)
    for p, item in inputs.items():
        issuer = files[p]["code"], files[p]["organization"]
        for mode in ("pdfium", "pypdf"):
            if key := item[mode].get("legal"):
                names[key].add(issuer)
    for p, item in prior.items():
        for mode in ("layout", "raw"):
            if key := item[mode].get("legal"):
                names[key].add((item["code"], item["organization"]))
    return names


def compare(subject, end, group, inputs, names, blocked):
    """One contradiction vetoes the whole earlier period. Record missing counterparts explicitly."""
    word = subject["company"]
    require(word and subject["status"] == "unmarked", "Require an eligible original")
    rejected, direct, missing = set(), [], []
    if names.get(word) != {(subject["code"], subject["organization"])}:
        rejected.add("issuer")
    if end in blocked:
        rejected.add("prior_veto")
    if group["marked"] or group["tied"]:
        rejected.add("version")
    if not group["complete"]:
        rejected.add("interval")
    if not group["both"]:
        rejected.add("pair")
    for item in group["items"]:
        p = item["path"]
        require(eligible(subject, item) and item["period"] == end, "Changed publication date or organization")
        if group["marked"] or group["tied"]:
            continue
        if p not in inputs:
            missing.append(p)
            continue
        row = inputs[p]
        if row["status"] == "conflict" or any(row[mode].get("legal") not in {None, word} for mode in ("pdfium", "pypdf")):
            rejected.add("identity")
        if row["form"] != item["role"] or not row["complete"]:
            rejected.add("form")
        if row["valid"] and row["name"] == word:
            direct.append(p)
    accepted = bool(direct) and not rejected and not missing
    possible = bool(missing) and not rejected
    require((not accepted and not possible) or permitted(group), "Invalid earlier period")
    return dict(rejected=sorted(rejected), direct=sorted(direct), missing=sorted(missing),
                accepted=accepted, possible=possible)


def checks(base, extra=None):
    packet = load(base / FOLDER / "intervals", SCOPE)
    first, latest, text, ids, opened, active = issues(base)
    require(packet["subjects"] == active, "Unverified subject population")
    inputs = bindings(base, packet)
    if extra is not None:
        require(not extra.keys() & inputs.keys(), "Repeated earlier cover")
        inputs.update(extra)
    names = known_names(ids, text["readings"], first["held"] | latest["directory"]["recovered"], inputs, packet["files"])
    decisions = {}
    for p, item in active.items():
        vetoes = set(first["documents"][p]["excluded"]) | set(latest["documents"].get(p, {}).get("warnings", []))
        decisions[p] = {end: compare(item, end, group, inputs, names, vetoes)
                        for end, group in packet["groups"][p].items()}
    return packet, inputs, decisions


def prospects(packet, facts):
    potential = {p for p, results in facts.items() if any(d["accepted"] or d["possible"] for d in results.values())}
    exact = {p for p, results in facts.items() if any(d["accepted"] for d in results.values())}
    required = {}
    for code, months in packet["cases"].items():
        for day, case in months.items():
            pending = set(case["paths"]) - exact
            if pending and pending <= potential:
                required[(code, day)] = sorted(pending)
    tasks = {path: packet["files"][path] for p in sorted(set().union(*required.values()))
             for v in facts[p].values() if v["possible"] for path in v["missing"]}
    return required, tasks


def final(base):
    previous, _, original = checks(base)
    possible, tasks = prospects(previous, original)
    require(pin(original) == PROSPECTS and len(possible) == 13 and pin(tasks) == REQUESTS
            and tasks == assignment() and all(previous["cases"][c][d]["normal"] for c, d in possible),
            "Unverified interval opportunity")
    record = load(base / FURTHER / "review", EXTRA)
    require(record["host"] == "quantitative" and record["source"] == SCOPE and record["earlier"] == PROSPECTS
            and record["records"] == tasks and record["ledger"].keys() == record["covers"].keys() == tasks.keys()
            and pin(record["ledger"]) == LEDGER and size(record["ledger"]) == 5189924, "Unbound later inspection")
    for p, entry in record["covers"].items():
        require(entry["valid"] == validate(entry, tasks[p]), "Changed direct code")
    merged, inputs, decisions = checks(base, record["covers"])
    require(merged == previous, "Previous evidence changed")
    return merged, inputs, original, decisions, possible


def counts(packet, findings):
    rows = [case for group in packet["cases"].values() for case in group.values()]
    r = {p for p, b in findings.items() if any(v["accepted"] for v in b.values())}
    possible = {p for p, b in findings.items() if any(v["possible"] for v in b.values())}
    all_checks = [v for b in findings.values() for v in b.values()]
    layers = {}
    for label, keys in (("current", r), ("with_missing", r | possible), ("all_subjects", set(findings))):
        cohort = [c for c in rows if set(c["paths"]) <= keys]
        layers[label] = dict(documents=len(keys), cases=len(cohort), normal=sum(c["normal"] for c in cohort))
    return dict(periods=len(all_checks), accepted=sum(v["accepted"] for v in all_checks),
                vetoes=Counter(k for v in all_checks for k in v["rejected"]),
                needs=sum(v["possible"] for v in all_checks), layers=layers)


def detail(base):
    packet, inputs, original, decisions, possible = final(base)
    positions, docs, previous, history, outcomes, subjects, directory, unresolved = supplement(base)
    latest = load(base / FOLDER / "introduced", OUTPUT)
    require(latest["documents"] == subjects and latest["directory"] == directory
            and latest["missing"] == unresolved, "Prior identity check changed")
    baseline = load(base / DESTINATION / "reconciliation", AUDIT)
    active = {p: sorted(k for k, item in group.items() if item["accepted"])
              for p, group in decisions.items() if any(item["accepted"] for item in group.values())}
    for p in active:
        old = outcomes[p]
        require(not old["routes"]["combined"], "No duplicate earlier evidence")
        outcomes[p] = dict(old, result="previous_interval", routes=dict(old["routes"], combined=True))
    rows, combined = assemble(positions, docs, previous, outcomes, baseline["records"], history["inventory"]["possible"])
    cases = compare_layers(rows, latest["cases"])
    totals = {}
    for label, n in (("all", 5262), ("normal", 4313)):
        cohort = [row for row in cases if label == "all" or row["normal"]]
        audit = summary([row for row in combined if label == "all" or row["normal"]], n)
        require(audit["sources"] == baseline["totals"][label]["sources"], "Changed numerical evidence")
        totals[label] = dict(metrics(cohort), primary=audit["primary"])
    return dict(inputs=[OUTPUT, SCOPE, *CHECKS.values(), EXTRA], previous=PROSPECTS, decisions=decisions,
                scope=sorted([code, day, paths] for (code, day), paths in possible.items()),
                confirmed=active, before=counts(packet, original), after=counts(packet, decisions), totals=totals,
                readings=len(inputs), records=cases, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = detail(base)
    require(pin(packet) == RESULT, "Different period outcomes")
    if save:
        persist(base / FOLDER / "interval-links", packet)
    return dict(proof=pin(packet), before=packet["before"], after=packet["after"], totals=packet["totals"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
