"""Compare supplemental documents on their own dates. Never replace a C1 periodic observation."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_fields import combine
from scripts.report_cn_advanced_evidence import (
    COMBINED, DOCS, FOLDER, LOCKS, PERIODIC, PROOF as COLUMNS, PROOFS, load, pin, require,
)
from scripts.report_cn_advanced_notices import SPECIAL
from scripts.report_cn_advanced_scan import PROOF as SCAN, assess

ARCHIVES = {
    "server": "de52eb048625f5171e0b1a4cb7aee3647ec53cd5ec69f4577f321636bb512a32",
    "previous": "243fe0a7ae8d4361aee77c7190662656fdb6f81d1c3134aba0f65912df8981ac",
    "additional": "7b2e5a690972849e801fbe6c2cfb8a2ef75c05740b8d74244d844f0f16c79c31",
}


def collect(base):
    record = {}
    for scope, key in ARCHIVES.items():
        packet = load(base / DOCS / "special", key)
        entries = packet["records"]
        require(packet["scope"] == scope and pin(entries) == SPECIAL[scope]
                and not entries.keys() & record.keys(), "Unregistered supplemental documents")
        record.update(entries)
    scan = load(base / DOCS / "scan", SCAN)
    require(scan["lead_only"] and scan["result"] == assess(scan["full"], scan["strips"]),
            "Changed diagnostic scan")
    return record, scan


def linked(notes, readings, scan):
    by_topic = {}
    for path, record in notes.items():
        require(all(record[k] == readings[path][k] for k in ("period", "code", "source", "proof"))
                and record["stamp"] == path[10:20].replace("-", ""), "Supplement does not match the original")
        by_topic.setdefault(record["topic"], []).append(record)
    require(len(notes) == 17 and notes[scan["path"]]["source"] == scan["source"]
            and notes[scan["path"]]["proof"] == scan["native"], "Different scanned packet")
    a, = by_topic["dated_adjustment"]
    b, = by_topic["dated_statements"]
    require(a["signed"] == b["signed"] and a["corrected"] == b["corrected"]
            and all(a["adds"] + b["adds"] + a["deltas"]) and len(a["deltas"]) == 3
            and len(a["adds"]) == 3 and len(b["adds"]) == 2,
            "Missing third-quarter reconciliation")
    audit, = by_topic["consolidated_audit"]
    notice, = by_topic["company_heading"]
    require(all(audit[k] == notice[k] for k in ("code", "period", "stamp", "original", "adjusted", "delta"))
            and not notice["signed"], "Inconsistent heading evidence")
    return by_topic


def notice_for(row, term, notes, scan, token, papers):
    code = row["issuer"][:6]
    period, stamp = term["period"], term["stamp"]
    require(stamp < row["cutoff"] and term["exact"]["status"] == "missing",
            "Supplement must have its own date and missing periodic report")
    positive, negative, relative, scope = [], [], [], []
    for path, doc in notes.items():
        if (doc["code"], doc["stamp"]) != (code, stamp):
            continue
        scope.append(path)
        for when, value in doc["signed"]:
            if period == when:
                (positive if value == token else negative).append(doc["topic"])
    require(scope and not (positive and negative), "Missing notice, ambiguous public figures or date")
    direct = sorted(positive)
    if negative:
        require(negative == ["offering_reviewed_unaudited"] and scan["path"] in scope
                and scan["result"]["value"] == token, "Inconclusive scan or conflicting offering evidence")
        label = "offering_conflict"
    elif positive:
        label = {("consolidated_audit",): "auditor", ("dated_adjustment", "dated_statements"): "two_corrections",
                 ("prior_comparison",): "comparative", ("listing_unaudited",): "listing"}[tuple(direct)]
    else:
        require(len(scope) == 1 and notes[scope[0]]["topic"] in ("finance_expenses", "revenue_and_cost"),
                "Unregistered topic")
        label = "scope_only"
    for day, file, title in term["visible"]:
        if day < stamp:
            value = papers[file]["value"]
            relative.append("unavailable" if not value else "same" if value == token else "different")
    return dict(issuer=row["issuer"], cutoff=row["cutoff"], period=period, stamp=stamp, role=term["role"],
                category=label, same=bool(positive), paths=sorted(scope), earlier=relative, comparisons=direct,
                other_roles=all(r is term or r["exact"]["status"] == "same" for r in row["roles"].values()))


def scaled(notes, cases, papers):
    figures = {p: r for p, r in notes.items() if r["topic"] == "thousand_yuan"}
    observations, results, kinds = set(), Counter(), Counter()
    for c, d, _, _, _, parts in cases:
        for role, (period, stamp, token, tag, paths) in parts.items():
            for path in paths:
                if path not in figures:
                    continue
                r = figures[path]
                require(r["period"] == period and r["code"] == c[:6] and r["stamp"] == stamp < d
                        and papers[path]["status"] in ("direct", "earlier") and not papers[path]["pages"]
                        and all(col["balanced"] for col in r["scaled"].values()), "Unverified scaled observation")
                results[role] += 1
                current = r["scaled"]["current"]
                kinds[tuple(key for key in ("parent", "other", "combined") if current[key] == token)] += 1
                observations.add((c, d))
    require(len(figures) == 3 and len(observations) == 2 and kinds == {("parent",): 6}, "Changed scaled control")
    return dict(documents=3, months=2, roles=results, ordinary_matches=6, unit="CNY_thousand",
                titles=Counter(papers[p]["label"] for p in figures))


def controls(readings, scan, papers, topics):
    def paper(key):
        path, = [p for p in papers if p.endswith("/" + key + ".PDF")]
        item = papers[path]
        require(item["status"] in ("direct", "earlier") and not item["warnings"] and item["value"],
                "Unresolved control document")
        return path, item

    disclosure, = topics["before_after_unscaled"]
    before, after = disclosure["columns"][0][2:]
    _, left = paper("1201731302")
    _, right = paper("1201924521")
    require(before == left["value"] and after == right["value"] and before != after
            and left["stamp"] < right["stamp"] == disclosure["stamp"], "Unreconciled 2015 change")
    _, old = paper("59235692")
    _, newer = paper("59243063")
    require(old["value"] == newer["value"] and old["stamp"] < newer["stamp"] ==
            topics["holdings_and_litigation"][0]["stamp"], "Changed 2010 correction evidence")
    path, _ = paper("1204079547")
    comparative, = {r[3] for r in readings[path]["common"] if r[1] == "statement_pair" and r[3]}
    offering, = topics["offering_reviewed_unaudited"]
    require(len({comparative, offering["signed"][0][1], scan["result"]["value"]}) == 3
            and papers[path]["stamp"] > offering["stamp"] and papers[path]["label"] == "cancelled",
            "Inconsistent offering comparison")
    return dict(changed_pair=True, unchanged_pair=True, competing_offering_figures=3,
                scan_lead=scan["result"]["readable"], scan_views=scan["result"]["full"])


def inspect(base):
    columns = load(base / FOLDER / "columns", COLUMNS)
    cases = load(base / FOLDER / "evidence", PERIODIC)["records"]
    titles = json.loads((base / DOCS / "sources.json").read_bytes())
    require(pin(titles) == COMBINED, "Changed public paths")
    readings = combine(base, titles, PROOFS)
    notes, scan = collect(base)
    topics = linked(notes, readings, scan)
    papers = columns["papers"]
    separate = []
    for row, case in zip(columns["records"], cases, strict=True):
        require([row["issuer"], row["cutoff"]] == case[:2], "Different dates or issuers")
        for key, term in row["roles"].items():
            if term["exact"]["status"] == "missing":
                separate.append(notice_for(row, term, notes, scan, case[-1][key][2], papers))
    require(len(separate) == len({(r["issuer"], r["cutoff"]) for r in separate}) == 14
            and len({(r["issuer"], r["period"], r["stamp"]) for r in separate}) == 8, "Changed exception counts")
    checks = dict(links=Counter(r["category"] for r in separate), signed=sum(r["same"] for r in separate),
                  other_complete=sum(r["same"] and r["other_roles"] for r in separate),
                  earlier=Counter(x for r in separate for x in r["earlier"]),
                  roles=Counter(r["role"] for r in separate), scale=scaled(notes, cases, papers),
                  controls=controls(readings, scan, papers, topics))
    return dict(records=separate, checks=checks, sources=[COLUMNS, PERIODIC, ARCHIVES, SCAN], **LOCKS)


PROOF = "f2c4d2073193c5617bae85227d929a022c62bc95c94dacc8e897c4709ec85553"


def report(base, *, save=False):
    packet = inspect(base)
    require(pin(packet) == PROOF, "Changed secondary verification")
    if save:
        require(persist(base / FOLDER / "context", packet) == PROOF, "Changed contextual links")
    return dict(proof=PROOF, checks=packet["checks"], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
