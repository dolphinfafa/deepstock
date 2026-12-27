"""Verify one set of 46 public five-minute histories. Offline by default, with dated source checks."""
from __future__ import annotations

import argparse
from collections import Counter
import contextlib
from datetime import date, datetime, timezone
from decimal import Decimal
import gzip
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket

from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_activity import STAMPS, request as activity_request, validate as volume_grid
from scripts.capture_cn_status_history import CLIENT, HOME, client, connected, resilient
from scripts.report_cn_turnover_controls import (
    AREA, DEFAULT, EXTERNAL, REPEAT, SCOPE, batches, pairing, pin, require,
)

SELECTION = "a2502f908e508b2da5bc441adae618161ec8131f2175ac96f5697b9a0132e414"
FIELDS = ["date", "time", "code", "close", "volume"]
DEST = "intraday-20261227"
DAYS = {"20200221": 1, "20200318": 2, "20201023": 20}
SAFETY = dict(holdout_locked=True, outcomes_examined=False, strategy_input_approved=False, input_changes=0)


def selected(pairs):
    chosen = [p for p in pairs if p[0] >= "20200101" and p[1] in ("rate", "both", "capitalization")
              and p[2] not in REPEAT]
    require(pin(chosen) == SELECTION and Counter(r[0] for r in chosen) == DAYS, "Different 2020 cases")
    return chosen


def sequence(chosen, probe):
    first, tail, seen = [], [], set()
    for day, _, code, peer in chosen:
        require(day in DAYS and code != peer and code[-2:] == peer[-2:], "Changed peer")
        group = tail if day in seen else first
        group.extend(((day, code), (day, peer)))
        seen.add(day)
    keys = first + tail
    require(len(first) == 6 and len(keys) == len(set(keys)) == 46, "Different request grid")
    return first if probe else keys


def request(day, code):
    require(day in DAYS, "Unregistered trading day")
    req = activity_request(code, [date.fromisoformat(day).isoformat()])
    return dict(req, fields=",".join(FIELDS))


def fen(raw):
    if raw is None or raw == "":
        return None
    require(type(raw) is str and re.fullmatch(r"\d{1,8}(?:\.\d{1,10})?", raw), "Bad closing price")
    value = Decimal(raw) * 100
    require(value == int(value) and value > 0, "Unexpected price precision")
    return int(value)


def validate(packet, day, code):
    """Verify the price field before reusing the locked activity grid for all other fields."""
    req = request(day, code)
    require(packet["request"] == req and packet["columns"] == FIELDS and type(packet["rows"]) is list
            and len(packet["rows"]) <= 48 and all(type(r) is list and len(r) == 5 for r in packet["rows"]),
            "Incorrect five-minute fields or request")
    dates = [req["start_date"]]
    rule = activity_request(code, dates)
    rows = [[d, t, c, q] for d, t, c, _, q in packet["rows"]]
    reduced = dict(packet, request=rule, columns=rule["fields"].split(","), rows=rows)
    amounts = volume_grid(reduced, rule, dates)[dates[0]]
    return {t[8:12]: [fen(v), amounts[t[8:12]]] for _, t, _, v, _ in packet["rows"]}


def one(folder, day, code, version=None, fetch=None):
    req = request(day, code)
    path = folder / "native" / (pin(req) + ".json.gz")
    if not path.exists():
        require(version is None and fetch is not None and shutil.disk_usage(folder).free > 12 * 2**30,
                "Missing evidence or insufficient space")
        try:
            packet = fetch(req)
            validate(packet, day, code)
        except Exception as exc:
            write_json(folder / "stopped.json", dict(request=pin(req), reason=type(exc).__name__,
                                                     observed=datetime.now(timezone.utc).isoformat()))
            raise
        raw = gzip.compress(json.dumps(packet, sort_keys=True, separators=(",", ":")).encode("ascii"), mtime=0)
        path.parent.mkdir(exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    raw = path.read_bytes()
    digest = sha256(raw).hexdigest()
    require(version is None or digest == version, "Changed public response")
    return validate(json.loads(gzip.decompress(raw)), day, code), digest


def complete(series):
    return tuple(series) == STAMPS and all(x is not None and y is not None for x, y in series.values())


def read_batch(folder, chosen, *, probe=False, fetch=None):
    keys = sequence(chosen, probe)
    versions = {}
    if not probe:
        _, earlier = read_batch(folder, chosen, probe=True)
        require(earlier["complete"] == 6, "Probe not complete")
        versions.update(earlier["responses"])
    path = folder / ("probe.json" if probe else "full.json")
    saved = json.loads(path.read_bytes()) if path.is_file() else None
    if saved is not None:
        require(saved["responses"].items() >= versions.items() and saved["versions"] == pin(saved["responses"])
                and saved["selection"] == SELECTION and saved["order"] == pin(keys), "Different earlier sample")
        versions = saved["responses"]
        fetch = None
    require(saved is not None or fetch is not None, "Offline receipt unavailable")
    records, digests = {}, {}
    for day, code in keys:
        key = pin(request(day, code))
        if saved is not None:
            require(key in versions, "Missing version")
        series, digest = one(folder, day, code, versions.get(key), fetch=fetch)
        records[day, code] = series
        digests[key] = digest
    packet = dict(selection=SELECTION, scope=SCOPE, daily=EXTERNAL, sdk=CLIENT, probe=probe, order=pin(keys),
                  requests=len(keys), responses=digests, versions=pin(digests), complete=sum(map(complete, records.values())),
                  empty=sum(not v for v in records.values()), intervals=sum(map(len, records.values())),
                  missing_price=sum(p is None for row in records.values() for p, _ in row.values()),
                  missing_volume=sum(q is None for row in records.values() for _, q in row.values()), **SAFETY)
    if fetch is not None and saved is None:
        write_json(path, packet)
    require(json.loads(path.read_bytes()) == packet, "Changed intraday receipts")
    return records, packet


def collect(base, *, probe=False, fetch=False):
    pairs, days = pairing(base)
    chosen = selected(pairs)
    root, daily = base / AREA / DEST, base / HOME.name
    _, stamp = batches(base, pairs, days)
    require(stamp["versions"] == EXTERNAL and not stamp["missing"] and not stamp["blanks"],
            "Earlier controls changed")
    if fetch and not (root / ("probe.json" if probe else "full.json")).exists():
        if not probe:
            _, version = read_batch(root, chosen, probe=True)
            require(version["complete"] == 6, "Check probe before requesting remaining observations")
        with _command_lock(daily, "daily-status") as acquired:
            require(acquired and not (root / "stopped.json").exists(), "Stopped or overlapping public request")
            root.mkdir(exist_ok=True, parents=True)
            socket.setdefaulttimeout(35)
            bs = client(daily / "tools/baostock-0.9.4-py3-none-any.whl")
            from baostock.common import context
            connected(bs, context)
            try:
                read_batch(root, chosen, probe=probe, fetch=resilient(bs, context))
            finally:
                if not context.default_socket.lost:
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                        bs.logout()
    _, packet = read_batch(root, chosen, probe=probe)
    return dict(proof=pin(packet), **{k: v for k, v in packet.items() if k != "responses"})


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--probe", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    print(json.dumps(collect(**vars(args)), sort_keys=True))
