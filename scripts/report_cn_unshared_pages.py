"""Locate every missing shared field on its original host before inspecting statement geometry."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, ROOT, locations, manifest
from scripts.cn_comparative_fields import HELD_SOURCES, READERS, cells, expanded, open_register
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_scope import BOTH, NOT_INCOME, SOLO, TOTAL, load_text
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_interim_comparisons import norm


SOURCES = dict(HELD_SOURCES, additional=[
    "0f730b9d5d341274b73897cc0242519d1c47e1f71f22951562f2b743c2e8f1c3",
    "431108202eb731123eb7e36c62ea23d348eed671d334474a648c7ab4bfdbebc9"])
MATRIX = {"server": [7, 7, 15, 14], "previous": [11, 4, 28, 21], "large": [0, 1, 0, 1],
          "additional": [375, 389, 750, 438]}
UNSHARED = "unshared-pages"
PERIODS = ("0331", "0630", "0930", "1231")
KEYS = dict(group=BOTH, parent=TOTAL, standalone=SOLO, other=NOT_INCOME,
            broader=re.compile(r"\u5f52\u5c5e.{0,14}\u51c0\u5229\u6da6"), shareholder=re.compile(r"\u5f52\u5c5e.{0,15}\u80a1\u4e1c.{0,4}\u51c0\u5229\u6da6"),
            minority=re.compile(r"\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"), currency=re.compile(r"\u4eba\u6c11\u5e01|\u5e01\u79cd[:\uff1a]"),
            unit=re.compile(r"\u5355\u4f4d[:(](?:\u4eba\u6c11\u5e01)?[\u5343\u767e\u4e07\u5143]"), annual=re.compile(r"20[12]\d\u5e74?\u5e74\u5ea6"),
            interim=re.compile(r"20[12]\d\u5e741(?:\u67081\u65e5)?[-\u81f3\u5230](?:3|6|9)\u6708"),
            period=re.compile(r"\u5e74\u521d(?:\u81f3|\u5230)\u62a5\u544a\u671f(?:\u671f)?\u672b"))


def lookup(pages):
    markers, empty = {k: [] for k in KEYS}, []
    for j, raw in enumerate(pages, 1):
        page = norm(raw).replace("\u2014", "-").replace("\u2013", "-")
        if not page:
            empty.append(j)
        for k, expr in KEYS.items():
            if expr.search(page):
                markers[k].append(j)
    markers["early"] = [n for n in markers["shareholder"] if n <= 13]
    markers["empty"] = empty
    markers["intervals"] = [[a, b] for a in markers["group"] for b in markers["parent"] if a <= b <= a + 3]
    return markers


def common(first, second):
    require(first.keys() == second.keys(), "Missing statement locators")
    shared = {k: [p for p in v if p in second[k]] for k, v in first.items()}
    sections = shared["intervals"]
    pages = sorted({n for a, b in sections for n in range(a, b + 1)})
    return dict(shared=shared, pages=pages, one_reader=sorted(k for k in shared if first[k] != second[k]))


def missing(row):
    source = cells(row, include_layout=True)
    return len({t[3] for t in source}) != 1


def population(base, scope):
    archive, proof = SOURCES[scope]
    packet = open_register(base / ROOT / "readings", archive)
    rows = expanded(packet)
    titles = manifest(base, scope)
    require(packet["versions"] == VERSIONS and pin(packet["ledger"]) == proof
            and titles.keys() == rows.keys() == packet["ledger"].keys() and pin(titles) == packet["source"],
            "Changed report set")
    targets = {p: r for p, r in sorted(rows.items()) if missing(r)}
    counts = Counter(r["period"][4:] for r in targets.values())
    require([counts[k] for k in PERIODS] == MATRIX[scope] and sum(MATRIX[scope]) == len(targets),
            "Changed unsupported amount population")
    return packet, targets


def inspect(base, scope, cache, *, progress=False):
    packet, targets = population(base, scope)
    originals = locations(base, scope)
    records = {}
    for i, (path, row) in enumerate(targets.items(), 1):
        file, sha = resolve(path, originals)
        require(sha == row["source"] == packet["ledger"][path][0] == digest(file)
                and file.stat().st_size == packet["ledger"][path][2], "Original changed")
        legacy = packet["secondary"].get(path, {}).get("outcome") == "expanded"
        record = dict(original=pin(row), complete=row["complete"], period=row["period"], source=sha,
                      report=row["proof"], legacy=legacy, length=row["pages"])
        if row["complete"]:
            item = load_text(path, row, cache, originals, legacy)
            first, second = [lookup(item["pages"][k]) for k in READERS]
            record.update(common(first, second), locators=[pin(first), pin(second)])
        records[path] = record
        if progress and (i == 1 or not i % 100 or i == len(targets)):
            print(json.dumps(dict(inspected=i, total=len(targets))), flush=True)
    return dict(scope=scope, sources=SOURCES[scope], records=records, provider_values_used=False, **LOCKS)


def summary(records):
    rows = [r for r in records.values() if r["complete"]]
    return dict(targets=len(records), complete=len(rows), scheduled=sum(bool(r["pages"]) for r in rows),
                pages=sum(len(r["pages"]) for r in rows), spans=sum(len(r["shared"]["intervals"]) for r in rows),
                multiple=sum(len(r["shared"]["intervals"]) > 1 for r in rows),
                empty=sum(len(r["shared"]["empty"]) == r["length"] for r in rows),
                markers=Counter(k for r in rows for k, v in r["shared"].items() if v),
                separate=Counter(k for r in rows for k in r["one_reader"]))


def report(base, scope, cache, *, save=False, progress=False):
    packet = inspect(base, scope, cache, progress=progress)
    key = pin(packet)
    top = base / ROOT / UNSHARED
    if save:
        require(persist(top, packet) == key and load(top, key) == packet, "Changed inventory")
    return dict(proof=key, scope=scope, **summary(packet["records"]), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(SOURCES))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
