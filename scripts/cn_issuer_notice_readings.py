"""Verify complete issuer headings and labelled name changes in the 38 archived announcements."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.cn_prior_text import VERSIONS, extract
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_issuer_notice_files import (
    CONFIRMED, DEFAULT, LEDGER, ROOT, SAFETY, SELECTION, load, persist, pin, require, resolve, size,
)
from scripts.report_cn_layout_review import LEGAL, NON_NAME

READINGS = "f3b5d7e87dd83b32e2d185888b4b647ca7f902b577955468c74b9b03b5c60b74"
LABEL = re.compile(r"(?:\u8bc1\u5238|\u80a1\u7968|A\u80a1)(?:\u4ea4\u6613)?\u4ee3\u7801[:\uff1a]?([0-9]{6})(?![0-9])")
DATE = r"(20[01]\d|2020)\u5e74(\d{1,2})\u6708(\d{1,2})\u65e5"
NEW = re.compile(r"(?:\u53d8\u66f4\u540e\u7684?\u516c\u53f8(?:\u4e2d\u6587)?\u540d\u79f0(?:\u4e3a)?|\u516c\u53f8(?:\u4e2d\u6587)?\u540d\u79f0(?:\u6b63\u5f0f)?\u53d8\u66f4\u4e3a|"
                 r"\u516c\u53f8(?:\u4e2d\u6587)?\u540d\u79f0\u7531\u201c[^\u201c\u201d]{2,50}\u80a1\u4efd\u6709\u9650\u516c\u53f8\u201d\u53d8\u66f4\u4e3a|\u4e2d\u6587\u540d\u79f0\u7531\u201c[^\u201c\u201d]{2,50}\u80a1\u4efd\u6709\u9650\u516c\u53f8\u201d\u53d8\u66f4\u4e3a)"
                 r"[:\u201c]*([\u4e00-\u9fffA-Za-z0-9()\u00b7&-]{2,39}\u80a1\u4efd\u6709\u9650\u516c\u53f8)(?=[\u201d\u3002\uff0c,\uff1b;\u3001]|[0-9][\u3001.])")
COMPLETE = re.compile("\u5df2\u5b8c\u6210|\u8425\u4e1a\u6267\u7167|\u5b8c\u6210.{0,12}\u53d8\u66f4\u767b\u8bb0|\u53d8\u66f4\u767b\u8bb0.{0,8}\u5b8c\u6210|\u5de5\u5546.{0,16}\u6838\u51c6")
ORIGINAL = re.compile(r"\u540d\u79f0\u548c\u7b80\u79f0\u751f\u6548\u65e5\u671f\u4e3a:" + DATE)
CORRECT = re.compile(r"\u66f4\u6b63\u4e3a\u201c(?:[1-9][\u3001.])?\u540d\u79f0\u548c\u7b80\u79f0\u751f\u6548\u65e5\u671f\u4e3a:" + DATE)
TAKES = re.compile(r"(?:\u8bc1\u5238\u7b80\u79f0(?:\u81ea|\u542f\u7528\u65f6\u95f4:|\u53d8\u66f4(?:\u65e5\u671f|\u65f6\u95f4|\u751f\u6548\u65e5\u671f)?(?:\u4e3a)?:)|"
                   r"\u81ea)(?:" + DATE + r")(?:\u8d77.{0,20}?(?:\u516c\u53f8\u8bc1\u5238\u7b80\u79f0|\u516c\u53f8\u80a1\u7968\u7b80\u79f0|\u53d1\u751f\u53d8\u66f4|\u53d8\u66f4\u4e3a)|(?=[\u4e8c\u4e09\u56db\u4e001234\u3001\uff0c\u3002]))")


def legal(name):
    return bool(name and LEGAL.fullmatch(name) and not NON_NAME.search(name)
                and not name[0].isdigit() and "\u80a1\u4efd\u6709\u9650\u516c\u53f8" not in name[:-6])


def exact_days(pattern, text):
    return sorted({date(*map(int, values)).strftime("%Y%m%d") for values in pattern.findall(text)})


def inspect(pages, code):
    """Only the first page can supply a primary heading. Keep a separate body-change comparison."""
    lines = [norm(t) for t in pages[0].splitlines() if norm(t)] if pages else []
    fields = [[j, value, pin(s)] for j, s in enumerate(lines) for value in LABEL.findall(s)]
    names = [[j, pin(s)] for j, s in enumerate(lines[:6]) if legal(s)]
    heading = names[0][1] if len(names) == 1 else None
    valid = bool(fields) and {f[1] for f in fields} == {code}
    text = "".join(norm(p) for p in pages)
    before = exact_days(ORIGINAL, text)
    after = exact_days(CORRECT, text)
    changes = sorted({pin(s) for s in NEW.findall(text) if legal(s)})
    return dict(pages=len(pages), lines=pin(lines), printed=valid, fields=fields, headings=names, legal=heading,
                changes=changes, completion=bool(COMPLETE.search(text)), licence="\u8425\u4e1a\u6267\u7167" in text,
                before=before, after=after,
                dates=exact_days(TAKES, text), text=pin(text))


def reconcile(views, code, issues):
    a, b = [views[v] for v in ("pdfium", "pypdf")]
    ok = not any(issues.values()) and 0 < a["pages"] == b["pages"] <= 10
    foreign = any(x[1] != code for v in (a, b) for x in v["fields"])
    printed = ok and not foreign and a["printed"] and b["printed"]
    name = a["legal"] if printed and a["legal"] == b["legal"] else None
    direct = a["changes"] == b["changes"] and len(a["changes"]) == 1
    revised = a["changes"][0] if printed and direct else None
    common = {k: a[k] for k in ("dates", "before", "after") if printed and a[k] == b[k]}
    return dict(complete=ok, conflicting=foreign, printed=printed, name=name, declared=revised,
                registration=bool(revised and a["completion"] and b["completion"]),
                licence=bool(revised and a["licence"] and b["licence"]), agreed=common)


def texts(base):
    root = base / ROOT
    files = load(root / "scope", SELECTION)["files"]
    ledger = load(root / "files", CONFIRMED)["ledger"]
    require(pin(ledger) == LEDGER and files.keys() == ledger.keys() and size(ledger) == 5143678,
            "Unknown announcement inventory")
    results = {}
    for path, meta in sorted(files.items()):
        file, sha = resolve(path, [root])
        require(ledger[path][0] == sha, "Changed original announcement")
        original = extract(file, limit=10)
        require(original["readers"] == VERSIONS and digest(file) == sha, "Changed primary or reader")
        views = {tag: inspect(pages, meta["code"]) for tag, pages in original["pages"].items()}
        outcome = reconcile(views, meta["code"], original["issues"])
        results[path] = dict(source=sha, original=pin(original), fields=views, complete=outcome)
    return dict(host="quantitative", source=CONFIRMED, selection=SELECTION, results=results, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = texts(base)
    require(pin(packet) == READINGS, "Changed headings or registration evidence")
    if save:
        persist(base / ROOT / "readings", packet)
    findings = [v["complete"] for v in packet["results"].values()]
    return dict(proof=pin(packet), checked=len(findings),
                counts={k: sum(bool(v[k]) for v in findings)
                        for k in ("complete", "conflicting", "printed", "name", "declared", "registration", "licence")},
                **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
