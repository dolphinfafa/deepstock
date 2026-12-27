"""Retain four companion reports. The command line only verifies their fixed local receipt set."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import httpx

from scripts.capture_cn_advanced_documents import Bounded, _command_lock, observation, refusal, retrieve, write_json
from scripts.cn_primary_excerpt_audit import (
    DEFAULT, INVENTORY, LOCATION as ROOT, SAFETY, persist, pin, require, resolve, stores,
)


SELECTION = "0bc95b8b52e5ddd0f6dc0af02a571a2ad57b44c3b9595e633f3048f9635e3281"
SERVER = "finalpage/2013-08-29/63013633.PDF"
MANIFEST = {
    "finalpage/2011-10-29/60133778.PDF":
        {"key": "000066/20100930/20111029", "code": "000066", "day": "20111029",
         "organization": "gssz0000066", "tag": "comparative",
         "title": "5acc7ebd3daba0c13cbb7877b4d99ad87ff096a1be448ef1ef7beae896b741e8", "kb": 267},
    "finalpage/2013-08-29/63013633.PDF":
        {"key": "002506/20130630/20130829", "code": "002506", "day": "20130829",
         "organization": "9900015881", "tag": "current",
         "title": "169f4923432d8cab88b5c328afc5875b1a4d9709980da46aa6b22aec2616fb62", "kb": 262},
    "finalpage/2013-10-28/63200110.PDF":
        {"key": "002506/20130930/20131028", "code": "002506", "day": "20131028",
         "organization": "9900015881", "tag": "current",
         "title": "869feae6887822e621ec28669dc930851642af556f011b4eda40a726cdeff631", "kb": 447},
    "finalpage/2018-10-29/1205545624.PDF":
        {"key": "002228/20180930/20181029", "code": "002228", "day": "20181029",
         "organization": "9900004545", "tag": "current",
         "title": "bf5247043d2fbfaa1a48d4accb877b9c84e2d513c6e62bc15f81f1c4d8cf4f86", "kb": 272},
    "finalpage/2020-04-29/1207671443.PDF":
        {"key": "603863/20190331/20200429", "code": "603863", "day": "20200429",
         "organization": "gfbj0831543", "tag": "comparative",
         "title": "22a45f2856d5c2d2a6fbc70747291c078c0822f43def2168792e5fcb5631608b", "kb": 210},
}
REQUESTS = "3217b7cfede9ce2d98d81ed207c914267cdeb5546189d2416f5e50e9d34b91a6"
CONFIRMED = "26dfa019cfcb0d2462139c1899b14cc1f7bbdb4a1d7350493897f09186d16b26"
LEDGER = "44b8551526012578670cbfd3f7dd193536391573710c50883a1632fa0a81ae1a"
EACH = 2 * 2**20
LIMIT = 4 * 2**20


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
    require(pin(MANIFEST) == SELECTION and len(MANIFEST) == 5 and SERVER in MANIFEST,
            "Unknown server assignment")
    old = [r for r in stores(base) if r.name != ROOT]
    require(not any(resolve(p, old) for p in MANIFEST), "Existing quantitative copy")
    return {p: s for p, s in MANIFEST.items() if p != SERVER}


def acquire(base, both, request):
    require(both == INVENTORY and request == REQUESTS, "Scope not confirmed")
    root = base / ROOT
    with _command_lock(root, "documents") as acquired:
        require(acquired, "Concurrent companion collection")
        files = sources(base)
        hooks = {"response": [lambda r: refusal(root, r)]}
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks=hooks) as client:
            ledger = receipts(root, files, client)
    return dict(ledger=pin(ledger), files=len(ledger), size=size(ledger))


def report(base=DEFAULT, *, save=False):
    root = base / ROOT
    ledger = receipts(root, sources(base))
    packet = dict(host="quantitative", source=INVENTORY, items=REQUESTS, server=SERVER, ledger=ledger, **SAFETY)
    require(pin(packet) == CONFIRMED and pin(ledger) == LEDGER, "Changed original receipt")
    if save:
        persist(root / "files", packet)
    return dict(proof=pin(packet), ledger=pin(ledger), files=len(ledger), size=size(ledger), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
