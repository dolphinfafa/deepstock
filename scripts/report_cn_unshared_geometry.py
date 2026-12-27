"""Reopen the fixed statement intervals in the missing-field register on their original PDF host."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_flow import coordinate
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_unshared_pages import (
    DEFAULT, LOCKS, READERS, ROOT, SOURCES, UNSHARED, load, locations, pin, population, require, resolve,
)


SECTION = "unshared-geometry"


def scheduled(record):
    if not record["complete"]:
        require("pages" not in record, "Incomplete report cannot supply a statement page")
        return []
    shared = record["shared"]
    intervals = [[a, b] for a in shared["group"] for b in shared["parent"] if a <= b <= a + 3]
    pp = sorted({n for a, b in intervals for n in range(a, b + 1)})
    require(intervals == shared["intervals"] and pp == record["pages"]
            and all(0 < n <= record["length"] for n in pp), "Different heading or holder page")
    return pp


def scope_rows(base, scope, selection):
    require(DIGEST.fullmatch(selection) and scope in SOURCES, "Unknown source register")
    packet, targets = population(base, scope)
    group = load(base / ROOT / UNSHARED, selection)
    rows = group["records"]
    require(group["scope"] == scope and group["sources"] == SOURCES[scope] and not group["provider_values_used"]
            and not group["input_changes"] and targets.keys() == rows.keys()
            and len({r["source"] for r in rows.values()}) == len(rows), "Changed source scope")
    out = []
    for path in sorted(rows):
        original, record = targets[path], rows[path]
        require(record["original"] == pin(original) and record["source"] == packet["ledger"][path][0]
                and record["complete"] == original["complete"] and record["report"] == original["proof"]
                and record["length"] == original["pages"] and record["period"] == original["period"]
                and record["legacy"] == (packet["secondary"].get(path, {}).get("outcome") == "expanded"),
                "Wrong original or changed text")
        if scheduled(record):
            out.append((path, record))
    return out


def physical(path, record, stores, folder, *, refresh=False):
    file, sha = resolve(path, stores)
    require(digest(file) == sha == record["source"], "Changed source before opening")
    found = {}
    for n in scheduled(record):
        points = coordinate(file, sha, n, folder, refresh=refresh, legacy=record["legacy"])
        require(set(points) == set(READERS), "Missing reader")
        found[n] = points
    require(sha == digest(file), "Original changed while reading")
    return found


def describe(record, checked):
    require(list(checked) == scheduled(record), "Lost physical page")
    return dict(record=pin(record), data=[[n, pin(page), [len(page[k]) for k in READERS]]
                                         for n, page in checked.items()])


def report(base, scope, selection, folder, *, part=0, parts=1, refresh=False, save=False, progress=False):
    require(type(parts) is int and 1 <= parts <= 4 and type(part) is int and 0 <= part < parts
            and (not save or parts == 1), "Only a complete interval set can be saved")
    selected = scope_rows(base, scope, selection)
    stores = locations(base, scope)
    rows, count = {}, 0
    subset = selected[part::parts]
    for i, (path, record) in enumerate(subset, 1):
        checked = physical(path, record, stores, folder, refresh=refresh)
        rows[path] = describe(record, checked)
        count += len(checked)
        if progress and (i == 1 or not i % 50 or i == len(subset)):
            print(json.dumps(dict(scope=scope, part=part, files=i, total=len(subset), pages=count)), flush=True)
    packet = dict(records=rows, selection=selection, scope=scope, part=part, parts=parts,
                  provider_values_used=False, **LOCKS)
    key = pin(packet)
    top = base / ROOT / SECTION
    if save:
        require(persist(top, packet) == key and load(top, key) == packet, "Changed positions")
    sizes = Counter(sum(bool(v) for v in lengths) for r in rows.values() for n, proof, lengths in r["data"])
    return dict(proof=key, selection=selection, scope=scope, part=part, parts=parts, files=len(rows), pages=count,
                readers=sizes, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(SOURCES))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--selection", required=True)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--part", type=int, default=0)
    cli.add_argument("--parts", type=int, default=1)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
