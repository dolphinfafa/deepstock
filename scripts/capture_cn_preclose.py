"""One-day unadjusted previous-close check. No prices from the end of the observation day."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import Counter, defaultdict
import contextlib
from datetime import date, datetime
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

from deepstock.data.cn_panel import MAINLAND
from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_status_history import CLIENT, HOME, SPANS, client, connected, query, read_record, resilient
from scripts.report_cn_band_pairs import (
    DEFAULT, FIXED, ISSUES, PREVIOUS, exchange_symbol, pin, pinned_sessions, prior_rows, require,
)

AREA = "cn-session-reference-20261227"
FIELDS = ["date", "code", "preclose", "tradestatus", "isST"]
FLAGS = "eb30f56fb1f9b85334aaef27a4c9c186b7ad1e9f61e73b90ab518eb78807b915"
SCOPE = "14ebcf2ffcb9d578e4237a2581a9370d0f05abf71c05e7bff27d73a360f13c12"
PROBE = "09f65d791fbbaebbf3519a8811f99f1d29d9bea1bdb42fb461e9b2d582f44791"


def allocate(cases, quoted, excluded):
    """Without replacement within each exchange and session. Require distinct source codes."""
    require(cases <= excluded and cases <= quoted, "Cases must have original quotes")
    available = {suffix: sorted(c for c in quoted - excluded if c.endswith(suffix)) for suffix in (".SZ", ".SH")}
    pairs = []
    for case in sorted(cases):
        eligible = available[case[-3:]]
        require(eligible, "No comparison remains on this exchange")
        control = eligible.pop(bisect_right(eligible, case) % len(eligible))
        pairs.append([case, control])
    return pairs


def subjects(base):
    older = prior_rows(base)
    data = json.loads(gzip.decompress((base / ISSUES / "bands" / (FIXED + ".json.gz")).read_bytes()))
    require(pin(data) == FIXED and data["holdout_locked"] and not data["outcomes_examined"]
            and not data["strategy_input_approved"], "Changed special cases")
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    excluded, cases = defaultdict(set), defaultdict(set)
    for day, c, *_ in data["records"]:
        excluded[day].add(c)
    for day, c in sorted(older):
        cases[day].add(c)
    controls = []
    for day in sorted(cases):
        valid = {exchange_symbol(n["ts_code"], day) for n in names
                 if n["list_date"] <= day and (not n["delist_date"] or n["delist_date"] > day)}
        quoted = {b["ts_code"] for b in read(day, "daily")} & valid
        controls.extend([day, a, b] for a, b in allocate(cases[day], quoted, excluded[day]))
    probe = [next([day, c] for day, c in sorted(older)
                  if older[day, c]["method"] == "unexplained" and older[day, c]["factor"] == key)
             for key in ("changed", "same")]
    probe += [[day, c] for day, c in sorted(older) if day == "20141205" and older[day, c]["method"] == "unexplained"]
    later = [[d, c] for d, a, b in controls for c in (a, b) if [d, c] not in probe]
    require(len(probe) == 5 and len(controls) == 349 and len(later) == 693 and len(cases) == 171
            and len(set(map(tuple, probe + later))) == 698 and pin([probe, controls]) == SCOPE,
            "Different previous-close scope")
    return probe, later, controls


def task(day, symbol):
    require(MAINLAND.fullmatch(symbol) and re.fullmatch("[0-9]{8}", day)
            and "20100101" <= day <= "20201231", "Outside previous-close scope")
    stamp = date.fromisoformat(day).isoformat()
    return dict(code=symbol[7:].lower() + "." + symbol[:6], fields=",".join(FIELDS),
                start_date=stamp, end_date=stamp, adjustflag="3", frequency="d")


def check(packet, req, flags):
    require(packet["request"] == req and packet["status"] == "0" and packet["sdk_sha256"] == CLIENT
            and packet["columns"] == FIELDS and type(packet["rows"]) is list and len(packet["rows"]) <= 1
            and datetime.fromisoformat(packet["received_at"]).utcoffset() is not None, "Unverified daily response")
    if not packet["rows"]:
        return None, "empty"
    row, = packet["rows"]
    require(type(row) is list and len(row) == 5 and row[:2] == [req["start_date"], req["code"]]
            and tuple(row[3:]) == flags and flags[0] == "1" and flags[1] in ("0", "1"), "Different daily flags")
    field = row[2]
    if field in ("", None):
        return None, "missing"
    require(type(field) is str and re.fullmatch(r"-?[0-9]{1,10}(?:\.[0-9]{1,10})?", field),
            "Unexpected previous close")
    d = Decimal(field) * 100
    return d, "nonpositive" if d <= 0 else "integer" if d == int(d) else "fractional"


def receipt(root, req, flags, reader=None):
    key = pin(req)
    path = root / "native" / (key + ".json.gz")
    if not path.exists():
        require(reader is not None and shutil.disk_usage(root).free > 12 * 2**30 + 10 * 2**20
                and not (root / "stopped.json").exists(), "Missing, refused or low storage")
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            doc = reader(req)
            payload = (json.dumps(doc, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
            with path.open("xb") as f:
                f.write(gzip.compress(payload, mtime=0))
            check(doc, req, flags)
        except Exception as exc:
            write_json(root / "stopped.json", dict(request=key, error=type(exc).__name__))
            raise
    raw = path.read_bytes()
    value, status = check(json.loads(gzip.decompress(raw)), req, flags)
    return value, status, sha256(raw).hexdigest()


def flags_for(home, versions, day, code):
    stamp = date.fromisoformat(day).isoformat()
    interval, = [span for span in SPANS if span[0] <= stamp <= span[1]]
    req = query(code, interval)
    data, _ = read_record(home, req, versions[pin(req)])
    return data[day]


def compare_archive(base, stages, reader=None, *, first_only=False, progress=False, save=False):
    home, root = base / HOME.name, base / AREA
    evidence = json.loads((home / "manifests/development.json").read_bytes())
    versions = evidence["responses"]
    require(pin(versions) == evidence["sha256"] == FLAGS and evidence["complete"]
            and not evidence["strategy_input_approved"], "Changed 6,180 status requests")
    hashes, data = {}, {}
    counts = Counter()
    for scope, items in stages:
        dest = root / (scope + ".json")
        provider = None if dest.exists() else reader
        require(scope == "probe" or pin(hashes) == PROBE, "Verify five previous-close responses first")
        for day, code in items:
            flags = flags_for(home, versions, day, code)
            req = task(day, code)
            value, status, version = receipt(root, req, flags, provider)
            hashes[pin(req)] = version
            data[day, code] = (value, status, flags)
            counts[status] += 1
            if progress and (len(hashes) <= 5 or len(hashes) % 50 == 0):
                print(json.dumps(dict(scope=scope, requests=len(hashes), counts=counts)), flush=True)
        result = dict(scope=SCOPE, supplier=CLIENT, earlier=PREVIOUS, source=FLAGS, receipts=pin(hashes),
                      documents=len(hashes), counts=dict(counts), strategy_input_approved=False,
                      outcomes_examined=False, holdout_locked=True)
        record = dict(result, records=dict(hashes))
        if save and not dest.exists():
            write_json(dest, record)
        require(json.loads(dest.read_bytes()) == record, "Changed previous-close receipts")
        if first_only:
            break
    return data, result


def collect(base, *, fetch=False, probe=False, progress=False):
    first, later, _ = subjects(base)
    stages = [("probe", first), ("full", later)]
    root, home = base / AREA, base / HOME.name
    complete = root / ("probe.json" if probe else "full.json")
    if fetch:
        root.mkdir(mode=0o700, exist_ok=True)
    require(root.is_dir() and (probe or (root / "probe.json").exists()), "Run probe first")
    with _command_lock(root, "one-day") as acquired:
        require(acquired, "Another comparison is active")
        if not fetch or complete.exists():
            return compare_archive(base, stages, progress=progress, first_only=probe)[1]
        require(not (root / "stopped.json").exists(), "Prior incomplete capture")
        socket.setdefaulttimeout(35)
        bs = client(home / "tools/baostock-0.9.4-py3-none-any.whl")
        from baostock.common import context
        connected(bs, context)
        try:
            return compare_archive(base, stages, resilient(bs, context), first_only=probe, progress=progress, save=True)[1]
        finally:
            if not context.default_socket.lost:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    bs.logout()


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--probe", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(collect(**vars(cli.parse_args())), sort_keys=True))
