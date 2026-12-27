"""Retrospective issuer links. Preserve the original numerical, title, disclosure and cover warnings."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_primary_covers import (
    DESTINATION, EXTENDED, HISTORY, INTRO, LINKS, NEW, ORIGINAL, PAGES, PRINTED, READING, REPORTS, SCOPE,
    SPANS, USES, VETO, evidence, pin, require, start,
)
from scripts.report_cn_issue_versions import DEFAULT, IDS, PROBLEMS, SAFETY, persist

AUDIT = "7c20c121ab59bd93d9748b61ac290cb03c9df37c730d8e504159404776425c3f"
MODES = ("retained", "server", "combined", "supplement")


def eligible(subject, row):
    return (row["code"], row["organization"]) == (subject["code"], subject["organization"]) and (
        row["period"] < subject["period"] and row["period"] < row["day"] < subject["day"]
        and start(subject["day"]) <= row["day"])


def printed(record):
    return all(record[k]["printed"] in PRINTED for k in ("layout", "raw"))


def block(row, cover, known, aliases):
    state = cover["verdict"]
    if state not in ("standard", "doubled"):
        return state
    legal = cover["layout"]["legal"]
    if not legal or legal != cover["raw"]["legal"] or (known and pin(legal) != known):
        return "name_difference"
    if aliases.get(legal) != {(row["code"], row["organization"])}:
        return "ambiguous_issuer"
    if printed(cover):
        return "printed"
    if row["status"] != "unmarked":
        return "marked"
    return None


def dated(subject, name, group, prior, local, remote):
    """Apply a veto to the whole period even when the other form agrees."""
    rejected = {d for d, _, _ in group["warnings"]}
    available, missing = {}, []
    server = set(prior["prior"])
    for row in group["chosen"]:
        path, end = row["path"], row["period"]
        require(eligible(subject, row), "Later identity, incorrect issuer or unsuitable interval")
        if path not in local and path not in remote:
            missing.append(path)
        if path in local:
            item = local[path]
            require(all(item[k] == v for k, v in row.items()), "Different earlier filing")
            if item["verdict"] in VETO or any(item[k]["legal"] and item[k]["legal"] != name for k in ("layout", "raw")):
                rejected.add(end)
            if path in server:
                require(printed(item) and item["anchor"] and item["layout"]["legal"] == name,
                        "Incorrect prior evidence")
                available[path] = end
        if path in remote:
            item = remote[path]
            require(item["code"] == subject["code"] and item["period"] == end, "Changed remote issuer or period")
            if item["status"] == "conflict" or item["form"] != row["role"] or (item["name"] and item["name"] != name):
                rejected.add(end)
            elif item["valid"] and item["status"] == "direct" and item["name"] == name:
                available[path] = end
    require(server <= available.keys(), "Unbound claimed earlier link")
    return sorted(p for p, end in available.items() if end not in rejected), sorted(rejected), sorted(missing)


def earlier_full(row, legal, extra, ids, extended, blocked):
    """An additional test using unmarked, directly labelled full forms from different earlier periods."""
    options = []
    for path in sorted(extra):
        prior = ids[path]
        doc = extended[path]
        if not eligible(row, prior) or prior["period"] in blocked or prior["status"] != "unmarked":
            continue
        if doc["verdict"] == "standard" and printed(doc) and prior["company"] == legal == doc["layout"]["legal"]:
            options.append(path)
    return options


def decide(path, source, ids, extended, extra, group):
    subject = ids[path]
    choices, _, local, remote, aliases, prior, previous = group
    view = extended[path]
    known = source["general"][path]["name"]
    decision = block(subject, view, known, aliases)
    passed, rejected, absent, alternatives = [], [], [], []
    if not decision:
        legal = view["layout"]["legal"]
        if path in choices:
            passed, rejected, absent = dated(subject, legal, choices[path], prior[path], local, remote)
            alternatives = earlier_full(subject, legal, extra, ids, extended, rejected)
            decision = "earlier" if passed else "none"
        else:
            decision = "incomplete"
    old = previous.get(path, {}).get("source", "unassigned")
    server = prior.get(path, {}).get("source", "unassigned")
    routes = dict(retained=old in {"both", "summary", "full", "printed"},
                  server=server in {"both", "summary", "full", "printed"},
                  combined=decision in {"earlier", "printed"},
                  supplement=bool(decision in {"earlier", "printed"} or alternatives))
    return dict(result=decision, retained=old, server=server, earlier=passed, excluded=rejected, absent=absent,
                alternative=alternatives, prior_name=bool(known), routes=routes, owner=pin(subject),
                document=view["digest"], proof=pin(view))


def review(row, docs, decisions):
    terms = list(row["fields"].values())
    paths = {p for term in terms for p in term["paths"]["exact"]}
    weak = sorted(p for p in paths if docs[p]["identity"] not in IDS)
    require(weak and row["tests"]["same"] and not row["tests"]["linked"]
            and all(term["paths"]["exact"] for term in terms), "Not an unresolved issuer link")
    results = {mode: all(decisions[p]["routes"][mode] for p in weak) for mode in MODES}
    fields = not row["tests"]["previous_dispute"] and all(not PROBLEMS.intersection(t["warnings"]) for t in terms)
    single = row["tests"]["unique"] and row["tests"]["sole"]
    return dict(code=row["code"], cutoff=row["cutoff"], source=pin(row), paths=weak, normal=row["normal"],
                resolved=results, fields=fields, single=single,
                reasons=sorted({decisions[p]["result"] for p in weak if not decisions[p]["routes"]["combined"]}))


def count(records):
    data = {}
    for method in MODES:
        matches = [r for r in records if r["resolved"][method]]
        data[method] = dict(cases=len(matches), issuers=len({r["code"] for r in matches}),
                            clear=sum(r["fields"] for r in matches),
                            sole=sum(r["fields"] and r["single"] for r in matches))
    unresolved = Counter("+".join(r["reasons"]) for r in records if r["reasons"])
    require(len(records) == data["combined"]["cases"] + sum(unresolved.values()), "Incomplete case assignment")
    return dict(total=len(records), methods=data, remaining=unresolved)


def inspect(base):
    cases, uses, weak, source, ids, extended, baseline, extra, group = evidence(base)
    choices, gaps, local, remote, _, _, _ = group
    decisions = {p: decide(p, source, ids, extended, extra, group) for p in sorted(weak)}
    records = [review(row, source["docs"], decisions) for row in cases]
    selected = {v["path"] for g in choices.values() for v in g["chosen"]}
    anchors = {p: [pin(local[p]) if p in local else None, pin(remote[p]) if p in remote else None]
               for p in selected}
    summary = dict(reports=len(uses), considered=len(weak), reopened=len(extended),
                   directory=len(choices), candidates=len(anchors), server=len(selected & local.keys()),
                   quantitative=len(remote), both=len(remote.keys() & local.keys()),
                   decisions=Counter(r["result"] for r in decisions.values()),
                   alternatives=sum(bool(r["alternative"]) for r in decisions.values()),
                   original_context=Counter(v[0][0] for v in baseline.values()),
                   all=count(records), normal=count([r for r in records if r["normal"]]))
    return dict(inputs=[READING, PAGES, ORIGINAL, SCOPE, USES, INTRO, EXTENDED, HISTORY, SPANS, REPORTS, LINKS, NEW],
                records=records, anchors=anchors, assignments=choices, gaps=gaps, baseline=baseline,
                decisions=decisions, summary=summary, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == AUDIT, "Different issuer decisions")
    if save:
        persist(base / DESTINATION / "links", packet)
    return dict(proof=pin(packet), summary=packet["summary"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
