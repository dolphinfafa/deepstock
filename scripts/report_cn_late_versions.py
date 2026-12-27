"""Compare actual FY2019 versions after historical gaps. Do not substitute a later report into a prior month."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_fields import assess, documents
from scripts.cn_missing_earnings import DOCUMENTS, LEDGER, MISSING, inventory, pin, require
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_advanced_physical import corroborate
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_interim_comparisons import check_entry, naming
from scripts.report_cn_late_cutoffs import DATES, YEAR
from scripts.report_cn_late_readings import READING


FOLLOWING = "991f3daedb9d60bd178d03e59126d6dfc906bd559b5a1f7e96ea9a1e73e10d7c"


def evidence(base):
    _, _, _, titles, ledger = inventory(base)
    packet = open_register(base / MISSING / "annual", READING)
    rows = packet["records"]
    require(packet["host"] == "server" and packet["versions"] == VERSIONS and packet["source"] == DOCUMENTS
            and packet["ledger"] == ledger and pin(ledger) == LEDGER and rows.keys() == titles.keys()
            and pin({k: v["proof"] for k, v in rows.items()}) == packet["texts"], "Changed original evidence")
    descriptions = {p: [r[0], YEAR, check_entry(r, r[0]), naming(r), ledger[p][-1]] for p, r in titles.items()}
    papers = documents(rows, descriptions)
    for path, row in sorted(rows.items()):
        require(row["source"] == ledger[path][0] and row["complete"] == bool(row["physical"])
                and (not row["physical"] or row["physical"]["proof"] == row["proof"])
                and not papers[path]["anchors"], "Wrong issuer identity or physical text version")
        if row["complete"]:
            papers[path] = corroborate(papers[path], row, row["physical"])
    return papers


def check_day(code, entry, papers):
    cutoff = entry["next_public"]
    visible = [[day, path, status] for day, (path, status) in sorted(entry["full"].items()) if day < cutoff]
    require(visible and [r[0] for r in visible] == entry["visible"] and visible[0][0] == entry["directory"]
            and entry["following"] == cutoff == entry["next_provider"], "Incorrect check after the gap")
    for day, path, label in visible:
        item = papers[path]
        require((item["code"], item["period"], item["label"], item["stamp"]) == (code[:6], YEAR, label, day)
                and path[10:20].replace("-", "") == day, "Wrong historical version")
    selected, = entry["selected"]
    name, period, posted, token, kinds = selected[:5]
    require(name == "annual" and period == YEAR and posted < cutoff
            and entry["provider"][posted] == [token, kinds], "Non-annual or unavailable amount")
    groups = {}
    for rule, date in (("first", visible[0][0]), ("latest", visible[-1][0]), ("exact", posted)):
        paths = [p for d, p, _ in visible if d == date]
        groups[rule] = dict(day=date, **assess(paths, papers, token))
    values = [papers[p]["value"] for _, p, _ in visible]
    same = all(r["status"] == "same" for r in groups.values())
    return dict(code=code, cutoff=cutoff, provider=kinds, checks=groups, visible=visible,
                aligned=same, sole=same and len(visible) == 1 and visible[0][2] == "unmarked",
                changes=len(set(values) - {None}) > 1, incomplete=None in values)


def describe(packet):
    rows = packet["records"]
    views = {}
    for rule in ("first", "latest", "exact"):
        checks = [r["checks"][rule] for r in rows]
        views[rule] = dict(result=Counter(v["status"] for v in checks),
                           published=Counter(v.get("title", "absent") for v in checks),
                           repeated=sum(v["status"] == "same" and v["repeated"] for v in checks))
    papers = list(packet["papers"].values())
    return dict(issuers=len(rows), versions=len(papers), comparison=views,
                confirmed=sum(r["aligned"] for r in rows), unmarked=sum(r["sole"] for r in rows),
                changed=sum(r["changes"] for r in rows), unavailable=sum(r["incomplete"] for r in rows),
                warnings=Counter(k for r in papers for k in r["warnings"]),
                titles=Counter(v["label"] for v in papers), identity=Counter(v["status"] for v in papers),
                matched=sum(bool(v["value"]) for v in papers),
                repeated=sum(len(v["pages"]) > 1 for v in papers),
                revised_issuers=packet["revised_issuers"])


def reconcile(base):
    papers = evidence(base)
    directory = load(base / MISSING / "dates", DATES)
    later = directory["later_audit"]
    checks, seen = [], set()
    updated = {}
    for code, record in sorted(later.items()):
        review = check_day(code, record, papers)
        checks.append(review)
        files = [v[0] for v in record["full"].values()]
        require(not seen.intersection(files) and all(papers[p]["code"] == code[:6] for p in files),
                "Wrong issuer or repeated annual document")
        seen.update(files)
        if len(files) > 1:
            revisions = [papers[p] for p in files]
            amounts = {r["value"] for r in revisions}
            updated[code] = dict(changed=len(amounts - {None}) > 1, absent=None in amounts,
                                 warnings=any(r["warnings"] for r in revisions),
                                 outside=sum(r["stamp"] >= review["cutoff"] for r in revisions))
    require(seen == papers.keys() and len(checks) == 91 and len(updated) == 19, "Missing annual review")
    revisions = {k: sum(r[k] for r in updated.values()) for k in ("changed", "absent", "warnings", "outside")}
    return dict(records=checks, papers=papers, later_versions=updated, revised_issuers=revisions,
                sources=[LEDGER, READING, DATES], **LOCKS)


def report(base, *, save=False, symbol=None):
    packet = reconcile(base)
    key = pin(packet)
    require(key == FOLLOWING, "Changed subsequent evidence")
    if save:
        require(persist(base / MISSING / "following", packet) == key, "Changed later comparison")
    if symbol is None:
        return dict(proof=key, **describe(packet), **LOCKS)
    matched = [r for r in packet["records"] if r["code"] == symbol]
    require(len(matched) == 1, "No unique later annual check")
    record = matched[0]
    files = {p: {k: v for k, v in packet["papers"][p].items() if k != "value"} for _, p, _ in record["visible"]}
    return dict(proof=key, subsequent_only=record, reports=files, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--symbol")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
