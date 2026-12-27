"""Read six original earlier reports for the printed field review on the quantitative host only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import httpx

from scripts.capture_cn_advanced_documents import Bounded, _command_lock, refusal, retrieve, write_json
from scripts.cn_printed_earlier_reports import (
    DEFAULT, NEW as FOLDER, PAGES as SCOPE, SAFETY, available, counterparts, digest, extract, observation, persist,
    pin, reading, require, resolve, stores,
)
from scripts.report_cn_printed_earlier_evidence import PRECHECK as PROSPECTS


EXTRA = "3eee0b3a8a24e34db422f611e6f750cf5b68babedd8e6a6e60624fdb164faff1"
LEDGER = "095ce245ad3c7b496d51390cb1e2d0b2bddd975dcaf94134ef86d4156fdc2667"
REQUESTS = "8f6309eea03c82ff2731daa140d10ae5ad0b46134f2e438befa8fccba84d656b"
EACH = 2 * 2**20
LIMIT = 6 * 2**20
IDS = {"1204097909", "1204097912", "1204669444", "1204669462", "1205298767", "1205522220"}


def assignment():
    selected = {p: v for p, v in counterparts().items() if Path(p).stem in IDS}
    require(len(selected) == 6 and pin(selected) == REQUESTS, "Different public issuer reports")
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
    available(base)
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
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as client:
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
