"""Replay dated PDF receipts for the paired share audit. No command line network option."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil

import httpx

from scripts.capture_cn_advanced_documents import Bounded, _command_lock, observation, refusal, retrieve
from scripts.cn_paired_share_titles import (
    DEFAULT, PLAN, PUBLICATIONS, REQUESTS, ROOT, SAFETY, load, manifest, missing, persist, pin, require, resolve,
)
from scripts.cn_public_reports import URL


FIRST = "119e412365cc1ca197288a5733d49e370a065f92b07465c6cbd39b79c7645c05"
PRIOR = "9c61d9890449e77806c9d0c0db68c5fd9e73174b5afc82f02d519d92a7d71e5c"
COMPLETE = "d87eea4028efeff78b720ce233f431afbdc0af039041bc99e1eeb2f8629dd34e"
LIMIT = 768 * 2**20
EACH = 40 * 2**20
RESERVE = 12 * 2**30 + 64 * 2**20


def requests(base):
    directory = load(base / ROOT / "titles", PUBLICATIONS)
    assignment = load(base / ROOT / "dispatch", PLAN)
    require(manifest(base) == directory and assignment["source"] == PUBLICATIONS
            and assignment["host"] == "server", "Invalid PDF assignment")
    files = missing(directory["documents"], directory["retained"], assignment["retained"])
    require(pin(files) == REQUESTS == assignment["schedule"] and len(files) == assignment["total"] == 430
            and sum(v["kb"] for v in files.values()) == assignment["kb"] == 418944, "Changed PDF list")
    return files


def initial(files):
    selected = {p: v for p, v in files.items() if v["form"] and v["standard"]
                and v["code"] in ("002357", "601126", "603421")}
    require(len(selected) == 5 and pin(selected) == FIRST, "Different first documents")
    return selected


def guard(root, schedule):
    """A marker is created before network I/O. Any orphan blocks further work."""
    def authorize(request):
        path = str(request.url).removeprefix(URL)
        require(request.method == "GET" and str(request.url) == URL + path and path in schedule
                and not (root / "refused.json").exists(), "Unapproved request")
        folder = root / "attempts"
        folder.mkdir(exist_ok=True)
        with (folder / (pin(path) + ".json")).open("x", encoding="ascii") as handle:
            json.dump(dict(path=path, at=datetime.now(timezone.utc).isoformat()), handle)
    return authorize


def account(root, ledger, limit, *, subset=False):
    folder = root / "attempts"
    expected = {pin(p) + ".json" for p in ledger}
    if not subset:
        require({p.name for p in folder.glob("*")} == expected, "Missing or unfinished document attempt")
        names = {Path(p).name.lower() for p in ledger}
        require({p.name.lower() for p in (root / "pdf").glob("*")} ==
                names | {n[:-4] + ".json" for n in names}, "Unmatched PDF or metadata")
    stamps = []
    for p, (_, end, size) in ledger.items():
        s = json.loads((folder / (pin(p) + ".json")).read_bytes())
        start = datetime.fromisoformat(s["at"])
        stop = datetime.fromisoformat(end)
        require(s["path"] == p and start.utcoffset() is not None and start <= stop
                and type(size) is int and 0 < size <= EACH, "Invalid PDF dates, bytes or identity")
        stamps.append((start, stop))
    stamps.sort()
    require(all((n[0] - prior[1]).total_seconds() >= 1.24 for prior, n in zip(stamps, stamps[1:])),
            "Unverified serial requests")
    size = sum(v[-1] for v in ledger.values())
    require(size <= limit, "PDF budget exceeded")
    return size, [a.isoformat() for a, _ in stamps]


def inspect(base, files, *, first=False, client=None, progress=False):
    root = base / ROOT / "additional"
    require(not (root / "refused.json").exists() and pin(files) == REQUESTS, "Refusal or altered file scope")
    check = initial(files)
    schedule = check if first else files
    limit = 24 * 2**20 if first else LIMIT
    ledger = {p: observation(*r) for p in sorted(schedule) if (r := resolve(p, [root]))}
    if not first:
        prefix = load(base / ROOT / "pdfs", PRIOR)
        require(prefix == inspect(base, files, first=True), "First five documents changed")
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
    require(pin(packet) == (PRIOR if first else COMPLETE), "Changed paired document capture")
    if save:
        persist(base / ROOT / "pdfs", packet)
    return dict(proof=pin(packet), files=len(packet["ledger"]), size=packet["size"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
