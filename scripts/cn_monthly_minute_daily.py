"""Read the checked second daily volume source on the original monthly C1 dates only."""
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
import shutil
import socket

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_activity import volume
from scripts.capture_cn_control_daily import FINAL, collect as supplement
from scripts.capture_cn_status_history import CLIENT, HOME, client, connected, fetcher
from scripts.capture_cn_turnover_controls import PINS, batches, flags_for, pairing, task
from scripts.report_cn_activity_plan import sequences
from scripts.report_cn_monthly_minute_volume import (
    BASE, DATES, PROOF as COMPARISON, SAFETY, STORE, WIDTHS, load, pin, received, require, selected,
)


FIELDS = ["date", "code", "volume", "adjustflag", "tradestatus", "isST"]
PILOT = [["600039.SH", ["20120803", "20120806"]], ["000004.SZ", ["20120705", "20120706"]]]
PLAN = "f6b0ff5d11b11e374fbeff3fd4e7955487b470204159da74a6188fe6fa194bde"
PROOFS = {True: "bef7994860ba912e2d12cd6664613ddc02ce06b286f85a5c5e07f39ce58fe378", False: "c95b26ac5b09ccbc4cb32517da00ce14303bb858754e2f3faaf5f100b3558ce7"}
LIMIT = 2**20


def query(code, dates):
    return dict(task(code, dates), fields=",".join(FIELDS))


def plan(base):
    records, cases, paired = selected(base)
    scope = cases | paired.keys()
    pairs, days = pairing(base)
    original, stamp = batches(base, pairs, days)
    other, receipt = supplement(base)
    require(pin(receipt) == FINAL and len(original) == 734 and len(other) == 997 and not original.keys() & other.keys()
            and all((d, c) not in original and (d, c) not in other for c, d in scope),
            "Existing daily observation or changed supplemental data")
    require(len(scope) == 576 and all(days[records[k]["session"]] == k[1] for k in scope), "Wrong daily calendar")
    groups = [[c, [x.replace("-", "") for x in dates]] for c, dates in sequences([records[k] for k in scope])]
    jobs = PILOT + [group for group in groups if group not in PILOT]
    require(all(group in groups and paired.get((group[0], group[1][0])) == group[1][1] for group in PILOT)
            and sum(len(dates) for _, dates in jobs) == len(scope)
            and {(s, d) for s, dates in jobs for d in dates} == scope, "Inexact original request union")
    home = base / HOME.name
    history = json.loads((home / "manifests/development.json").read_bytes())
    require(history["complete"] and pin(history["responses"]) == history["sha256"] == PINS["development"]
            and not history["strategy_input_approved"], "Changed status evidence")
    flags = {(s, d): flags_for(home, history["responses"], d, s) for s, d in scope}
    require(all(state in (("1", "0"), ("1", "1")) for state in flags.values()), "Unverified trading status")
    packet = dict(host="server", inputs=[DATES, COMPARISON, CLIENT, PINS["development"], FINAL, pin(stamp)],
                  calls=[dict(request=query(s, dates), dates=dates, symbol=s,
                              checks=[list(flags[s, d]) for d in dates]) for s, dates in jobs], **SAFETY)
    return packet, {k: records[k] for k in scope}, cases, paired


def verify(data, block):
    req, symbol, dates = block["request"], block["symbol"], block["dates"]
    received_at = datetime.fromisoformat(data["received_at"])
    require(req == query(symbol, dates) and data["request"] == req and data["columns"] == FIELDS
            and data["sdk_sha256"] == CLIENT and data["status"] == "0" and received_at.utcoffset() is not None
            and type(data["rows"]) is list and len(data["rows"]) <= len(dates), "Unexpected response contract")
    checks = dict(zip(dates, block["checks"], strict=True))
    result = {}
    for row in data["rows"]:
        require(type(row) is list and len(row) == len(FIELDS) and row[1] == req["code"]
                and row[3] == "3" and row[4] == "1", "Incorrect symbol, adjustment or status")
        d = row[0].replace("-", "")
        require(d in checks and d not in result and date.fromisoformat(d).isoformat() == row[0]
                and row[4:] == checks[d], "Wrong day or historical flags")
        result[d] = volume(row[2])
    require(list(result) == sorted(result), "Unordered daily observations")
    return {d: ("absent" if d not in result else "empty" if result[d] is None else "zero" if result[d] == 0
                else "observed", result.get(d)) for d in dates}


def exclusive(path, value):
    with path.open("x", encoding="ascii") as out:
        json.dump(value, out, sort_keys=True)


def now():
    return datetime.now(timezone.utc).isoformat()


def read_one(root, block, fetch=None):
    req = block["request"]
    key = pin(req)
    directory = root / key
    if not directory.exists():
        require(fetch is not None and not (root / "stopped.json").exists()
                and shutil.disk_usage(root).free > 12*2**30+64*2**20, "Missing source, earlier stop or low space")
        directory.mkdir(exist_ok=False)
        exclusive(directory / "attempt.json", dict(key=key, start=now(), scope=PLAN))
        try:
            data = fetch(req)
            raw = json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
            require(len(raw) <= LIMIT, "Oversized observation")
            with (directory / "response.json.gz").open("xb") as out:
                out.write(gzip.compress(raw, mtime=0))
            verify(data, block)
        except Exception as error:
            exclusive(root / "stopped.json", dict(key=key, at=now(), error=type(error).__name__))
            raise
    attempt = json.loads((directory / "attempt.json").read_bytes())
    raw = (directory / "response.json.gz").read_bytes()
    data = json.loads(gzip.decompress(raw))
    rows = verify(data, block)
    started = datetime.fromisoformat(attempt["start"])
    require(attempt["key"] == key and attempt["scope"] == PLAN and started.utcoffset() is not None
            and started <= datetime.fromisoformat(data["received_at"]), "Changed observation time")
    return rows, dict(request=key, start=attempt["start"], received=data["received_at"], hash=sha256(raw).hexdigest())


