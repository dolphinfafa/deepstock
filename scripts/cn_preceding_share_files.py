"""Verify public copies in the preceding issuer periods. CLI uses original receipts only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import httpx

from scripts.cn_paired_share_files import Bounded, RESERVE, _command_lock, account, guard, observation, refusal, retrieve
from scripts.cn_preceding_share_titles import (
    DEFAULT, PLAN, PUBLICATIONS, REQUESTS, ROOT, SAFETY, load, manifest, missing, persist, pin, require, resolve,
)


FIRST = "6af20ac2d3c73411d7aa2c0742549bbacc006e6c78c400fc710c5d69d4bc4d2c"
PRIOR = "2cec548de4c05d13515ae00d01ed64b6a707b5bd0abde66146c5d1e03382525c"
COMPLETE = "37db32f7e445f40c3e8d58331d2252d13c8c61a8f007da43a53750d238fb5f06"
LIMIT = 320 * 2**20
EACH = 32 * 2**20


def requests(base):
    directory = load(base / ROOT / "titles", PUBLICATIONS)
    assignment = load(base / ROOT / "assignment", PLAN)
    require(manifest(base) == directory and assignment["source"] == PUBLICATIONS
            and assignment["host"] == "server", "Invalid PDF assignment")
    files = missing(directory["documents"], directory["retained"], assignment["retained"])
    require(pin(files) == REQUESTS == assignment["schedule"] and len(files) == assignment["total"] == 164
            and sum(v["kb"] for v in files.values()) == assignment["kb"] == 166349, "Changed PDF list")
    return files


def initial(files):
    selected = {p: v for p, v in files.items() if "release" in v["kind"]}
    require(len(selected) == 6 and pin(selected) == FIRST, "Different release notices")
    return selected


def inspect(base, files, *, first=False, client=None, progress=False):
    root = base / ROOT / "additional"
    require(not (root / "refused.json").exists() and pin(files) == REQUESTS, "Refusal or altered file scope")
    check = initial(files)
    schedule = check if first else files
    limit = 12 * 2**20 if first else LIMIT
    ledger = {p: observation(*r) for p in sorted(schedule) if (r := resolve(p, [root]))}
    if not first:
        prefix = load(base / ROOT / "pdfs", PRIOR)
        require(prefix == inspect(base, files, first=True), "First six documents changed")
    subset = first and client is None
    size, _ = account(root, ledger, limit, subset=subset)
    for p in sorted(schedule):
        if p in ledger:
            continue
        require(client is not None, "Missing public receipt")
        cap = min(limit - size, EACH, shutil.disk_usage(root).free - RESERVE)
        require(cap > 0, "Insufficient remaining PDF allowance")
        ledger[p] = observation(*retrieve(Bounded(client, cap), p, root))
        size += ledger[p][-1]
        if progress and (len(ledger) % 20 == 0 or len(ledger) == len(schedule)):
            print("documents", len(ledger), "bytes", size, flush=True)
    total, starts = account(root, ledger, limit, subset=subset)
    require(len(ledger) == len(schedule) and total == size, "Missing PDF or unexpected total")
    return dict(host="quantitative", public=PUBLICATIONS, plan=PLAN, list=pin(schedule), ledger=ledger,
                starts=starts, size=total, **SAFETY)


def acquire(base, *, first, authorization, progress=False):
    require(authorization == (PLAN, REQUESTS, FIRST), "Scope not confirmed")
    root = base / ROOT / "additional"
    with _command_lock(root, "pdfs") as owned:
        require(owned, "Concurrent public capture")
        files = requests(base)
        hooks = {"request": [guard(root, initial(files) if first else files)],
                 "response": [lambda r: refusal(root, r)]}
        with httpx.Client(trust_env=False, follow_redirects=False, event_hooks=hooks) as client:
            packet = inspect(base, files, first=first, client=client, progress=progress)
        require(packet == inspect(base, files, first=first), "Offline replay disagrees")
    return packet


def report(base=DEFAULT.parent, *, first=False, save=False):
    packet = inspect(base, requests(base), first=first)
    require(pin(packet) == (PRIOR if first else COMPLETE), "Changed preceding document capture")
    if save:
        persist(base / ROOT / "pdfs", packet)
    return dict(proof=pin(packet), files=len(packet["ledger"]), size=packet["size"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
