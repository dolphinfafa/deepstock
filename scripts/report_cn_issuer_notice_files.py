"""Offline receipt verification for the 38 earlier public announcements."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import httpx

from scripts.capture_cn_advanced_documents import Bounded, _command_lock, observation, refusal, retrieve, write_json
from scripts.cn_issuer_notice_scope import (
    DEFAULT, REQUESTS, ROOT, SAFETY, SELECTION, SERVER, load, persist, pin, require, resolve, scope,
)

CONFIRMED = "d7fcf218851aeec9a5e0f91ae799f4d9ed9c14034aa68a00e72168563a2db401"
LEDGER = "673d17b801621559231bd3e5bdf711f762e26ac1a2b7118b9821017554751d6d"
EACH = 2 * 2**20
LIMIT = 10 * 2**20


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


def sources(base):
    packet = load(base / ROOT / "scope", SELECTION)
    require(packet == scope(base) and len(packet["files"]) == 38 and pin(packet["files"]) == REQUESTS
            and not packet["files"].keys() & packet["local"].keys(), "Changed quantitative assignment")
    return packet["files"]


def acquire(base, both, request):
    require(both == SELECTION and request == REQUESTS, "Scope not confirmed")
    root = base / ROOT
    with _command_lock(root, "documents") as acquired:
        require(acquired, "Concurrent notice collection")
        files = sources(base)
        with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as client:
            ledger = receipts(root, files, client)
    return dict(ledger=pin(ledger), files=len(ledger), size=size(ledger))


def report(base=DEFAULT, *, save=False):
    root = base / ROOT
    ledger = receipts(root, sources(base))
    packet = dict(host="quantitative", source=SELECTION, items=REQUESTS, server=SERVER, ledger=ledger, **SAFETY)
    require(pin(packet) == CONFIRMED and pin(ledger) == LEDGER, "Changed original receipt")
    if save:
        persist(root / "files", packet)
    return dict(proof=pin(packet), ledger=pin(ledger), files=len(ledger), size=size(ledger), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
