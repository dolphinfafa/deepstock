"""Verify seven public C1 excerpts, with only five absent files eligible for retrieval."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import shutil

import httpx

from scripts.capture_cn_advanced_documents import (
    Bounded, RESERVE, _command_lock, observation, refusal, resolve, retrieve, write_json,
)
from scripts.capture_cn_other_documents import (
    ARCHIVE, CONFIRMED, DEFAULT, ORIGINALS, ROOT, SAFETY, load, persist, pin, require,
)
from scripts.report_cn_sign_readings import stores

FOLDER = "cn-excerpts-20261228"
SELECTION = "e9e13f86f857995203a5f1b6625c970a8b0621f667b74784d7eee6b8f7a4b218"
EXCERPTS = {
    "finalpage/2012-04-26/60912885.PDF": ["002506", "20120331", 192],
    "finalpage/2017-10-27/1204078588.PDF": ["000519", "20170930", 249],
    "finalpage/2020-04-30/1207704379.PDF": ["000587", "20191231", 301],
    "finalpage/2020-04-30/1207704381.PDF": ["000587", "20200331", 164],
    "finalpage/2020-08-31/1208355661.PDF": ["002291", "20200630", 237],
}
LISTINGS = {
    "finalpage/2014-01-08/63464580.PDF": ["103e9be2493a65f1fbd990bc059839dc6e4b19e634451cf4a1968b2a203826bc", 971591],
    "finalpage/2014-01-08/63465571.PDF": ["d5188b6d896ccaa712790070f8d10b100c9b83f26d5279da2702d090e59520d8", 723488],
}
MAXIMUM = 4 * 2**20
BUDGET = 12 * 2**20


def inventory(base, host):
    roots = stores(base)
    required = [base / name for name in ORIGINALS[host]]
    if host == "quantitative":
        required.append(base / ARCHIVE)
    require(set(required) <= set(roots), "Missing previous inventory")
    prior = [p for p in roots if p != base / FOLDER]
    for path in EXCERPTS:
        require(not resolve(path, prior), "Existing excerpt")
    result = {}
    for path, (sha, size) in LISTINGS.items():
        retained = resolve(path, prior)
        if host == "server":
            require(retained is None, "Unexpected server original")
        else:
            require(retained and retained[1] == sha and retained[0].stat().st_size == size,
                    "Changed earlier prospectus")
            result[path] = observation(*retained)
    return result


def scope(control):
    rows = {p: control["entries"][p] for p in sorted(EXCERPTS)}
    require(pin(rows) == SELECTION and not EXCERPTS.keys() & control["held"].keys(), "Changed excerpt directory")
    for p, (code, period, size) in EXCERPTS.items():
        row = rows[p][0]
        require((row[0], row[1], row[4]) == (code, p, size) and period < p[10:20].replace("-", ""),
                "Changed excerpt metadata")
    for p, (sha, size) in LISTINGS.items():
        require(control["entries"][p][0][0] == "002715" and control["held"][p] == [sha, size, ["quantitative"]],
                "Changed retained excerpt")
    return pin([CONFIRMED, SELECTION, EXCERPTS, LISTINGS])


def check(base):
    control = load(base / ROOT / "confirmed", CONFIRMED)
    inventory(base, "server")
    return dict(proof=scope(control), missing=len(EXCERPTS), held=len(LISTINGS), **SAFETY)


def quota(free, total):
    cap = min(MAXIMUM, BUDGET-total, free-RESERVE-2**22)
    require(cap > 0, "Excerpt budget exhausted")
    return cap


def read(root, client=None):
    ledger = {}
    total = 0
    saved = root / "receipts.json"
    require(not (root / "refused.json").exists(), "Earlier refusal")
    for path in sorted(EXCERPTS):
        record = resolve(path, [root])
        if not record:
            require(client is not None and not saved.exists(), "Missing excerpt in fixed archive")
            limit = quota(shutil.disk_usage(root).free, total)
            record = retrieve(Bounded(client, limit), path, root)
        item = observation(*record)
        require(0 < item[2] <= MAXIMUM and total + item[2] <= BUDGET, "Unexpected excerpt size")
        ledger[path] = item
        total += item[2]
    if client is not None and not saved.exists():
        write_json(saved, ledger)
    require(saved.is_file() and ledger == json.loads(saved.read_bytes()), "Different excerpt receipts")
    return ledger


def collect(base=DEFAULT, *, fetch=False, save=False):
    before = inventory(base, "quantitative")
    root = base / FOLDER
    require(pin([CONFIRMED, SELECTION, EXCERPTS, LISTINGS]) == REQUEST, "Wrong excerpt request")
    if fetch:
        require(shutil.disk_usage(base).free > RESERVE + BUDGET + MAXIMUM, "Insufficient free space")
        root.mkdir(parents=True, exist_ok=True)
        with _command_lock(root, "acquisition") as acquired:
            require(acquired, "Concurrent excerpt requests")
            with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as client:
                read(root, client)
    verified = read(root)
    moments = [datetime.fromisoformat(row[1]) for row in verified.values()]
    require(all(m.tzinfo for m in moments), "Missing observation clock")
    result = dict(host="quantitative", selection=REQUEST, previous=before, new=verified, **SAFETY)
    if save:
        persist(root / "verified", result)
    return dict(proof=pin(result), existing=len(before), files=len(verified), bytes=sum(r[2] for r in verified.values()),
                first=min(moments).isoformat(), last=max(moments).isoformat(), **SAFETY)


REQUEST = "bdcd91b97605ee3565c213af1591db1f45f2a23e8d0f395e2011964602a3d953"


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task", choices=["check", "collect"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    if args.task == "check":
        require(not args.fetch and not args.save, "Check the server offline")
        summary = check(args.base)
    else:
        summary = collect(args.base, fetch=args.fetch, save=args.save)
    print(json.dumps(summary, sort_keys=True))
