"""One-shot, volume-only evidence for pinned C1 sessions. Offline unless explicitly requested."""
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
import subprocess

from deepstock.data.cn_panel import MAINLAND
from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_status_history import CLIENT, HOME, client, connected, resilient
from scripts.report_cn_activity_plan import ACTIVITY, CONTROL, MAX_DAYS, read_plan
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

PROBE = "540aa426332fee7913157b1fb235a0f0bcad9e81610530f788b70e307e8f9f13"
BOUNDARY = "b68901df1f3c14d645eda8f411c2a2a73c854e3b8b729ee6521c0ad2bf0b10d4"
AVAILABLE_ORDER = "57d5773b21b4877589559df42973c38a90d669ff14bec2a22ed32e5025ab23b0"
BOUNDARY_ORDER = "69cac4cbf9e690f5e53838dc91e8a589ac6c3cba9c985b8f46035ce5f706016c"
FIELDS = ["date", "time", "code", "volume"]
STAMPS = tuple(f"{x // 60:02d}{x % 60:02d}" for x in [*range(575, 691, 5), *range(785, 901, 5)])


def request(code, dates):
    require(MAINLAND.fullmatch(code) and 1 <= len(dates) <= MAX_DAYS and dates == sorted(set(dates))
            and all("2010-01-01" <= d <= "2020-12-31" and date.fromisoformat(d).isoformat() == d for d in dates),
            "Invalid development request")
    return dict(code=code[7:].lower() + "." + code[:6], fields=",".join(FIELDS),
                start_date=dates[0], end_date=dates[-1], frequency="5", adjustflag="3")


def volume(value):
    if value in ("", None):
        return None
    require(isinstance(value, str) and re.fullmatch(r"\d{1,16}(?:\.0+)?", value), "Invalid volume in shares")
    return int(Decimal(value))


def validate(packet, req, dates):
    require(packet["request"] == req and packet["status"] == "0" and packet["columns"] == FIELDS
            and packet["sdk_sha256"] == CLIENT and datetime.fromisoformat(packet["received_at"]).utcoffset() is not None
            and type(packet["rows"]) is list and len(packet["rows"]) <= 48 * len(dates), "Wrong five-minute response")
    previous = ""
    result = {d: {} for d in dates}
    for row in packet["rows"]:
        require(type(row) is list and len(row) == 4, "Wrong volume field count")
        day, clock, code, raw = row
        require(code == req["code"] and day in result and isinstance(clock, str) and
                re.fullmatch(r"\d{12}00000", clock) and clock[:8] == day.replace("-", "") and
                clock[8:12] in STAMPS and previous < clock, "Wrong date, symbol or time grid")
        previous = clock
        result[day][clock[8:12]] = volume(raw)
    return result


