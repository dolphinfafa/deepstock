"""Restricted C1 evidence from the same indicator endpoint for the paired 734 development keys."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

import httpx

from deepstock.data.cn_panel import FIELDS, KIND, MAINLAND, Request, Transport
from deepstock.data.store import DataStore, digest, write_json
from deepstock.massive import load_env_value
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_turnover_controls import DEFAULT, REQUESTS, SCOPE, pairing, pin, require, schedule

FOLDER = "cn-activity-identity-20261227"
API = "daily_basic"
PREVIOUS = ["ts_code", "trade_date", "turnover_rate", "total_share", "float_share", "total_mv", "circ_mv"]
NOW = PREVIOUS + ["close", "free_share", "turnover_rate_f"]
PROBE = "cc5519f86f483d521908ab5ada64ae3f3d4d77b1c94128dd921db30ac08772ff"
FULL = "ba59c7f24c4f4c5cec76dc1b163e00846091b7a48e8f50beb8efa2e66cf66cd4"


class Indicator(Request):
    @property
    def body(self):
        return dict(super().body, fields=",".join(NOW))


def request(code, days):
    require(MAINLAND.fullmatch(code) and days == sorted(set(days)) and 1 <= len(days) <= 250
            and "20100101" <= days[0] <= days[-1] <= "20201231"
            and all(date.fromisoformat(s).strftime("%Y%m%d") == s for s in days)
            and FIELDS[API].split(",") == PREVIOUS, "Changed historical code, span or fields")
    return Indicator(API, dict(ts_code=code, start_date=days[0], end_date=days[-1]))


def parse(body, code, days):
    result = json.loads(body, parse_float=Decimal)
    status = result.get("code") if isinstance(result, dict) else None
    require(type(status) is int and status == 0, f"Indicator provider status {status if type(status) is int else 'unknown'}")
    data = result["data"]
    require(sorted(data["fields"]) == sorted(NOW) and not data.get("has_more")
            and isinstance(data["items"], list) and len(data["items"]) <= len(days), "Unknown field set or paging")
    rows = {}
    for line in data["items"]:
        require(isinstance(line, list) and len(line) == len(NOW), "Wrong row shape")
        item = dict(zip(data["fields"], line, strict=True))
        day = item["trade_date"]
        require(item["ts_code"] == code and day in days and day not in rows, "Wrong, repeated or unselected key")
        require(all(item[k] is None or (type(item[k]) in (Decimal, int) and Decimal(item[k]).is_finite())
                    for k in NOW[2:]), "Non-numeric measurement")
        rows[day] = item
    return rows


def contract(observed):
    return dict(kind=KIND, provider="Tushare", origin="provider_response", market="CN", endpoint=API,
                restricted=True, retrieved_at_utc=observed)


def evidence(root, store, code, days, reader=None):
    req = request(code, days)
    raw = root / "native" / (req.key + ".json.gz")
    stamp = root / "requests" / (req.key + ".json")
    if not stamp.exists():
        require(reader and not (root / "refused.json").exists() and shutil.disk_usage(root).free > 12 * 2**30 + 2**24,
                "Missing indicator evidence, previous refusal or low reserve")
        if not raw.exists():
            try:
                body = reader(req)
                require(len(body) < 2**20, "Unexpected response size")
                parse(body, code, days)
            except Exception as exc:
                write_json(root / "refused.json", dict(request=req.key, reason=type(exc).__name__))
                raise
            raw.parent.mkdir(exist_ok=True)
            temp = raw.with_suffix(".part")
            with temp.open("xb") as out:
                out.write(gzip.compress(body, mtime=0))
            temp.replace(raw)
        content = gzip.decompress(raw.read_bytes())
        values = parse(content, code, days)
        observed = datetime.fromtimestamp(raw.stat().st_mtime, timezone.utc).isoformat()
        entry = store.import_file(raw, contract(observed))
        require(entry["status"] == "evidence" and not entry["preview_allowed"], "Unexpected indicator version")
        write_json(stamp, dict(version=entry["id"], observed=observed, request=req.body, rows=len(values),
                               body=sha256(content).hexdigest(), raw=digest(raw), scope=SCOPE))
    doc = json.loads(stamp.read_bytes())
    item = store.get(doc["version"])
    identity = dict(source=str(raw.resolve()), sha256=digest(raw), rules=item["rules"],
                    metadata=contract(doc["observed"]), node=store.node)
    require(sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest() == item["id"] == doc["version"]
            and item["source_path"] == identity["source"] and item["contract"] == identity["metadata"]
            and item["raw_sha256"] == item["source_sha256"] == doc["raw"] == identity["sha256"]
            and item["status"] == "evidence" and not item["preview_allowed"] and item["node"] == store.node
            and item["provider"] == "Tushare" and item["market"] == "CN" and doc["request"] == req.body
            and doc["scope"] == SCOPE and datetime.fromisoformat(doc["observed"]).utcoffset() is not None,
            "Changed activity evidence")
    content = gzip.decompress(store.verified_path(item, "raw").read_bytes())
    values = parse(content, code, days)
    require(sha256(content).hexdigest() == doc["body"] and len(values) == doc["rows"], "Different daily values")
    return values, pin(doc)


def collect(base, *, fetch=False, probe=False, progress=False):
    pairs, calendar = pairing(base)
    requests = schedule(calendar, pairs)
    require(pin(requests) == REQUESTS, "Different selected days")
    root = base / FOLDER
    if fetch:
        root.mkdir(mode=0o700, exist_ok=True)
    require(root.is_dir() and (probe or (root / "probe.json").is_file()), "Verify initial requests first")
    store, versions, results = DataStore(root), {}, {}
    with _command_lock(root, "capture") as acquired, httpx.Client(follow_redirects=False) as http:
        require(acquired, "Simultaneous control check")
        transport = None
        for label, batch in zip(("probe", "all"), requests, strict=True):
            dest = root / (label + ".json")
            fresh = fetch and not dest.exists()
            if fresh and transport is None:
                require(not (root / "refused.json").exists(), "Prior refusal")
                token = os.environ.get("TUSHARE_TOKEN") or load_env_value(str(base.parents[1] / ".env"), "TUSHARE_TOKEN")
                transport = Transport(token or "", http, interval=1.0)
            for code, days in batch:
                values, stamp = evidence(root, store, code, days, transport if fresh else None)
                versions[request(code, days).key] = stamp
                for day in days:
                    require((day, code) not in results, "Repeated activity request")
                    results[day, code] = values.get(day)
                if progress and (len(versions) <= 12 or len(versions) % 30 == 0):
                    print(json.dumps(dict(requests=len(versions), observations=len(results))), flush=True)
            out = dict(requests=len(versions), selected=len(results), absent=sum(v is None for v in results.values()),
                       proof=pin(versions), keys=REQUESTS, strategy_input_approved=False,
                       outcomes_examined=False, holdout_locked=True)
            packet = dict(out, observations=dict(versions))
            if fresh:
                write_json(dest, packet)
            require(json.loads(dest.read_bytes()) == packet, "Changed activity register")
            require(out["proof"] == (PROBE if label == "probe" else FULL), "Different response versions")
            if probe:
                break
    return results, out


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--probe", action="store_true")
    print(json.dumps(collect(**vars(cli.parse_args()))[1], sort_keys=True))
