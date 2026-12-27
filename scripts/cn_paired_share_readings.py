"""Verify each public share document and build a private two-reader page index."""
from __future__ import annotations

import argparse
from collections import Counter
import gc
import json
from pathlib import Path
import re
import shutil

from scripts.capture_cn_advanced_documents import observation
from scripts.cn_paired_share_files import (
    COMPLETE, DEFAULT, PLAN, PRIOR, PUBLICATIONS, RESERVE, ROOT, SAFETY, inspect, load, persist,
    pin, requests, require, resolve,
)
from scripts.cn_prior_text import VERSIONS, cached
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_sign_readings import stores


WORDS = {
    "restricted": r"\u6709\u9650\u552e(?:\u6761\u4ef6)?(?:\u7684)?(?:\u6d41\u901a)?(?:\u80a1\u4efd?|A\u80a1)|(?<!\u65e0)\u9650\u552e\u6d41\u901a\u80a1|(?<!\u65e0)\u9650\u552e\u6761\u4ef6\u7684?\u80a1\u4efd?|(?<!\u65e0)\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1",
    "unrestricted": r"\u65e0\u9650\u552e(?:\u6761\u4ef6)?(?:\u7684)?(?:\u4eba\u6c11\u5e01)?(?:\u666e\u901a)?(?:\u6d41\u901a)?(?:\u80a1\u4efd?|A\u80a1)|\u975e\u9650\u552e\u6d41\u901a\u80a1",
    "local": r"\u4eba\u6c11\u5e01\u666e\u901a\u80a1|\u6d41\u901aA\u80a1|\u6d41\u901a\u7684A\u80a1|A\u80a1\u666e\u901a\u80a1",
    "external": r"\u5883\u5916\u4e0a\u5e02(?:\u7684)?(?:\u5916\u8d44\u80a1|\u80a1\u4efd?)|H\u80a1|B\u80a1|\u5883\u5185\u4e0a\u5e02(?:\u7684)?\u5916\u8d44\u80a1",
    "total": r"\u80a1\u4efd\u603b[\u6570\u989d\u8ba1]|\u80a1\u4efd\u5408\u8ba1|\u80a1\u672c\u603b[\u6570\u989d\u8ba1]|\u603b\u80a1\u672c|\u80a1\u672c\u5408\u8ba1|\u603b\u80a1\u6570|\u603b\u80a1\u4efd",
    "structure": r"\u80a1(?:\u4efd|\u672c)(?:\u53d8\u52a8|\u53d8\u5316|\u7ed3\u6784)|\u80a1\u672c(?:\u53ca\u80a1\u4e1c|\u60c5\u51b5)|\u80a1\u4efd\u7c7b\u522b",
    "dated": r"(?:\u4e0a\u5e02|\u5f00\u59cb|\u6062\u590d)(?:\u6d41\u901a|\u4ea4\u6613)|\u4e0a\u5e02\u65e5\u671f|\u4e0a\u5e02\u65f6\u95f4|\u4e0a\u5e02\u65e5|\u80a1\u6743\u767b\u8bb0\u65e5|\u9664\u6743\u9664\u606f\u65e5|\u89e3\u9664\u9650\u552e\u65e5|\u89e3\u9501\u65e5|\u6ce8\u9500\u5b8c\u6210",
    "balance": r"(?:\u5b9e\u6536\u8d44\u672c.{0,6})?\u80a1\u672c(?:\)|\d|\u5355\u4f4d)|\u5b9e\u6536\u8d44\u672c\(?\u6216\u80a1\u672c|\u80a1\u672c\(?\u5b9e\u6536\u8d44\u672c",
}
ENGINES = ("pdfium", "pypdf")
PREVIOUS = ("texts", "annual", "comparative", "signs52", "advanced", "preceding", "other", "primary")
INDEX = {"server": "865e1572f2ba378e821e7a598f081921265b019a2e9b0d61c0b6e15bd1d380f2", "initial": "c1c82d82b4f7143b6b54c8635815c4f2fb85a224f3cb27f9866965c915abc7c1", "quantitative": "594268d0b42375ee01152f53aeaaa5548f4df3e0a3b09dc5f0ba85d7465c2255"}


