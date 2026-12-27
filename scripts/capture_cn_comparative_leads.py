"""Collect and verify the complete unrestricted C1 lead register. Offline unless explicitly requested."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import shutil

from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import FOLDER, fixed_ledger
from scripts.capture_cn_comparative_supplement import EXTRA
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_gaps import LOCKS, REGISTER, ROOT, load, pin, require
from scripts.cn_public_reports import resolve
from scripts.report_cn_comparative_unfiltered import SECTION, measure
from scripts.report_cn_interim_comparisons import SECURITY


DIRECTORY = "ac5a40f761c45febe7c4fa525a6af49c68d80262dffd03760ee2e3e74f734e8c"
ALL = "3f028f527d255bddf12011a9974d02f9ff9dd9b08d5928906f0ca15c9ffba555"
AREAS = {
    "server": (43, 102072, "69f5dc825b463792f75d662cebdc9db7177f14181367c5a3b622eaf2018b5c72"),
    "previous": (5, 20894, "83630698e91694731c893f257f2efe0d3f2cc0b7a2220e3c63fd945228800f7e"),
    "additional": (180, 869373, "30e121d083dc5ad2873b6528edbcd9db699f2e271517d2d961f48ac23d8a67c7"),
}
OLD = {
    "server": "1425cf750259b7faefec29df01b190cd364f603c05f4e3323140a3f5b59e93db",
    "previous": "7aae5dc047ba8a41453f649fb757ed566c71d32a625e6d3264e20b8e59eafb6e",
}
PREVIOUS = {
    "finalpage/2017-01-16/1203017865.PDF",
    "finalpage/2017-01-16/1203017866.PDF",
    "finalpage/2017-01-16/1203017880.PDF",
    "finalpage/2020-09-16/1208444764.PDF",
    "finalpage/2020-09-16/1208444767.PDF",
}
SERVER = ("cn-issuer-evidence-20261225", "cn-doc-evidence-20261226", "cn-issue-evidence-20261226/listings")
LABELS = {"correction", "report_revised", "statement", "offering"}
FOLDER_NAME = "dated-leads"
MIB = 2**20
BUDGET = 1536 * MIB
LIMIT = 112 * MIB


def site(base, group):
    require(group in AREAS, "Unknown source")
    locations = {"server": [base / f for f in SERVER], "previous": [base / FOLDER],
                 "additional": [base / ROOT / FOLDER_NAME]}
    return locations[group]


def validate(path, row):
    code, day, size, label, proof, uses = row
    require(SECURITY.fullmatch(path) and re.fullmatch("[0-9]{6}", code)
            and date.fromisoformat(path[10:20]).strftime("%Y%m%d") == day and "20100101" <= day <= "20201231"
            and type(size) is int and 0 < size <= 82844 and label in LABELS
            and re.fullmatch("[0-9a-f]{64}", proof), "Wrong date, path or metadata")
    require(uses and len({i for i, _, _ in uses}) == len(uses)
            and all(type(i) is int and 0 <= i < 427 and "20100101" <= period < day
                    and re.fullmatch(r"20[12][0-9](0331|0630|0930|1231)", period)
                    and role in {"current", "annual", "interim", "comparison"} for i, period, role in uses),
            "Changed cohort or dates")


def check(group, entries):
    require(group in AREAS, "Unknown path manifest")
    for path, row in entries.items():
        validate(path, row)
    count, total, key = AREAS[group]
    require(len(entries) == len({Path(p).name.lower() for p in entries}) == count
            and sum(r[2] for r in entries.values()) == total and pin(entries) == key, "Changed path manifest")
    return entries


def freeze(root, group, rows):
    check(group, rows)
    target = root / (group + ".json")
    if not target.exists():
        write_json(target, rows)
    require(json.loads(target.read_bytes()) == rows, "Earlier path manifest differs")


def manifests(base):
    frozen = load(base / ROOT / SECTION / "review", DIRECTORY)
    issues = load(base / ROOT / "missing", REGISTER)["records"]
    require(frozen == measure(base) and len(issues) == 427, "Directory did not replay")
    data, tags = {}, Counter()
    for item in frozen["records"]:
        for path, (size, proof, labels) in item["entries"].items():
            require(len(set(labels.values())) == 1, "Different label across seasons")
            label = next(iter(labels.values()))
            tags[label] += 1
            if label not in LABELS:
                continue
            uses = [[i, issues[i]["period"], issues[i]["role"]] for i in item["uses"]]
            require(path not in data and all(issues[j]["reported"] == item["day"] and t in labels
                                             for j, t, k in uses), "Lost, repeated or moved disclosure")
            data[path] = [item["code"], item["day"], size, label, proof, uses]
    require(sum(tags.values()) == 967 and tags == frozen["totals"]["per_entry"] and pin(data) == ALL
            and PREVIOUS <= data.keys() and len({Path(p).name.lower() for p in data}) == len(data) == 228,
            "Changed directory or retrospective classification")
    parts = {k: {} for k in AREAS}
    for path, row in sorted(data.items()):
        existing = resolve(path, site(base, "server"))
        require(not existing or path not in PREVIOUS, "Overlapping archives")
        group = "server" if existing else "previous" if path in PREVIOUS else "additional"
        parts[group][path] = row
    for name, rows in parts.items():
        check(name, rows)
    return parts


def allowance(rows, present):
    check("additional", rows)
    require(present.keys() <= rows.keys(), "Unexpected path")
    return BUDGET


def ledger(base, group, *, fetch=False, progress=False):
    root = base / ROOT / FOLDER_NAME
    require(group in AREAS and (not fetch or group == "additional"), "Do not request retained reports")
    rows = check(group, json.loads((root / (group + ".json")).read_bytes()))
    places = {g: site(base, g) for g in AREAS}
    if group != "additional":
        return fixed_ledger(root, group, rows, places, OLD, allowance, LIMIT)
    if not fetch:
        return fixed_ledger(root, group, rows, places, OLD, allowance, LIMIT, progress=progress)
    with _command_lock(base / ROOT, "public") as acquired:
        require(acquired and not any((d / "refused.json").exists() for d in
                (root, base / ROOT, base / ROOT / "large", base / ROOT / EXTRA)), "Active or refused public request")
        require(shutil.disk_usage(base).free > 24 * 2**30 + BUDGET, "Retain public and working capacity")
        local = [d.parent for d in base.glob("cn-*/**/pdf") if d.parent != root]
        present = {Path(p).name.lower() for p in rows}
        require(not any(f.name.lower() in present for d in local for f in (d / "pdf").glob("*.pdf")),
                "Retained document would be downloaded again")
        ledger(base, "previous")
        return fixed_ledger(root, group, rows, places, OLD, allowance, LIMIT, fetch=True, progress=progress)


def report(base, group, *, fetch=False, progress=False, prepare=False):
    require(not prepare or (group == "server" and not fetch), "Manifest reconstruction is offline on the server")
    if prepare:
        for part, data in manifests(base).items():
            freeze(base / ROOT / FOLDER_NAME, part, data)
    receipts = ledger(base, group, fetch=fetch, progress=progress)
    return dict(proof=pin(receipts), group=group, documents=len(receipts), manifest=AREAS[group][2],
                total_bytes=sum(v[2] for v in receipts.values()), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=sorted(AREAS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--prepare", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
