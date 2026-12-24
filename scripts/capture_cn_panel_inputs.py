"""One-shot, resumable CN input collection. No strategy, prices-to-returns or trading step."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import httpx

from deepstock.data.cn_panel import Archive, DAILY, MAINLAND, Request, Transport
from deepstock.data.store import DataQualityError, ROOT, write_json
from deepstock.massive import load_env_value


DEFAULT = ROOT / "artifacts/research/cn-monthly-inputs-v1"
WINDOWS = {"development": ("20100101", "20201231"), "sealed": ("20210101", "20261130")}
ANCHORS = ("20110131", "20120131", "20151231", "20201231")


def reference(archive, scope):
    start, end = WINDOWS[scope]
    versions = {}
    def read(api, **params):
        request = Request(api, params)
        rows, versions[request.key] = archive.read(request)
        return rows

    days = {}
    for market in ("SSE", "SZSE"):
        rows = read("trade_cal", exchange=market, start_date=start, end_date=end)
        dates = {r["cal_date"] for r in rows}
        expected = (datetime.strptime(end, "%Y%m%d") - datetime.strptime(start, "%Y%m%d")).days + 1
        if (len(dates) != len(rows) or len(rows) != expected or min(dates) != start or max(dates) != end
                or any(str(r["is_open"]) not in ("0", "1") for r in rows)):
            raise DataQualityError(f"{market} calendar is incomplete")
        days[market] = sorted(r["cal_date"] for r in rows if str(r["is_open"]) == "1")
    if not days["SSE"] or days["SSE"] != days["SZSE"]:
        raise DataQualityError("Exchange session calendars differ")
    master = []
    for status in ("L", "D", "P", "G"):
        master += read("stock_basic", list_status=status)
    names = [r for r in master if MAINLAND.fullmatch(r["ts_code"])]
    if any(not r["list_date"] for r in names):
        raise DataQualityError("Missing mainland listing date")
    names = [r for r in names if r["list_date"] <= end and (r["delist_date"] or "99991231") >= start]
    if not names or len({r["ts_code"] for r in names}) != len(names):
        raise DataQualityError("Missing or ambiguous mainland security identities")
    return days["SSE"], sorted(names, key=lambda r: r["ts_code"]), versions


def requests_for(stage, scope, days, names):
    first, last = WINDOWS[scope]
    if stage in ("anchors", "sessions"):
        for day in days:
            if stage == "anchors" and day not in ANCHORS:
                continue
            for endpoint in DAILY:
                yield Request(endpoint, {"trade_date": day})
    if stage in ("anchors", "issuers"):
        wanted = {"600000.SH", "000001.SZ", "600519.SH"}
        for r in names:
            symbol = r["ts_code"]
            if stage == "anchors" and symbol not in wanted:
                continue
            yield Request("namechange", {"ts_code": symbol})
            yield Request("income", {"ts_code": symbol, "start_date": first, "end_date": last})


def collect(archive: Archive, scope: str, stage: str, *, commit: str):
    days, names, versions = reference(archive, scope)
    root = archive.root / "manifests" / scope
    report = root / (stage + ".json")
    jobs = list(requests_for(stage, scope, days, names))
    if not jobs:
        raise DataQualityError("No requests in scope")
    started = time.monotonic()
    def status(i, complete):
        return {"stage": stage, "scope": scope, "calendar_sessions": len(days), "mainland_listings": len(names),
                "delisted": sum(bool(r["delist_date"] and r["delist_date"] <= WINDOWS[scope][1]) for r in names),
                "checked": i, "total": len(jobs), "downloaded": archive.downloaded, "reused": archive.reused,
                "elapsed_seconds": round(time.monotonic() - started), "commit": commit,
                "complete": complete, "strategy_input_approved": False,
                "updated_at_utc": datetime.now(timezone.utc).isoformat()}
    for i, req in enumerate(jobs, 1):
        _, versions[req.key] = archive.read(req)
        if i == 1 or i % 50 == 0 or i == len(jobs):
            progress = status(i, False)
            write_json(root / (stage + "-progress.json"), progress)
            print(json.dumps(progress), flush=True)
    fingerprint = hashlib.sha256(json.dumps(versions, sort_keys=True).encode()).hexdigest()
    result = {**status(len(jobs), True), "versions_sha256": fingerprint}
    if report.exists():
        existing = json.loads(report.read_bytes())
        if existing["versions"] != versions or existing["versions_sha256"] != fingerprint:
            raise DataQualityError("Completed capture manifest differs")
    else:
        write_json(report, {**result, "versions": versions})
    write_json(root / (stage + "-progress.json"), result)
    return result


def main(argv=None):
    from deepstock.strategies.cn.auction.forward import _command_lock

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("anchors", "issuers", "sessions"), required=True)
    parser.add_argument("--scope", choices=tuple(WINDOWS), default="development")
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    if args.scope == "sealed" and args.stage == "anchors":
        parser.error("Anchor probes use development sessions only")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT):
        raise DataQualityError("Require a clean revision for CN input collection")
    args.root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _command_lock(args.root, "panel-inputs") as acquired, httpx.Client() as http:
        if not acquired:
            raise DataQualityError("A CN capture is already active")
        token = None if args.offline else os.environ.get("TUSHARE_TOKEN") or load_env_value(str(ROOT / ".env"), "TUSHARE_TOKEN")
        transport = None if args.offline else Transport(token or "", http)
        archive = Archive(args.root, transport, min_free_bytes=12 * 1024**3)
        result = collect(archive, args.scope, args.stage, commit=commit)
        print(json.dumps(result), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
