"""Reopen the interim source reports and select potential parent-income pages before geometry."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import extract, norm
from scripts.report_cn_native_amounts import body, signed_pages
from scripts.report_cn_revised_amounts import REVIEW, reviewed
from scripts.report_cn_statement_evidence import require

MONTHS = "2f01f864d07522f7f3a62e7453c0b1e31d92719ae02545cf00701e1bdfb2b090"
TERMS = "8adf756750abd4e58237f6898e382b4aac97c7ce61cb9a17afe75fde5dcc4685"
INTERIM = "54d5f1068130282992c953c2d8aef18e34b636d5cf74766c26ee8866c602fbb1"
FIELD = {"one_column", "column_conflict", "different_version", "labels_only", "missing", "no_text"}
STOP = re.compile(r"[\u0000-\u001f\u007f]")
CUES = re.compile(r"\u5f52\u5c5e.{0,135}?(?:\u51c0\u5229\u6da6|\u51c0\u4e8f\u635f)|\u6bcd\u516c\u53f8(?:\u80a1\u4e1c|\u6240\u6709\u8005).{0,95}?\u51c0\u5229\u6da6")
TABLES = re.compile(r"\u5408\u5e76.{0,14}?\u5229\u6da6\u8868|\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e|\u975e\u7ecf\u5e38\u6027\u635f\u76ca|\u6bcf\u80a1\u6536\u76ca|\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")


def scope(records):
    chosen, papers = [], {}
    for row in records:
        if row["cohort"] != "strict" or set(row["issues"]) - FIELD:
            continue
        if not all(len(p["releases"]) == 1 and p["releases"][0][:2] == [p["stamp"], "unmarked"]
                   for p in row["parts"].values()):
            continue
        require(set(row["parts"]) == {"current", "annual", "interim"}, "Missing part")
        chosen.append(row)
        for part in row["parts"].values():
            path = part["releases"][0][3]
            spec = (row["c"], part["period"], part["stamp"], part["token"], part["evidence"])
            require(part["period"] < part["stamp"] < row["cut"] and papers.setdefault(path, spec) == spec,
                    "Non-unique document role or date")
    targets = {k: v for k, v in papers.items() if not v[1].endswith("1231") and v[-1] != "verified_register"}
    require(pin(chosen) == MONTHS and pin(papers) == TERMS and pin(targets) == INTERIM, "Changed page scope")
    return chosen, papers, targets


def physical(pages):
    """Poppler emits a final form feed for the last physical page."""
    require(len(pages) >= 2 and pages[-1] == "", "Unexpected page delimiter")
    return pages[:-1]


def parent_hint(text):
    chinese = re.sub(r"[^\u4e00-\u9fff]", "", STOP.sub("", norm(text)))
    return bool(CUES.search(chinese) and TABLES.search(chinese))


def pages_for(layout, raw, old, token):
    require(len(layout) == len(raw) and len(layout) + 1 == old["pages"], "Changed page count")
    prior = {item[0] for item in old["locations"]}
    plan = set(prior)
    hints = []
    for i, (a, b) in enumerate(zip(layout, raw, strict=True), 1):
        locations = [int(parent_hint(s)) for s in (a, b)]
        if any(locations):
            plan.add(i)
            hints.append([i, *locations])
    require(all(0 < n <= len(raw) for n in plan), "Invalid cited page")
    # The expected amount never determines the selection of additional pages.
    _, found = signed_pages(raw, token)
    return dict(pages=len(raw), prior=sorted(prior), hints=hints, selected=sorted(plan), raw=found)


def report(base, *, save=False, progress=False):
    data = reviewed(base)
    chosen, papers, targets = scope(data["reviewed"])
    stores = roots(base) + [base / DOCUMENTS]
    records = {}
    for i, (path, (issuer, period, day, token, grade)) in enumerate(sorted(targets.items()), 1):
        file, sha = resolve(path, stores)
        old = data["documents"][path]
        require(sha == old["digest"] and old["period"] == period and old["date"] == day, "Changed publication")
        reviewed_pages = pages_for(physical(extract(file)), physical(body(file)), old, token)
        records[path] = dict(digest=sha, code=issuer, period=period, day=day, token=token, grade=grade, **reviewed_pages)
        if progress and i % 100 == 0:
            print(json.dumps(dict(interims=i, total=len(targets))), flush=True)
    packet = dict(documents=records, source=REVIEW, targets=INTERIM, holdout_locked=True,
                  strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "interim-pages", packet)
    items = list(records.values())
    return dict(documents=len(records), terms=len(papers), months=len(chosen), evidence=pin(packet),
                pages=sum(x["pages"] for x in items), prior=sum(len(x["prior"]) for x in items),
                candidates=sum(len(x["selected"]) for x in items), grades=Counter(x["grade"] for x in items),
                empty=Counter(x["grade"] for x in items if not x["selected"]),
                raw_two=Counter(x["grade"] for x in items if len(x["raw"]) >= 2),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