def read_one(root, code, dates, expected=None, *, fetch=None):
    req = request(code, dates)
    path = root / "native" / (pin(req) + ".json.gz")
    if not path.exists():
        require(fetch is not None and expected is None and shutil.disk_usage(root).free > 12 * 2**30,
                "Missing local evidence or insufficient disk")
        packet = fetch(req)
        require(packet["status"] == "0", "Five-minute request declined")
        path.parent.mkdir(exist_ok=True, parents=True)
        payload = json.dumps(packet, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n"
        temporary = path.with_suffix("." + str(os.getpid()) + ".tmp")
        with temporary.open("xb") as fp:
            fp.write(gzip.compress(payload.encode("ascii"), mtime=0))
        temporary.replace(path)
    raw = path.read_bytes()
    key = sha256(raw).hexdigest()
    require(expected is None or expected == key, "Activity response changed")
    data = validate(json.loads(gzip.decompress(raw)), req, dates)
    return data, key


def ordered(plan):
    # Contract checks consist of the first group for each combination, in the original sort order.
    sample, others, seen = [], [], set()
    kinds = {(r["symbol"], r["day"]): r["kind"] for r in plan["rows"]}
    for c, dates in plan["groups"]:
        label = c[-2:], next(kinds[c, d.replace("-", "")] for d in dates
                             if kinds[c, d.replace("-", "")] != "control")
        (others if label in seen else sample).append([c, dates])
        seen.add(label)
    return sample + others, len(sample)


def boundary(groups, plan):
    """Only the registered early/late requests and all four disputes within the published ranges."""
    kinds = {(r["symbol"], r["day"]): r["kind"] for r in plan["rows"]}
    years = {}
    later = [g for g in groups if g[1][0] >= "2019-01-02"]
    for c, dates in sorted(later, key=lambda g: (g[1][-1], g[0])):
        require(len(dates) == 1, "Unexpected recent session group")
        years.setdefault((dates[0][:4], c[-2:]), []).append([c, dates])
    result = [g for _, row in sorted(years.items()) for g in (row[0], row[-1])]
    result.extend([c, ds] for c, ds in later if kinds[c, ds[0].replace("-", "")] != "delayed_open")
    require(len(result) == 12 and pin(result) == BOUNDARY_ORDER, "Different years or security selection")
    return result


def selected(plan, scope):
    groups, size = ordered(plan)
    if scope == "probe":
        return groups[:size]
    bounds = boundary(groups, plan)
    if scope == "boundary":
        return bounds
    require(scope == "available", "Unsupported intraday scope")
    result = groups[:size] + bounds + [g for g in groups if g[1][0] >= "2020-01-03" and g not in bounds]
    require(len(result) == 137 and pin(result) == AVAILABLE_ORDER, "Changed available request set")
    return result


def prior_contracts(root, plan, scope):
    evidence = {}
    for stage, key in (("probe", PROBE), ("boundary", BOUNDARY)):
        if stage == scope:
            break
        previous = collect(root, plan, stage, None, None)
        require(previous["sha256"] == key, "Changed earlier volume evidence")
        hashes = json.loads((root / "manifests" / (stage + ".json")).read_bytes())["responses"]
        require(pin(hashes) == key and not evidence.keys() & hashes.keys(), "Overlapping contract checks")
        evidence.update(hashes)
    return evidence


def collect(root, plan, scope, revision, fetch):
    groups = selected(plan, scope)
    path = root / "manifests" / (scope + ".json")
    previous = json.loads(path.read_bytes()) if path.exists() else None
    if previous is not None:
        require(previous["sha256"] == pin(previous["responses"]) and previous["plan"] == CONTROL and
                previous["order"] == pin(groups), "Changed volume-only manifest")
        fetch = None
    require(previous or fetch, "Missing five-minute capture")
    checked = prior_contracts(root, plan, scope)
    hashes, stats = {}, Counter()
    for n, (code, dates) in enumerate(groups, 1):
        req = pin(request(code, dates))
        require(req not in hashes, "Repeated five-minute group")
        expected = previous["responses"][req] if previous else None
        if req in checked:
            require(expected is None or expected == checked[req], "Different contract observations")
            expected = checked[req]
        results, hashes[req] = read_one(root, code, dates, expected, fetch=fetch)
        for row in results.values():
            stats["days"] += 1
            stats["observations"] += len(row)
            stats["empty"] += int(not row)
            stats["blank"] += sum(x is None for x in row.values())
            stats["complete_grid"] += int(tuple(row) == STAMPS)
        if fetch and (n == 1 or n % 50 == 0 or n == len(groups)):
            progress = dict(done=n, requested=len(groups), counts=dict(stats),
                            at=datetime.now(timezone.utc).isoformat())
            write_json(root / "progress.json", progress)
            print(json.dumps(progress), flush=True)
    if scope == "available":
        require(checked.keys() <= hashes.keys(), "Unretained earlier observations")
    result = dict(scope=scope, complete=True, plan=CONTROL, order=pin(groups), sdk=CLIENT, counts=dict(stats),
                  responses=hashes, sha256=pin(hashes), strategy_input_approved=False)
    if fetch and not path.exists():
        write_json(path, dict(result, commit=revision))
    data = json.loads(path.read_bytes())
    require(re.fullmatch(r"[0-9a-f]{40}", data.pop("commit")) and data == result, "Activity manifest changed")
    return {k: v for k, v in result.items() if k != "responses"}


def main(root, daily, scope, fetch):
    plan = read_plan(root)
    if not fetch or (root / "manifests" / (scope + ".json")).exists():
        return collect(root, plan, scope, None, None)
    require(root.resolve() != daily.resolve() and scope in ("probe", "boundary", "available") and
            (daily / "manifests/development.json").is_file(), "Wait for the original daily capture")
    prior_contracts(root, plan, scope)
    project = Path(__file__).parent
    require(not subprocess.check_output(["git", "status", "--porcelain", "-uno"], cwd=project),
            "Use a clean capture revision")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=project, text=True).strip()
    os.umask(0o077)
    with _command_lock(daily, "daily-status") as acquired:
        require(acquired, "Another BaoStock capture is running")
        socket.setdefaulttimeout(35)
        bs = client(daily / "tools" / "baostock-0.9.4-py3-none-any.whl")
        from baostock.common import context
        connected(bs, context)
        try:
            return collect(root, plan, scope, revision, resilient(bs, context))
        finally:
            if not context.default_socket.lost:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    bs.logout()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ACTIVITY)
    cli.add_argument("--daily", type=Path, default=HOME)
    cli.add_argument("--scope", choices=("probe", "boundary", "available"), default="probe")
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    print(json.dumps(main(args.root, args.daily, args.scope, args.fetch), sort_keys=True))
