"""Verify original copies for the remaining 002563 filings. CLI uses original receipts only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import httpx

from scripts.cn_public_reports import resolve
from scripts.cn_paired_share_files import Bounded, RESERVE, _command_lock, account, guard, observation, refusal, retrieve
from scripts.cn_control_final_titles import (
    DEFAULT, PLAN, TITLES as PUBLICATIONS, REQUESTS, ROOT, SAFETY, load, manifest, missing, persist, pin, require,
)


FIRST = "9f0f294a7d177baecf905484e71683f8e992461acde2d0a3e2d87cf7f598d1cf"
PRIOR = "81b1fa93029b4fdeba26b54f5bcf7d09ebb51199cc8162100ef050f6639fac16"
COMPLETE = "144a76aac0e75960326d219c9c51c368ceb75cce09f68a0015d40adfee9a6a97"
LIMIT = 24 * 2**20
EACH = 6 * 2**20


def requests(base):
    directory = load(base / ROOT / "titles", PUBLICATIONS)
    assignment = load(base / ROOT / "assignment", PLAN)
    require(manifest(base) == directory and assignment["source"] == PUBLICATIONS
            and assignment["host"] == "server", "Invalid PDF assignment")
    files = missing(directory["documents"], directory["retained"], assignment["retained"])
    require(pin(files) == REQUESTS == assignment["schedule"] and len(files) == assignment["total"] == 22
            and sum(v["kb"] for v in files.values()) == assignment["kb"] == 8739, "Changed PDF list")
    return files


def initial(files):
    selected = {p: v for p, v in files.items() if v["day"] == "20150926" and "option" in v["kind"]}
    require(len(selected) == 3 and pin(selected) == FIRST, "Different September filings")
    return selected


def inspect(base, files, *, first=False, client=None, progress=False):
    root = base / ROOT / "additional"
    require(not (root / "refused.json").exists() and pin(files) == REQUESTS, "Refusal or altered file scope")
    check = initial(files)
    schedule = check if first else files
    limit = 4 * 2**20 if first else LIMIT
    ledger = {p: observation(*r) for p in sorted(schedule) if (r := resolve(p, [root]))}
    if not first:
        prefix = load(base / ROOT / "pdfs", PRIOR)
        require(prefix == inspect(base, files, first=True), "First three documents changed")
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
    require(len(ledger) == len(schedule) and total == size and all(v[-1] <= EACH for v in ledger.values()), "Missing PDF or unexpected total")
    return dict(host="quantitative", public=PUBLICATIONS, plan=PLAN, list=pin(schedule), ledger=ledger,
                starts=starts, size=total, **SAFETY)


def acquire(base, *, first, authorization, progress=False):
    require(type(first) is bool and authorization == (PLAN, REQUESTS, FIRST), "Scope not confirmed")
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
    require(pin(packet) == (PRIOR if first else COMPLETE), "Changed control document capture")
    if save:
        persist(base / ROOT / "pdfs", packet)
    return dict(proof=pin(packet), files=len(packet["ledger"]), size=packet["size"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
