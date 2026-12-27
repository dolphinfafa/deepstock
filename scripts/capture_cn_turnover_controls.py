"""Second distributor checks on dated development activity and one calendar control per observation."""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import defaultdict
import contextlib
from datetime import date, datetime
import gzip
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket

import numpy as np

from deepstock.data.cn_panel import MAINLAND
from deepstock.data.store import write_json
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_preclose import flags_for
from scripts.capture_cn_status_history import CLIENT, HOME, client, connected, resilient
from scripts.report_cn_turnover_windows import (
    AREA, BAR_KEY, BASIC, BASIC_KEY, DAILY_PIN, DEFAULT, FLOAT, HALT_CONFLICT, PINS, POSITIVE, QUOTE_CONFLICT,
    RATE, REGISTER, TOTAL, ZERO, control_summary, pin, pinned_sessions, require, scan,
)

SCOPE = "3249403810bae84d0878495b00b2c9cb0d7a79b1a219fd4769b9b1f7787dc2e1"
REQUESTS = "a468f62e322e7e91d54bf6c5bf93b6da8f33a7723eb748baa4df25dd7a8ea604"
CHECK = "40a121d50d58ef7e96e48501d60c68f95f36b284382cc3e45901bafa5b771a9e"
FIELDS = ["date", "code", "close", "volume", "turn", "adjustflag", "tradestatus", "isST"]
CASES = "b46731453432f37adc50de8d1ce5fb3a67d386dd8d641d2d5c62175545582b95"


def kind(state, flags):
    if state in (HALT_CONFLICT, QUOTE_CONFLICT):
        return None
    if state == ZERO:
        return "zero"
    if state == BASIC:
        return "invalid"
    if flags & (BAR_KEY | BASIC_KEY):
        return "renumbered"
    require(state == POSITIVE and flags & (RATE | FLOAT | TOTAL), "Wrong activity controls")
    if flags & RATE:
        return "both" if flags & (FLOAT | TOTAL) else "rate"
    return "capitalization"


def match(cases, choices):
    groups = {k: sorted(c for c in choices if c.endswith(k)) for k in (".SZ", ".SH")}
    require(not cases.keys() & choices, "Case cannot also be a control")
    rows = []
    for case in sorted(cases):
        remaining = groups[case[-3:]]
        require(remaining, "Missing control on exchange")
        other = remaining.pop(bisect_right(remaining, case) % len(remaining))
        rows.append([cases[case], case, other])
    return rows


