"""Repeat the two remaining original annual checks on precise-yuan currency corrections."""
from __future__ import annotations

import argparse
from itertools import accumulate
import json
from pathlib import Path
import re

from deepstock.data.store import DataQualityError
from scripts.audit_cn_statement_timeline import persist
from scripts.cn_statement_units import READERS, check, glyphs, locate, open_table
from scripts.cn_unshared_income import make_lines, positions
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_income_objections import (
    OWNER, QUARTERS, bounds, compare, coordinate, digest, load_text, monetary, native_totals, population, quarterly, resolve,
)
from scripts.report_cn_statement_units import (
    DEFAULT, LOCKS, POSITIONS, ROOT, SECTION, UNIT, load, locations, physical, pin, require, scope_rows, verify, describe,
)


PROOF = "992956d55d091c887e52fbe737d1e166885f71f005593f6f348fce8c274008a5"
REQUESTS = {
    "finalpage/2017-04-29/1203427127.PDF": ("20161231", 97),
    "finalpage/2020-03-31/1207429802.PDF": ("20191231", 138),
}


def observed(points, period, expected):
    result = check(points, period, "currency")
    require(result == expected and result["result"] == "exact" and result["step_fen"] == 1,
            "Changed fiscal precision")
    view = open_table(points, period, READERS[0])
    rows = locate(view["rows"])
    owner = glyphs(rows[1]["line"], 2)["values"]
    require([amount(v) for v in owner] == result["printed"], "Wrong owner row")
    return owner[0]


def panel(rows, page, wrapped):
    starts = [i for i, r in enumerate(rows) if "\u7b2c\u4e00\u5b63\u5ea6" in r["text"] and "\u7b2c\u56db\u5b63\u5ea6" in r["text"]]
    require(len(starts) == 1 and starts[0] >= 2, "No unique four-quarter header")
    at = starts[0]
    end = at + (8 if wrapped else 6)
    require(len(rows) >= end and all(r["page"] == page for r in rows[at-2:end])
            and re.fullmatch(r"[\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u53410-9\u3001.()]+\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6307\u6807", rows[at-2]["text"])
            and rows[at-1]["text"] == "\u5355\u4f4d:\u5143", "Different simple caption")
    headings = bounds([rows[at]], QUARTERS)
    require(headings, "Different quarter order")
    ordinary = rows[at + (3 if wrapped else 2)]
    adjusted = rows[at + (6 if wrapped else 4)]
    label_rows = [at+2, at+4, at+5, at+7] if wrapped else [at+3, at+5]
    if wrapped:
        require(rows[at+2]["text"] + rows[at+4]["text"] == OWNER, "Changed ordinary label")
    require("".join(rows[k]["text"] for k in label_rows[-2:]) == "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6",
            "Changed adjusted label")
    left = max(x for k in label_rows for x, t in rows[k]["runs"])
    return dict(positions=headings, left=left), rows[at+1], ordinary, adjusted


def simple(points, page, wrapped):
    require(sorted(points) == [page-1, page], "Different quarter page")
    a, b = [panel(make_lines(points, reader), page, wrapped) for reader in READERS]
    labels = ("\u8425\u4e1a\u6536\u5165", "" if wrapped else OWNER, "")
    rows = [monetary(x, y, h) for x, y, h in zip(a[1:], b[1:], labels, strict=True)]
    require(all(positions(view[0], rows) for view in (a, b)), "Crossed quarter or label")
    values = rows[1]["amounts"]
    return dict(page=page, grid=pin(points), evidence=[pin(a), pin(b)],
                values=[amount(v) for v in (*values, *accumulate(values))])


def evaluate(path, data, rec, stores, positions, readings, cache, folder):
    period, line = REQUESTS[path]
    require(rec["period"] == period and pin(data) == rec["original"] and rec["complete"]
            and readings[path]["page"] == line, "Different annual statement")
    points = physical(path, rec, stores, folder)
    require(describe(rec, points) == positions[path], "Different column locations")
    yearly = observed(points, period, readings[path])
    raw = load_text(path, data, cache, stores, rec["legacy"])
    original = native_totals(data, raw, yearly)
    target, = {v[0] for e in READERS for v in data[e]["quarters"]}
    require(1 < target <= 24, "Quarter report location")
    file, sha = resolve(path, stores)
    require(sha == digest(file) == rec["source"], "Different source")
    pages = {n: coordinate(file, sha, n, folder, legacy=rec["legacy"]) for n in [target-1, target]}
    require(digest(file) == sha, "Changed quarter source")
    try:
        candidate = quarterly(pages, period, target)
    except DataQualityError as error:
        issue = str(error)
        candidate = None
    else:
        issue = ""
    material = compare(candidate, data, yearly, original) if candidate else None
    due = simple(pages, target, period == "20191231")
    audit = compare(due, data, yearly, original)
    return dict(supplement=audit, position=pin(points), annual=line, sum_page=target, original=original, grid=pin(pages),
                result=material, issue=issue)


def report(base, folder, cache, *, save=False):
    packet = load(base / ROOT / UNIT, PROOF)
    verify(base, "quantitative", packet)
    findings = {}
    for scope in ("previous", "additional"):
        key, proof, count, _ = POSITIONS[scope]
        sources = dict(scope_rows(base, scope, key))
        require(len(sources) == count, "Different position set")
        paths = sources.keys() & REQUESTS.keys()
        if not paths:
            continue
        inventory = load(base / ROOT / SECTION, proof)["records"]
        stores = locations(base, scope)
        originals = population(base, scope)[1]
        for p in sorted(paths):
            require(p not in findings, "Duplicates across scopes")
            findings[p] = evaluate(p, originals[p], sources[p], stores, inventory, packet["records"], cache, folder)
    require(findings.keys() == REQUESTS.keys(), "Missing annual records")
    data = dict(positions=PROOF, records=findings, provider_values_used=False, **LOCKS)
    earlier = {p: {k: x for k, x in r.items() if k != "supplement"} for p, r in findings.items()}
    require(pin(dict(data, records=earlier)) == "d473a0a22039f3a138ed3f447031fac60164cb0491fde7d17e8e102983954930"
            and not any(r["result"] for r in findings.values()), "Different original heading or currency objection")
    proof = pin(data)
    if save:
        require(persist(base / ROOT / "annual-unit-objections", data) == proof
                and load(base / ROOT / "annual-unit-objections", proof) == data, "Changed quarterly evidence")
    return dict(proof=proof, checks=[{k: v for k, v in r.items() if k not in ("result", "supplement")} |
                {"positions_match": bool(r["result"]), "further_match": bool(r["supplement"])} for r in findings.values()], provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
