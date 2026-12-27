"""Recheck both native page-coordinate captures for every candidate share-table region."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_comparative_flow import axes, coordinate
from scripts.cn_paired_share_pages import (
    DEFAULT, ENGINES, INDEX, LOCATION, PUBLICATIONS, ROOT, SAFETY, assignments, load, persist, pin, require, stores,
)
from scripts.cn_paired_share_readings import resolve


GRID = {"server": "ff83d67bb99e8d27095c2eb1982c4cb36f1c97d2a03c2310475efe5a01242287", "quantitative": "f5dc09a5387d1426c37abfec352177fe87affb66c8d35f5d985e9c2e50779a03"}


def choose(events, length):
    """Include one page on either side of a candidate. Do not drop competing layouts."""
    require(type(length) is int and 1 <= length <= 600, "Unverified page count")
    keys = set(events["class_table"] + events["same_page"])
    for kind in ("movement", "begin_end"):
        for start, stop in events[kind]:
            require(1 <= start <= stop <= min(length, start+2), "Wrong table bounds")
            keys.update(range(start, stop+1))
    require(all(type(k) is int and 1 <= k <= length for k in keys), "Wrong physical page")
    return sorted({n for k in keys for n in range(max(k-1, 1), min(k+1, length)+1)})


def sources(base, host):
    require(host in GRID, "Wrong PDF host")
    docs = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    page_index = load(base / ROOT / "indices", INDEX[host])
    locations = load(base / ROOT / "locations", LOCATION[host])
    ledger = assignments(base, host)
    require(locations["host"] == page_index["host"] == host and locations["index"] == INDEX[host]
            and locations["records"].keys() == page_index["records"].keys() == ledger.keys()
            and pin(ledger) == page_index["ledger"], "Changed earlier page list")
    scopes = {}
    for path, meta in locations["records"].items():
        index = page_index["records"][path]
        require(meta["title"] == pin(docs[path]) and meta["file"] == ledger[path][0] == index["source"]
                and index["text"] == meta["text"] and index["clean"] == meta["clean"], "Different source page")
        if meta["clean"]:
            pp = choose(meta["events"], index["lengths"][0])
            if pp:
                scopes[path] = pp
    return ledger, locations["records"], scopes


def read(base, host, *, progress=False, refresh=False):
    ledger, items, scopes = sources(base, host)
    roots = stores(base)
    data = {}
    for i, (path, pages) in enumerate(sorted(scopes.items()), 1):
        entry = resolve(path, roots)
        require(entry and entry[1] == ledger[path][0], "Original receipt missing")
        file, version = entry
        record = {}
        for n in pages:
            points = coordinate(file, version, n, base / ROOT / "grid", refresh=refresh)
            record[str(n)] = dict(proof=pin(points), sizes=[len(axes(points[engine])) for engine in ENGINES])
        data[path] = dict(index=pin(items[path]), pages=record)
        if progress and (i % 20 == 0 or i == len(scopes)):
            print(i, len(scopes), sum(len(v["pages"]) for v in data.values()), flush=True)
    return dict(host=host, selection=LOCATION[host], scope=pin(scopes), records=data, **SAFETY)


def stats(data):
    records = data["records"]
    both = Counter(sum(bool(n) for n in e["sizes"]) for row in records.values() for e in row["pages"].values())
    return dict(files=len(records), pages=both.total(), native=both)


def report(host, base=DEFAULT.parent, *, progress=False, refresh=False, save=False):
    packet = read(base, host, progress=progress, refresh=refresh)
    require(pin(packet) == GRID[host], "Changed share coordinates")
    if save:
        persist(base / ROOT / "geometry", packet)
    return dict(proof=GRID[host], counts=stats(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(GRID))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