def assignments(base, host):
    require(host in INDEX, "Unrecognized reading scope")
    docs = load(base / ROOT / "titles", PUBLICATIONS)
    plan = load(base / ROOT / "dispatch", PLAN)
    if host == "server":
        return plan["retained"]
    first = host == "initial"
    packet = load(base / ROOT / "pdfs", PRIOR if first else COMPLETE)
    require(packet == inspect(base, requests(base), first=first), "Changed public PDF ledger")
    retained = docs["retained"]
    selected = {**retained, **packet["ledger"]}
    require(len(selected) == (20 if first else 445) and not set(selected) & plan["retained"].keys()
            and (first or set(selected) | plan["retained"].keys() == docs["documents"].keys()),
            "Different original or additional files")
    return selected


def local(base, path, expected, roots, *, refresh=False):
    entry = resolve(path, roots)
    require(entry and observation(*entry) == expected, "Unexpected local file or receipt")
    file, version = entry
    folder = base / ROOT / "readings"
    area = base.parent / "takeover-20261224" / "filing-readers30"
    prior = [area / n for n in PREVIOUS]
    folder = next((d for d in prior if (d / (version + ".json.gz")).exists()), folder)
    if refresh or not (folder / (version + ".json.gz")).exists():
        require(shutil.disk_usage(base).free >= RESERVE, "Local PDF reading reserve low")
    return cached(file, version, folder, refresh=refresh)


def index(data):
    pages = data["pages"]
    require(data["readers"] == VERSIONS and set(pages) == set(ENGINES) == set(data["issues"]),
            "Unexpected native readers")
    lengths = [len(pages[engine]) for engine in ENGINES]
    clean = bool(min(lengths)) and lengths[0] == lengths[1] and not any(data["issues"].values())
    links = {}
    identical, blank = 0, 0
    for number in range(max(lengths)):
        left, right = [norm(pages[k][number]) if number < len(pages[k]) else "" for k in ENGINES]
        identical += int(bool(left) and left == right)
        blank += int(not (left and right))
        found = {k: [bool(re.search(pattern, t)) for t in (left, right)] for k, pattern in WORDS.items()}
        common = sorted(k for k, val in found.items() if all(val))
        extra = sorted(k for k, val in found.items() if any(val) and not all(val))
        if common or extra:
            links[str(number+1)] = dict(both=common, single=extra, equal=left == right)
    return dict(clean=clean, lengths=lengths, identical=identical, blank=blank, pages=links)


def audit(base, host, *, progress=False, refresh=False):
    records = assignments(base, host)
    roots = stores(base)
    reports = {}
    for n, (p, record) in enumerate(sorted(records.items()), 1):
        item, proof = local(base, p, record, roots, refresh=refresh)
        reports[p] = dict(text=proof, source=record[0], **index(item))
        if n % 10 == 0:
            gc.collect()
        if progress and (n % 20 == 0 or n == len(records)):
            print(n, sum(max(v["lengths"]) for v in reports.values()), flush=True)
    return dict(host=host, selection=PUBLICATIONS, ledger=pin(records), records=reports, **SAFETY)


def counts(data):
    entries = data["records"]
    return dict(files=len(entries), pages=sum(max(v["lengths"]) for v in entries.values()),
                identical=sum(v["identical"] for v in entries.values()), blank=sum(v["blank"] for v in entries.values()),
                complete=sum(v["clean"] for v in entries.values()),
                terms=Counter(k for v in entries.values() for k in {t for r in v["pages"].values() for t in r["both"]}))


def report(host, base=DEFAULT.parent, *, save=False, progress=False, refresh=False):
    packet = audit(base, host, progress=progress, refresh=refresh)
    require(pin(packet) == INDEX[host], "Changed page index")
    if save:
        persist(base / ROOT / "indices", packet)
    return dict(proof=pin(packet), counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(INDEX))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
