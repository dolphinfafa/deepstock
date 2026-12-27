"""Compare original warning pages and later FY2019 corrections against their own dated filings only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import SERVER
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_missing_earnings import MISSING, pin, require
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_late_cutoffs import DATES
from scripts.report_cn_late_grids import FOLLOWING, GRIDS
from scripts.report_cn_late_readings import READING


CONFIRMATION = "d971d982eee3565428826926e487d5371224f70745ed40cdd8a0639347179e9f"


def identity(code, pages):
    """Make the two observed vetoes visible. Require the verbatim reporting entity and source of the other cue."""
    cover = norm(pages[0])
    if code == "600671":
        require("\u516c\u53f8\u4ee3\u7801:600671" in cover and "\u676d\u5dde\u5929\u76ee\u5c71\u836f\u4e1a\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u5e74\u5ea6\u62a5\u544a" in cover
                and re.findall(r"(?<![0-9])[0-9]{6}(?![0-9])", cover) == [code]
                and "A\u80a1\u4e0a\u6d77\u8bc1\u5238\u4ea4\u6613\u6240\u5929\u76ee\u836f\u4e1a600671ST\u5929\u76ee" in norm(pages[5])
                and "\u957f\u57ce\u5f71\u89c6\u80a1\u4efd\u6709\u9650\u516c\u53f8(\u80a1\u7968\u4ee3\u7801:002071)" in norm(pages[4])
                and "\u957f\u57ce\u56fd\u9645\u52a8\u6f2b\u6e38\u620f\u80a1\u4efd\u6709\u9650\u516c\u53f8(\u80a1\u7968\u4ee3\u7801:000835)" in norm(pages[4]),
                "Incorrect company, stock listing or affiliated entity")
        return dict(code=code, pages=[1, 5, 6], context="other_companies")
    require(code == "002359" and "\u5317\u8baf\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f82019\u5e74\u5e74\u5ea6\u62a5\u544a\u5168\u6587" in cover
            and "2018\u5e74\u5e74\u5ea6\u62a5\u544a" not in cover and "\u5bf9\u516c\u53f8\u300a2018\u5e74\u5e74\u5ea6\u62a5\u544a\u300b" in norm(pages[1])
            and "\u80a1\u7968\u7b80\u79f0*ST\u5317\u8baf\u80a1\u7968\u4ee3\u7801002359" in norm(pages[6]), "Competing issuer or period")
    return dict(code=code, pages=[1, 2, 7], context="previous_report")


def original_pages(base, cache, papers):
    proofs = open_register(base / MISSING / "annual", READING)["records"]
    records = {}
    for path, p in papers.items():
        if p["status"] == "direct":
            continue
        require(p["status"] == "conflict", "Unexpected new identity class")
        file = resolve(path, [base / name for name in SERVER])
        require(file and file[1] == p["digest"], "Different annual report")
        item, proof = cached(*file, cache)
        require(proof == proofs[path]["proof"] and not any(item["issues"].values()), "Changed identity reading")
        first, second = [identity(p["code"], v) for v in item["pages"].values()]
        require(first == second, "Different identity context")
        records[path] = dict(first, readings=proof)
    require(len(records) == 3, "Wrong identity group")
    return records


def clarify(paper, record, identity_ok):
    result = dict(paper)
    if record:
        require(paper["code"] == record["code"] and paper["digest"] == record["source"]
                and paper["value"] in (None, record["statement"]), "Wrong reported version")
        issues = set(paper["warnings"])
        issues.discard("no_shared_column")
        if record["annual"] != record["statement"]:
            issues.add("competing_values")
        if record["quarterly"] != record["statement"]:
            issues.add("quarter_warning")
        if record["opposite"] or record["zero"]:
            issues.add("sign")
        result.update(value=record["statement"], warnings=sorted(issues))
    require(result["value"] and ((paper["status"] == "conflict") == bool(identity_ok)), "Incomplete positions")
    return result


def review(code, info, papers):
    cutoff = info["next_public"]
    selected, = info["selected"]
    day, expected = selected[2:4]
    versions = []
    for d, (path, label) in sorted(info["full"].items()):
        entry = papers[path]
        require(entry["code"] == code[:6] and entry["stamp"] == d and entry["label"] == label,
                "Changed name, title or date")
        versions.append(dict(day=d, path=path, title=label, value=entry["value"], warnings=entry["warnings"]))
    available = [r for r in versions if r["day"] < cutoff]
    require(available and cutoff == info["next_provider"] and day == max(d for d in info["provider"] if d < cutoff)
            and info["provider"][day][0] == expected, "Later information used too early")
    exact = [r for r in available if r["day"] == day]
    same = all(r["value"] == expected for r in available)
    issues = sorted({item for r in available for item in r["warnings"]})
    confirmed = same and bool(exact) and not issues
    unmarked = len(available) == 1 and available[0]["title"] == "unmarked"
    earlier = dict(code=code, day=day, cutoff=cutoff, seen=[r["path"] for r in available],
                   exact=bool(exact), agreement=same, issues=issues, supported=confirmed,
                   sole=confirmed and unmarked)
    changes = []
    for d, (token, _) in sorted(info["provider"].items()):
        if d < cutoff:
            continue
        later = [r for r in versions if r["day"] == d]
        require(len(later) == 1, "Unmatched later provider record")
        changes.append(dict(day=d, code=code, after=cutoff, path=later[0]["path"], changed=token != expected,
                            matched=token == later[0]["value"], reports_changed=later[0]["value"] != available[0]["value"]))
    return earlier, changes, len({r["value"] for r in versions}) > 1


def reconcile(base, cache):
    earlier = load(base / MISSING / "following", FOLLOWING)
    original = earlier["papers"]
    layout = load(base / MISSING / "grids", GRIDS)
    cohort = load(base / MISSING / "dates", DATES)["later_audit"]
    names = original_pages(base, cache, original)
    require(layout["original"] == FOLLOWING and set(layout["checks"]) ==
            {p for p, v in original.items() if v["warnings"] or p in names}, "Wrong rechecked grids")
    checked = {p: clarify(v, layout["checks"].get(p), p in names) for p, v in original.items()}
    records, updates, revised = [], [], []
    for code, info in sorted(cohort.items()):
        before, after, changed = review(code, info, checked)
        records.append(before)
        updates.extend(after)
        if changed:
            revised.append(code)
    require(len(records) == 91 and all((not v["aligned"] or r["supported"]) and v["code"] == r["code"]
            for v, r in zip(earlier["records"], records, strict=True)), "Earlier verified reading changed")
    return dict(records=records, later=updates, differing_versions=revised, names=names,
                sources=[FOLLOWING, DATES, READING, GRIDS], **LOCKS)


def report(base, cache, *, save=False):
    packet = reconcile(base, cache)
    key = pin(packet)
    require(key == CONFIRMATION, "Changed follow-up comparison")
    if save:
        require(persist(base / MISSING / "grid-check", packet) == key, "Changed follow-up comparison")
    rows = packet["records"]
    return dict(proof=key, names=Counter(v["context"] for v in packet["names"].values()),
                following={k: sum(v[k] for v in rows) for k in ("exact", "agreement", "supported", "sole")},
                warnings=Counter(w for r in rows for w in r["issues"]), revised=len(packet["differing_versions"]),
                changes={k: sum(v[k] for v in packet["later"]) for k in ("changed", "matched", "reports_changed")},
                later=len(packet["later"]), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
