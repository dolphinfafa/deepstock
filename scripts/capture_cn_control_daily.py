"""Replay the exact supplemental control days. The CLI does not connect to a service."""
from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import shutil
import socket

from scripts.capture_cn_status_history import client, connected, fetcher
from scripts.capture_cn_turnover_controls import _command_lock, one, verified, write_json
from scripts.cn_control_daily_inventory import (
    DEFAULT, HOME, INVENTORY, ROOT, SAFETY, counts, load, persist, pin, requests, require, status, task,
)


REQUESTS = "57f2b6821558e89be5dc39c21657dd671dd1af2033fa8cb7b272244ce1379cfa"
INITIAL = "4eafdaf554890cab575108aab60ec9a1d96109d2fa3bbc741c1f6240537b55c1"
FINAL = "f7e953ded6a879744a3bc1769b72cc4dea3b4a92769a52771f1e29e904fb52b2"
LIMIT = 2**20


def plan(base):
    data = load(base / ROOT / "daily-list", INVENTORY)
    summary = counts(data)
    jobs = requests(data, False)
    require(summary == dict(issuers=4, calls=28, maximum=174, first=382, sessions=1454, positive=1351,
                            other_status=0, held=354, remaining=997)
            and data["requests"] == REQUESTS == pin([task(c, t) for c, t in jobs]), "Unrecognized date request")
    flags = {}
    for code, dates in jobs:
        require(dates and len(dates) <= 174, "Unexpected block length")
        flags[code, dates[0]] = status(base / HOME.name, code, dates)
    return jobs, flags


def attempt(root, request, dates, original, fetch):
    require(fetch is not None and not (root / "stopped.json").exists() and len(dates) <= 174
            and shutil.disk_usage(root).free > 12 * 2**30 + 64 * 2**20, "Unavailable or invalid request")
    folder = root / "attempts"
    folder.mkdir(exist_ok=True)
    key = pin(request)
    require(len(list(folder.glob("*.json"))) < 28, "Attempt limit")
    at = datetime.now(timezone.utc).isoformat()
    with (folder / (key + ".json")).open("x", encoding="ascii") as out:
        json.dump(dict(key=key, at=at), out)
    data = fetch(request)
    require(len(json.dumps(data, separators=(",", ":"), ensure_ascii=True).encode()) <= LIMIT, "Response too large")
    verified(data, request, dates, original)
    return data


def collect(base, *, first=False, fetch=None, progress=False):
    jobs, flags = plan(base)
    root = base / ROOT / "supplement"
    require(not (root / "stopped.json").exists(), "Prior refusal or invalid response")
    versions, results, starts = {}, {}, []
    for i, (code, dates) in enumerate(jobs[:4] if first else jobs, 1):
        req = task(code, dates)
        key = pin(req)
        baseline = flags[code, dates[0]]
        def read(current):
            require(current == req, "Unrequested block")
            return attempt(root, current, dates, baseline, fetch)
        group, version = one(root, req, dates, baseline, read if fetch else None)
        marker = json.loads((root / "attempts" / (key + ".json")).read_bytes())
        start = datetime.fromisoformat(marker["at"])
        require(marker["key"] == key and start.utcoffset() is not None and key not in versions
                and (not starts or (start - datetime.fromisoformat(starts[-1])).total_seconds() >= 1.0),
                "Unverified attempt or interval")
        versions[key] = version
        starts.append(start.isoformat())
        for day, value in group.items():
            require((day, code) not in results, "Repeated response")
            results[day, code] = value
        if progress and (i <= 4 or i % 8 == 0):
            print("blocks", i, "dates", len(results), flush=True)
    if not first or fetch:
        for directory, suffix in (("attempts", ".json"), ("public", ".json.gz")):
            require({p.name for p in (root / directory).iterdir()} == {k+suffix for k in versions},
                    "Partial or unrelated daily response")
    if not first:
        require(load(base / ROOT / "daily-capture", INITIAL) == collect(base, first=True)[1],
                "Different initial evidence")
    packet = dict(host="server", inputs=[INVENTORY, REQUESTS], first=first, versions=versions,
                  starts=starts, observations=len(results), missing=sum(v is None for v in results.values()),
                  blank=sum(v is not None and not all(v) for v in results.values()), **SAFETY)
    return results, packet


def acquire(base, *, first, authorization, progress=False):
    require(type(first) is bool and authorization == (INVENTORY, REQUESTS), "Unconfirmed source window")
    root = base / ROOT / "supplement"
    home = base / HOME.name
    with _command_lock(home, "daily-status") as owned:
        require(owned and not (root / "stopped.json").exists(), "Busy or stopped public source")
        root.mkdir(exist_ok=True)
        jobs, _ = plan(base)
        if not first:
            require(collect(base, first=True)[1] == load(base / ROOT / "daily-capture", INITIAL), "Missing first sample")
        keys = {pin(task(c, t)) for c, t in (jobs[:4] if first else jobs)}
        prior = {p.stem for p in (root / "attempts").glob("*.json")}
        require(prior <= keys and {p.name for p in (root / "public").glob("*")} == {k+".json.gz" for k in prior},
                "Incomplete previous response")
        if prior == keys:
            return collect(base, first=first)[1]
        previous = socket.getdefaulttimeout()
        try:
            socket.setdefaulttimeout(35)
            bs = client(home / "tools/baostock-0.9.4-py3-none-any.whl")
            from baostock.common import context
            connected(bs, context)
            try:
                _, packet = collect(base, first=first, fetch=fetcher(bs), progress=progress)
            finally:
                if not context.default_socket.lost:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        bs.logout()
        except Exception as error:
            if not (root / "stopped.json").exists():
                write_json(root / "stopped.json", dict(scope=INVENTORY, failure=type(error).__name__))
            raise
        finally:
            socket.setdefaulttimeout(previous)
        require(collect(base, first=first)[1] == packet, "Offline verification failed")
        return packet


def report(base=DEFAULT.parent, *, first=False, save=False):
    _, packet = collect(base, first=first)
    proof = INITIAL if first else FINAL
    require(pin(packet) == proof, "New observation or receipt")
    if save:
        persist(base / ROOT / "daily-capture", packet)
    return dict(proof=proof, blocks=len(packet["versions"]), observations=packet["observations"],
                missing=packet["missing"], blank=packet["blank"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--first", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