def controls(daylist, axis, states, flags, exceptions):
    require(pin(control_summary(daylist, axis, states, flags)) == DAILY_PIN and pin(exceptions) == CASES,
            "Changed original inputs")
    byday = defaultdict(dict)
    for day, key, state, bits in exceptions:
        label = kind(state, bits)
        if label:
            code = exchange_symbol(key, day)
            require(code not in byday[day], "Overlapping investigation")
            byday[day][code] = label
    records = []
    for day, cases in sorted(byday.items()):
        i = daylist.index(day)
        ok = (states[i] == POSITIVE) & (flags[i] == 0)
        choices = {exchange_symbol(axis[j][0], day) for j in np.flatnonzero(ok)}
        require(len(choices) == int(ok.sum()), "Ambiguous comparison symbol")
        records.extend([[day, *r] for r in match(cases, choices)])
    return dict(records=records, register=REGISTER, daily=DAILY_PIN, exceptions=CASES,
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


def schedule(days, pairs):
    positions = {d: i for i, d in enumerate(days)}
    blocks, first, all_keys = defaultdict(list), {}, set()
    for day, label, case, peer in pairs:
        first.setdefault(label, [(day, case), (day, peer)])
        for code in (case, peer):
            key = day, code
            require(key not in all_keys and day in positions and code[-3:] == peer[-3:] and MAINLAND.fullmatch(code)
                    and "20100101" <= day <= "20201231", "Bad source key")
            all_keys.add(key)
            groups = blocks[code]
            if not groups or positions[day] != positions[groups[-1][-1]] + 1:
                groups.append([])
            groups[-1].append(day)
    early = {k for entries in first.values() for k in entries}
    start, later = [], []
    for code, intervals in sorted(blocks.items()):
        for part in intervals:
            for is_probe in (True, False):
                items = [d for d in part if ((d, code) in early) == is_probe]
                pieces = []
                for d in items:
                    if not pieces or positions[d] != positions[pieces[-1][-1]] + 1:
                        pieces.append([])
                    pieces[-1].append(d)
                for piece in pieces:
                    (start if is_probe else later).append([code, piece])
    require({(day, code) for code, span in start + later for day in span} == all_keys, "Changed request set")
    return start, later


def pairing(base, *, build=False):
    root = base / AREA
    data = json.loads(gzip.decompress((root / "review" / (REGISTER + ".json.gz")).read_bytes()))
    require(pin(data) == REGISTER and pin(data["exceptions"]) == CASES, "Changed source evidence")
    if build:
        require(persist(root / "controls", controls(*scan(base), data["exceptions"])) == SCOPE, "Wrong controls")
    filed = json.loads(gzip.decompress((root / "controls" / (SCOPE + ".json.gz")).read_bytes()))
    require(pin(filed) == SCOPE and filed["register"] == REGISTER and filed["holdout_locked"]
            and not filed["strategy_input_approved"], "Changed control pairs")
    _, days, _, _ = pinned_sessions(base / DEFAULT.name)
    return filed["records"], days


def task(code, days):
    require(days and days == sorted(set(days)) and "20100101" <= days[0] <= days[-1] <= "20201231"
            and MAINLAND.fullmatch(code), "Bad daily activity request")
    return dict(code=code[7:].lower() + "." + code[:6], fields=",".join(FIELDS), frequency="d", adjustflag="3",
                start_date=date.fromisoformat(days[0]).isoformat(), end_date=date.fromisoformat(days[-1]).isoformat())


def verified(doc, req, dates, original):
    require(doc["status"] == "0" and doc["sdk_sha256"] == CLIENT and doc["columns"] == FIELDS
            and doc["request"] == req and type(doc["rows"]) is list and len(doc["rows"]) <= len(dates)
            and datetime.fromisoformat(doc["received_at"]).utcoffset() is not None, "Changed second daily source")
    result = {}
    for row in doc["rows"]:
        require(type(row) is list and len(row) == len(FIELDS) and row[1] == req["code"] and row[5] == "3",
                "Bad daily observation")
        d = row[0].replace("-", "")
        require(d in dates and d not in result and date.fromisoformat(d).isoformat() == row[0]
                and tuple(row[6:]) == original[d] and row[6] == "1", "Wrong date or historical flags")
        require(all(x in (None, "") or (type(x) is str and re.fullmatch(r"[0-9]{1,16}(?:\.[0-9]{1,12})?", x))
                    for x in row[2:5]), "Unexpected data type")
        result[d] = row[2:5]
    require(list(result) == sorted(result), "Unordered duplicate history")
    return {d: result.get(d) for d in dates}


def one(root, req, dates, baseline, fetch=None):
    path = root / "public" / (pin(req) + ".json.gz")
    if not path.exists():
        require(fetch and not (root / "stopped.json").exists()
                and shutil.disk_usage(root).free > 12 * 2**30 + 10 * 2**20, "Missing, refused or low space")
        path.parent.mkdir(exist_ok=True)
        try:
            packet = fetch(req)
            raw = json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
            with path.open("xb") as fp:
                fp.write(gzip.compress(raw, mtime=0))
        except Exception as error:
            write_json(root / "stopped.json", dict(request=pin(req), error=type(error).__name__))
            raise
    raw = path.read_bytes()
    return verified(json.loads(gzip.decompress(raw)), req, dates, baseline), sha256(raw).hexdigest()


def batches(base, pairs, days, probe=False, reader=None, progress=False):
    root, home = base / AREA, base / HOME.name
    flags = json.loads((home / "manifests/development.json").read_bytes())
    require(flags["complete"] and pin(flags["responses"]) == flags["sha256"] == PINS["development"]
            and not flags["strategy_input_approved"], "Changed historical flags")
    first, rest = schedule(days, pairs)
    require(pin([first, rest]) == REQUESTS and len(pairs) == 367, "Different daily sample")
    hashes, records = {}, {}
    for label, batch in (("probe", first), ("full", rest)):
        dest = root / (label + ".json")
        if label == "full":
            require(pin(hashes) == CHECK, "Recheck the probe before continuing")
        for code, dates in batch:
            original = {d: flags_for(home, flags["responses"], d, code) for d in dates}
            req = task(code, dates)
            subset, version = one(root, req, dates, original, None if dest.exists() else reader)
            hashes[pin(req)] = version
            for d, item in subset.items():
                require((d, code) not in records, "Repeated activity check")
                records[d, code] = item
            if progress and (len(hashes) <= 12 or len(hashes) % 25 == 0):
                print(json.dumps(dict(requests=len(hashes), dates=len(records))), flush=True)
        stamp = dict(scope=SCOPE, requests=REQUESTS, probe=label == "probe", sdk=CLIENT,
                     versions=pin(hashes), observations=len(records), count=len(hashes),
                     missing=sum(r is None for r in records.values()),
                     blanks=sum(r is not None and not all(r) for r in records.values()),
                     strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)
        doc = dict(stamp, raw=dict(hashes))
        if reader and not dest.exists():
            write_json(dest, doc)
        require(json.loads(dest.read_bytes()) == doc, "Changed second-source receipts")
        if probe:
            break
    return records, stamp


def collect(base, *, build=False, fetch=False, probe=False, progress=False):
    pairs, days = pairing(base, build=build)
    home, root = base / HOME.name, base / AREA
    dest = root / ("probe.json" if probe else "full.json")
    require(probe or (root / "probe.json").exists(), "Verify probe status first")
    if not fetch or dest.exists():
        return batches(base, pairs, days, probe=probe, progress=progress)[1]
    with _command_lock(home, "daily-status") as acquired:
        require(acquired and not (root / "stopped.json").exists(), "Blocked or simultaneous status access")
        socket.setdefaulttimeout(35)
        bs = client(home / "tools/baostock-0.9.4-py3-none-any.whl")
        from baostock.common import context
        connected(bs, context)
        try:
            return batches(base, pairs, days, probe=probe, reader=resilient(bs, context), progress=progress)[1]
        finally:
            if not context.default_socket.lost:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    bs.logout()


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--build", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--probe", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(collect(**vars(cli.parse_args())), sort_keys=True))