def compare(original, minute, value):
    status, shares = value
    daily = Decimal(original["daily_shares"])
    require(original["day"] == minute["day"] and daily.is_finite() and daily == int(daily) > 0,
            "Invalid original day or quantity")
    evidence = pin([original["symbol"], original["day"], shares]) if shares is not None else None
    observed = "total" in minute
    primary = minute.get("total") == pin([original["symbol"], original["day"], int(daily)]) if observed else None
    category = ("missing" if not observed else "partial" if minute["grid"] != "complete" else
                "full_agree" if primary else "full_differ")
    return dict(status=status, category=category, evidence=evidence,
                daily=shares == daily if shares is not None else None,
                minute=minute["total"] == evidence if observed and shares is not None else None)


def inspect(base, first, fetch=None, progress=False):
    packet, rows, cases, paired = plan(base)
    require(pin(packet) == PLAN and len(packet["calls"]) == 305 and type(first) is bool, "Changed daily requests")
    root = base / STORE.name / "daily"
    calls = packet["calls"][:2] if first else packet["calls"]
    minute = {(item["symbol"], r["day"]): r for item in received(base)["records"] for r in item["observations"]}
    prior = load(base / STORE.name / "comparison", COMPARISON)
    old = {(r["symbol"], r["day"]): r for r in prior["records"]}
    require(not (root / "stopped.json").exists(), "Earlier daily stop")
    versions, results = [], []
    for block in calls:
        symbol = block["symbol"]
        group, version = read_one(root, block, fetch)
        start = datetime.fromisoformat(version["start"])
        require(not versions or (start - datetime.fromisoformat(versions[-1]["start"])).total_seconds() >= 1
                and start >= datetime.fromisoformat(versions[-1]["received"]), "Unexpected daily cadence")
        versions.append(version)
        for day, value in group.items():
            key = symbol, day
            main = key in cases
            slot = rows[symbol, paired[key]]["slot"] if not main else rows[key]["slot"]
            result = compare(rows[key], minute[key], value)
            require((old[key]["main"], old[key]["control"]) == (main, not main)
                    and old[key]["evidence"] == pin(minute[key]) and old[key]["earlier"] == pin(rows[key]),
                    "Changed minute or daily comparison")
            results.append(dict(symbol=symbol, day=day, main=main, focus=slot in WIDTHS[:2], slot=slot, **result))
        if progress and (len(versions) <= 2 or len(versions) % 40 == 0):
            print("verified", len(versions), "dates", len(results), flush=True)
    require(len(results) == (4 if first else 576), "Missing daily request")
    if not first:
        require({p.name for p in root.iterdir()} == {r["request"] for r in versions}, "Other daily capture")
        pilot = load(root.parent / "daily-audit", PROOFS[True])
        require(pilot["records"] == results[:4] and pilot["receipts"] == versions[:2], "Different initial receipts")
    return dict(host="server", first=first, inputs=[PLAN, COMPARISON], records=results, receipts=versions, **SAFETY)


def collect(base, *, first, approval):
    require(approval == (PLAN, first, 2 if first else 305) and os.name == "posix" and type(first) is bool
            and base.resolve() == Path(os.environ.get("prod", "")).resolve() / "artifacts/research",
            "Wrong storage or acquisition scope")
    home, root = base / HOME.name, base / STORE.name / "daily"
    os.umask(0o077)
    with _command_lock(home, "daily-status") as locked:
        require(locked and pin(plan(base)[0]) == PLAN, "Busy or changed plan")
        if first:
            root.mkdir(exist_ok=False)
        else:
            pilot = inspect(base, True)
            require(pin(pilot) == PROOFS[True] and len(list(root.iterdir())) == 2
                    and all(r["daily"] and r["status"] == "observed" for r in pilot["records"]),
                    "Unconfirmed initial daily check")
        socket.setdefaulttimeout(35)
        bs = client(home / "tools/baostock-0.9.4-py3-none-any.whl")
        from baostock.common import context
        session = connected(bs, context)
        read = fetcher(bs)

        def once(req):
            response = read(req)
            require(not session.lost, "Partial daily response")
            return response

        try:
            return inspect(base, first, once, True)
        finally:
            if not session.lost:
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                    bs.logout()


def counts(data):
    rows = data["records"]
    groups = {}
    for k, main in (("monthly", True), ("ordinary", False)):
        for priority in (False, True):
            group = [r for r in rows if r["main"] == main and (not priority or r["focus"])]
            groups[k+("_focus" if priority else "")] = dict(total=len(group), status=Counter(r["status"] for r in group),
                grid=Counter(r["category"] for r in group), daily=sum(r["daily"] is True for r in group),
                minute=sum(r["minute"] is True for r in group),
                differences=Counter(r["category"] for r in group if r["daily"] is False),
                alternate=Counter(r["category"] for r in group if r["minute"] is True and r["daily"] is False))
    return groups


def report(base=BASE, *, first=False, save=False):
    data = inspect(base, first)
    require(pin(data) == PROOFS[first], "Different monthly daily history")
    if save:
        persist(base / STORE.name / "daily-audit", data)
    return dict(proof=pin(data), calls=len(data["receipts"]), counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--first", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
