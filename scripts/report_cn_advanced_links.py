"""Replay the fixed fiscal-advance cases under two separately identified earlier-issuer checks."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_fields import caution_dates, month
from scripts.report_cn_advanced_evidence import (
    COMBINED, DOCS, FLAGS, FOLDER, LOCKS, PERIODIC, PROOF, REFERENCE, distinct, fields, load, pin, require, signature,
)
from scripts.report_cn_advanced_names import IDENTITY

COMPARISON = "298ac3825713dc6885836db6e453eec24c056e9170066116f8a40033cc722f67"
MODES = ("strict", "supplement")


def apply(papers, decisions, mode):
    require(mode in MODES and {p for p, r in papers.items() if r["status"] in ("earlier", "name_only")}
            == decisions.keys(), "Incomplete name-only decisions or unsupported rule")
    adjusted = dict(papers)
    for p, result in decisions.items():
        paper = papers[p]
        require((paper["label"], paper["code"], paper["period"], paper["stamp"]) ==
                (result["title"], result["code"], result["fiscal"], result["day"])
                and bool(paper["anchors"]) == (paper["status"] == "earlier")
                and (paper["label"] == "unmarked" or not result["supports"]), "Wrong original report or title")
        anchors = set(result["supports"])
        if mode == "supplement":
            anchors.update(paper["anchors"])
        adjusted[p] = dict(paper, status="earlier" if anchors else "name_only", anchors=sorted(anchors))
    return adjusted


def comparison(before, after):
    require(len(before) == len(after), "Wrong paired cases")
    report = {}
    for flag in FLAGS:
        gains, losses, retained = [], [], []
        for a, b in zip(before, after, strict=True):
            require((a["issuer"], a["cutoff"], a["version"]) == (b["issuer"], b["cutoff"], b["version"]),
                    "Misaligned issuer dates")
            if a[flag] and b[flag]:
                retained.append(b)
            elif a[flag]:
                losses.append(a)
            elif b[flag]:
                gains.append(b)
        report[flag] = dict(total=signature(retained + gains), gains=signature(gains),
                            losses=signature(losses), retained=len(retained))
    return report


def summarize(original, rows, cases):
    uses, changes = [], Counter()
    for a, b in zip(original, rows, strict=True):
        require(a["roles"].keys() == b["roles"].keys() and a["degree"] == b["degree"]
                and a["notice"] == b["notice"] and a["warning"] == b["warning"],
                "Different fiscal components or warnings")
        for role, new in b["roles"].items():
            old = a["roles"][role]
            require(old["visible"] == new["visible"] and old["stamp"] == new["stamp"]
                    and old["period"] == new["period"], "Changed publication dates")
            left, right = old["exact"]["status"], new["exact"]["status"]
            if left != right:
                require("identity" in (left, right), "Unexpected accounting or date change")
                changes[left + "_to_" + right] += 1
            uses.append(new)
    groups = {}
    for name, key, value, n in (("all", None, None, 2487), ("opposite", "paired_history", "opposite", 357),
                                ("addition", "history", "new_period_addition", 351), ("missing", "history", "new_gap", 37)):
        pairs = [(x, y) for x, y in zip(original, rows, strict=True) if key is None or x[key] == value]
        require(len(pairs) == n, "Changed fiscal-advance subset")
        groups[name] = comparison([x for x, _ in pairs], [y for _, y in pairs])
    require(len(uses) == 6696 and not any(r["total"]["months"] for r in groups["missing"].values()),
            "Changed dated coverage or unavailable annual")
    return dict(uses=fields(uses)["exact"], terms=distinct(rows, cases)["all"], changes=changes, groups=groups)


def inspect(base):
    links = load(base / COVERS / "links", IDENTITY)
    prior = load(base / FOLDER / "columns", PROOF)
    cases = load(base / FOLDER / "evidence", PERIODIC)["records"]
    ages = load(base / FOLDER / "ages", REFERENCE)["records"]
    titles = json.loads((base / DOCS / "sources.json").read_bytes())
    require(pin(titles) == COMBINED, "Different dated file list")
    papers, original, decisions = prior["papers"], prior["records"], links["records"]
    notices = caution_dates(titles)

    def replay(source):
        return [month(c, a, source, notices) for c, a in zip(cases, ages, strict=True)]

    require(replay(papers) == original, "The initial dated check did not reproduce")
    prior_links = {p for p, v in papers.items() if v["status"] == "earlier"}
    strict = {p for p, r in decisions.items() if r["supports"]}
    require(len(prior_links) == 291 and len(decisions) == 488, "Unexpected original links")
    details = {}
    for k, selected in (("old_only", prior_links - strict), ("new_only", strict - prior_links),
                        ("both", strict & prior_links), ("neither", decisions.keys() - prior_links - strict)):
        details[k] = dict(total=len(selected), titles=Counter(papers[p]["label"] for p in selected),
                          sources=Counter(decisions[p]["source"] for p in selected))
    result, records = {}, {}
    for mode in MODES:
        revised = apply(papers, decisions, mode)
        rows = replay(revised)
        result[mode] = summarize(original, rows, cases)
        records[mode] = rows
    require(all(not v["losses"]["months"] for v in result["supplement"]["groups"]["all"].values()),
            "Supplement changed the original supported sample")
    return dict(identity=details, records=records, results=result,
                sources=[PROOF, IDENTITY, PERIODIC, REFERENCE, COMBINED], **LOCKS)


def report(base, *, save=False):
    packet = inspect(base)
    require(pin(packet) == COMPARISON, "Different issuer-only comparison")
    if save:
        persist(base / COVERS / "comparison", packet)
    return dict(proof=pin(packet), links=packet["identity"], results=packet["results"], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
