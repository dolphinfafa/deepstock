"""Read the fixed four earlier CNINFO documents. The ordinary CLI only verifies the isolated archive."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import httpx

from deepstock.data.store import digest
from scripts.capture_cn_advanced_documents import Bounded, _command_lock, observation, refusal, retrieve, write_json
from scripts.report_cn_interval_covers import (
    DEFAULT, SAFETY, SCOPE, earlier, extract, persist, pin, reading, require, resolve, stores,
)

FOLDER = "cn-interval-additions-20261228"
EXTRA = "98fbdd1a7d6d2010bfea65df1e2efe5dfa393fb7379c012c821643e638f339d3"
LEDGER = "3d034621cb8e8a89e10e228c3e6167ff2c1dd6c3e6f6d6355a7e6cf35f3705cc"
PROSPECTS = "b9451724dd746c318e1e1990a3fdf1fd6fb50ab3cf5cc6b1f4f69f5f885c5de2"
REQUESTS = "ed57175f045260a5d0438fe66d65e8bfc0abb902deaa9902e952c7c1d6bd86b2"
EACH = 4 * 2**20
LIMIT = 8 * 2**20
MANIFEST = {
    "finalpage/2015-08-01/1201374435.PDF": ("002247", "9900004830", "20150630", "summary", 278),
    "finalpage/2015-08-01/1201374436.PDF": ("002247", "9900004830", "20150630", "full", 2283),
    "finalpage/2016-04-22/1202219759.PDF": ("002670", "9900022401", "20151231", "full", 2225),
    "finalpage/2016-04-22/1202219760.PDF": ("002670", "9900022401", "20151231", "summary", 286),
}


def assignment():
    selected = {p: dict(code=c, day=p[10:20].replace("-", ""), kb=kb, organization=o, path=p, period=d, role=t)
                for p, (c, o, d, t, kb) in MANIFEST.items()}
    require(len(selected) == 4 and pin(selected) == REQUESTS, "Different public issuer reports")
    return selected


def size(ledger):
    require(all(0 < row[-1] <= EACH for row in ledger.values()), "Excessive individual file")
    used = sum(row[-1] for row in ledger.values())
    require(used <= LIMIT, "Excessive total size")
    return used


def receipts(root, files, client=None):
    require(pin(files) == REQUESTS and not (root / "refused.json").exists(), "Different scope or earlier refusal")
    note = root / "ledger.json"
    data = {p: observation(*r) for p in sorted(files) if (r := resolve(p, [root]))}
    total = size(data)
    for p in sorted(files):
        if p not in data:
            require(client is not None and not note.exists(), "No incomplete or automatic collection")
            maximum = min(EACH, LIMIT - total, shutil.disk_usage(root).free - 12 * 2**30 - 2**22)
            require(maximum > 0, "Insufficient capacity")
            data[p] = observation(*retrieve(Bounded(client, maximum), p, root))
            total = size(data)
    if client is not None and not note.exists():
        write_json(note, data)
    require(note.exists() and json.loads(note.read_bytes()) == data, "New receipt version")
    return data


def existing(base):
    earlier(base)
    selected = assignment()
    roots = [r for r in stores(base) if r != base / FOLDER]
    require(not any(resolve(p, roots) for p in selected), "Previously held documents")
    return selected


def acquire(base, server, register):
    """One-time, separately gated on the verified development release scope."""
    require(server == SCOPE and register == PROSPECTS, "Unbound development review")
    root = base / FOLDER
    with _command_lock(root, "additional") as acquired:
        require(acquired, "Concurrent collection")
        selection = existing(base)
        with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as client:
            received = receipts(root, selection, client)
    return dict(files=len(received), size=size(received), ledger=pin(received))


def report(base=DEFAULT, *, save=False):
    records = existing(base)
    root = base / FOLDER
    data = receipts(root, records)
    details = {}
    for p, entry in records.items():
        file, version = resolve(p, [root])
        details[p] = reading(extract(file, limit=10), entry)
        require(digest(file) == version == data[p][0], "Different report digest")
    packet = dict(source=SCOPE, earlier=PROSPECTS, host="quantitative", records=records, covers=details,
                  ledger=data, **SAFETY)
    require(pin(packet) == EXTRA and pin(data) == LEDGER, "Earlier documents changed")
    if save:
        persist(root / "review", packet)
    return dict(proof=pin(packet), ledger=pin(data), valid=sum(r["valid"] for r in details.values()),
                size=size(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
