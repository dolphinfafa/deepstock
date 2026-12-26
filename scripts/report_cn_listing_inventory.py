"""Check dated filing inventories and enumerate issuer notices for all development suspension intervals."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import unicodedata

from deepstock.data.store import write_json
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_listing_directory import EVENT, FOLDER, intervals, inventory, schedule
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_inventory import retained
from scripts.report_cn_statement_evidence import require

DIRECTORY = "9767e0701e952c0837b1736dcee1c4b58c73c2ad4ba5436d3e0086fd38eb1008"
VERSIONS = "d74c842f0bb1ffaa2ed52862d5e4ecf9d0113b5a6ead60ea576744c7aaa65a6c"
LOOKUP = "9be5bb2f4250fddc126e89daef54829998408c7f361a012c5028bdb78c7178bd"
NOTICE = re.compile(r"\u6682\u505c\u4e0a\u5e02|\u6062\u590d\u4e0a\u5e02|\u7ec8\u6b62\u4e0a\u5e02|\u9000\u5e02\u6574\u7406|\u6458\u724c|\u64a4\u9500\u4e0a\u5e02|\u91cd\u65b0\u4e0a\u5e02|\u6682\u505c\u80a1\u7968\u4e0a\u5e02|\u7ec8\u6b62\u80a1\u7968\u4e0a\u5e02|\u80a1\u7968\u505c\u724c\u516c\u544a"
                    r"|\u80a1\u7968\u4e0a\u5e02\u4ea4\u6613|\u6682\u505c\u516c\u53f8\u80a1\u7968\u4e0a\u5e02|\u7ec8\u6b62\u516c\u53f8\u80a1\u7968\u4e0a\u5e02|\u4e0a\u5e02\u5730\u4f4d|\u4e2d\u6b62\u4e0a\u5e02|\u505c\u6b62\u4e0a\u5e02|\u9000\u5e02\u5b89\u6392|\u7ec8\u6b62\u80a1\u7968\u4ea4\u6613")
THIRD = re.compile(r"\u6838\u67e5|\u4e13\u9879\u610f\u89c1|\u6cd5\u5f8b\u610f\u89c1|\u4fdd\u8350\u4e66|\u8d22\u52a1\u987e\u95ee|\u72ec\u7acb\u8463\u4e8b|\u8463\u4e8b\u4f1a.*\u610f\u89c1|\u76d1\u4e8b\u4f1a|\u63a8\u8350.*\u62a5\u544a")
OTHER = re.compile(r"\u8463\u4e8b\u4f1a\u516c\u544a$|\u505c\u724c\u516c\u544a$|\u63d0\u793a\u6027\u516c\u544a$|\u66f4\u6b63\u516c\u544a$|\u98ce\u9669\u63d0\u793a\u516c\u544a$|\u9000\u5e02\u98ce\u9669\u8b66\u793a|\u6062\u590d\u4ea4\u6613|\u590d\u724c\u516c\u544a$|\u91cd\u5927\u4e8b\u9879\u516c\u544a$")
HTML = re.compile(r"finalpage/(20(?:0[5-9]|1\d|20)-\d\d-\d\d)/(\d+)\.html")
REUSED = "5d4d04864e19a67a3388af6fb2029f0c20532a7472a39b1230e8f56075c4f495"
NEW = "6cdc53c656a0af34e3052e562b6acec545f3e99a20cb3e4f7916341e9411becc"
HTML_FILES = "1f7d5741b7d9919f307b8f92faa7a543daf296d83dd5c9f5a0f10ce00d7bab96"


def classify(title):
    value = "".join(unicodedata.normalize("NFKC", title).split())
    if THIRD.search(value):
        return "third"
    if NOTICE.search(value):
        return "notice"
    if OTHER.search(value):
        return "context"
    return "unrelated"


def sources(base):
    return [*retained(base), *[base / name for name in (
        "cn-former-reports-20261226", "cn-halt-evidence-20261226", "cn-halt-special-20261226",
        "cn-issue-evidence-20261226/listings", "cn-issue-evidence-20261226/listings/additional",
        "cn-session-evidence-20261226/name-windows")]]


def form(row):
    _, path, _, _, _, _, day, state = row
    if state == "dated" and EVENT.fullmatch(path):
        return "pdf"
    hit = HTML.fullmatch(path)
    if hit and hit[1] == date.fromisoformat(day).isoformat():
        return "html"
    return "other"


def identify(files, periods):
    """Choose the full title class, retaining secondary material and lack of coverage explicitly."""
    ordered = {}
    for i, (_, start, stop, _) in enumerate(periods):
        for role in ("start", "stop", "warm"):
            key = str(i) + "/" + role
            if key not in files:
                continue
            ordered[key] = {}
            for row in files[key]:
                code, path, title, _, size, _, day, state = row
                require(code == periods[i][0][:6] and path not in ordered[key], "Wrong or repeated notice")
                kind, label = form(row), classify(title)
                direction = "warm" if role == "warm" else "before" if day < (start if role == "start" else stop) else (
                    "on" if day == (start if role == "start" else stop) else "after")
                ordered[key][path] = [label, kind, direction, code, day, size, title]
    require(ordered.keys() == files.keys() and len(ordered) == len(schedule(periods)), "Changed notice history")
    return ordered


def registers(group):
    """Freeze the exact paths without inferring contents from the notice title."""
    selected = {"pdf": {}, "html": {}}
    for lines in group.values():
        for path, (label, form_name, _, code, day, size, _) in lines.items():
            if label != "notice" or form_name == "other":
                continue
            desc = [code, day, size]
            require(0 <= size <= 32768 and selected[form_name].setdefault(path, desc) == desc,
                    "Conflicting or oversized announcement")
    return selected


def claims(base, selected):
    roots = sources(base)
    previous, files, additional = {}, {}, {}
    for name, desc in sorted(selected["pdf"].items()):
        result = resolve(name, roots) if desc[1] >= "20100101" else None
        if result:
            previous[name] = desc
            files[name] = result[1]
        else:
            additional[name] = desc
    return previous, files, additional, selected["html"]


def catalogue(base):
    data, result = inventory(base)
    require(result["records"] == DIRECTORY and result["versions"] == VERSIONS and result["lookup"] == LOOKUP,
            "Directory receipts differ")
    entries = identify(data, intervals())
    return entries, claims(base, registers(entries))


def report(base=DEFAULT.parent, save=False):
    files, (previous, versions, fresh, html) = catalogue(base)
    require(pin(previous) == REUSED and pin(fresh) == NEW and pin(html) == HTML_FILES, "Changed title selection")
    groups = Counter()
    missing = Counter()
    for key, entries in files.items():
        _, role = key.split("/")
        if not any(r[0] == "notice" and r[1] == "pdf" for r in entries.values()):
            missing[role] += 1
        for label, form_name, *_ in entries.values():
            groups[label + "/" + form_name] += 1
    if save:
        for stem, values in (("retained", previous), ("additional", fresh), ("html", html)):
            target = base / FOLDER / (stem + ".json")
            if not target.is_file():
                write_json(target, values)
            require(json.loads(target.read_bytes()) == values, "Changed path inventory on disk")
    return dict(queries=len(files), labels=groups, metadata=pin(files), previous=len(previous), sources=pin(versions),
                fresh=len(fresh), html=len(html), size=sum(row[-1] for row in fresh.values()), missing=dict(missing),
                strategy_input_approved=False, returns_examined=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
