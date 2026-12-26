"""Separate restricted receipts for the previous close printed by the existing limit endpoint."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

import httpx

from deepstock.data.cn_panel import CAPS, FIELDS, KIND, Request, Transport
from deepstock.data.store import DataStore, digest, write_json
from deepstock.massive import load_env_value
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_band_precision import ISSUES, SESSION_SHA, calendar_slots, pin, pinned_sessions, require
from scripts.report_cn_band_references import FIXED, TAGS

AREA = "cn-limit-price-pairs-20261227"
SCOPE = "3616a0534b0f3a68778c7e76fc0a72a5d1dfc77bbaa97399fd17478e07523a87"
PROBE = "8d1ce353b96d2b7201910ad58b25b3d9804d2231dc7e5b4c284cdddc9a18bd09"
FIRST = ["20100105", "20110503", "20110613", "20141205", "20200817", "20201231"]
API = "stk_limit"
BASE = ("ts_code", "trade_date", "up_limit", "down_limit")
RESERVE = 12 * 2**30 + 20 * 2**20


class Paired(Request):
    @property
    def body(self):
        return dict(super().body, fields=",".join((*BASE, "pre_close")))


def request(day):
    require(len(day) == 8 and "20100101" <= day <= "20201231" and day.isdigit()
            and date.fromisoformat(day).strftime("%Y%m%d") == day and FIELDS[API] == ",".join(BASE),
            "Only original development dates")
    return Paired(API, {"trade_date": day})


def plan(base):
    packet = json.loads(gzip.decompress((base / ISSUES / "bands" / (FIXED + ".json.gz")).read_bytes()))
    require(pin(packet) == FIXED and packet["base"] == SESSION_SHA and packet["holdout_locked"]
            and not packet["outcomes_examined"] and not packet["strategy_input_approved"], "Changed original study")
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    records = packet["records"]
    special = [r[0] for r in records if r[2] in TAGS]
    outside = [r[0] for r in records if r[3] in ("above", "below")]
    ends = {days[i] for i, scope in calendar_slots(days).items() if scope == "month_end"}
    listings = [n["list_date"] for n in names if n["list_date"] in days]
    selected = sorted(set(special + outside + listings) | ends)
    require(len(special) == 349 and len(outside) == 395 and len(ends) == 108 and len(listings) == 1426
            and len(selected) == 1045 and pin(selected) == SCOPE and set(FIRST) <= set(selected) <= set(days),
            "Different limit study scope")
    return (FIRST, sorted(set(selected) - set(FIRST))), (base / DEFAULT.name, read), records


def parse(payload, day, *, extended):
    value = json.loads(payload, parse_float=Decimal)
    status = value.get("code") if isinstance(value, dict) else None
    require(type(status) is int and status == 0 and isinstance(value.get("data"), dict),
            f"Limit response status {status if type(status) is int else 'unknown'}")
    data = value["data"]
    fields = list(BASE) + (["pre_close"] if extended else [])
    require(not data.get("has_more") and isinstance(data.get("fields"), list)
            and all(isinstance(f, str) for f in data["fields"]) and sorted(data["fields"]) == sorted(fields)
            and isinstance(data.get("items"), list) and 0 < len(data["items"]) < CAPS[API], "Invalid limit fields")
    rows = []
    for values in data["items"]:
        require(isinstance(values, list) and len(values) == len(fields), "Incomplete limit columns")
        row = dict(zip(data["fields"], values, strict=True))
        require(isinstance(row["ts_code"], str) and row["ts_code"] and row["trade_date"] == day,
                "Unexpected session or identifier")
        for key in fields[2:]:
            v = row[key]
            require(v is None or (type(v) in (int, Decimal) and Decimal(v).is_finite()), "Invalid numeric field")
        rows.append(row)
    return rows


def identity(rows):
    return Counter(tuple(r[k] for k in BASE) for r in rows)


def original(day, inputs):
    path, read = inputs
    req = Request(API, {"trade_date": day})
    prior = read(day, API)
    receipt = json.loads((path / "requests" / API / (req.key + ".json")).read_bytes())
    raw = path / "native" / API / (req.key + ".json.gz")
    payload = gzip.decompress(raw.read_bytes())
    require(receipt["request"] == req.body and digest(raw) == receipt["raw_sha256"]
            and sha256(payload).hexdigest() == receipt["response_sha256"], "Changed primary limit receipt")
    rows = parse(payload, day, extended=False)
    require(receipt["rows"] == len(rows) == len(prior), "Different original row count")
    return rows, receipt["version"]


def checked(root, store, inputs, day, fetch=None):
    req = request(day)
    rows, parent = original(day, inputs)
    raw = root / "native" / (req.key + ".json.gz")
    path = root / "requests" / (req.key + ".json")
    if not path.exists():
        require(fetch is not None and not (root / "refused.json").exists(), "No unverified or refused fetch")
        require(shutil.disk_usage(root).free > RESERVE, "Insufficient free reserve")
        if not raw.exists():
            payload = None
            try:
                payload = fetch(req)
                require(len(payload) < 2**21, "Unexpected band response size")
                fresh = parse(payload, day, extended=True)
                require(identity(fresh) == identity(rows), "Extended data differ from the previous limit pairs")
            except (ValueError, KeyError, TypeError, httpx.HTTPError):
                write_json(root / "refused.json", dict(request=req.key, received_at=datetime.now(timezone.utc).isoformat(),
                                                      body_sha256=sha256(payload).hexdigest() if payload else None))
                raise
            raw.parent.mkdir(parents=True, exist_ok=True)
            temp = raw.with_suffix(".part")
            with temp.open("xb") as stream:
                stream.write(gzip.compress(payload, compresslevel=4, mtime=0))
            temp.replace(raw)
        payload = gzip.decompress(raw.read_bytes())
        require(identity(parse(payload, day, extended=True)) == identity(rows), "Unverified partial response")
        observed = datetime.fromtimestamp(raw.stat().st_mtime, timezone.utc).isoformat()
        meta = dict(kind=KIND, provider="Tushare", origin="provider_response", market="CN",
                    endpoint=API, restricted=True, retrieved_at_utc=observed)
        tag = store.import_file(raw, meta)
        require(tag["status"] == "evidence" and not tag["preview_allowed"], "Restricted capture failed")
        write_json(path, dict(version=tag["id"], request=req.body, base=parent, observed=observed, rows=len(rows),
                              raw_sha256=digest(raw), response_sha256=sha256(payload).hexdigest()))
    ref = json.loads(path.read_bytes())
    item = store.get(ref["version"])
    base_contract = dict(source=str(raw.resolve()), sha256=digest(raw), rules=item["rules"],
                         metadata=item["contract"], node=item["node"])
    require(sha256(json.dumps(base_contract, sort_keys=True).encode()).hexdigest() == item["id"]
            and ref["base"] == parent and ref["request"] == req.body and ref["rows"] == len(rows)
            and item["id"] == ref["version"] and item["source_path"] == str(raw.resolve())
            and item["raw_sha256"] == item["source_sha256"] == ref["raw_sha256"] == digest(raw)
            and item["node"] == store.node and item["provider"] == "Tushare" and item["market"] == "CN"
            and item["contract"] == dict(kind=KIND, provider="Tushare", origin="provider_response", market="CN",
                                         endpoint=API, restricted=True, retrieved_at_utc=ref["observed"])
            and datetime.fromisoformat(ref["observed"]).tzinfo and item["status"] == "evidence"
            and item["preview_allowed"] is False, "Changed limit manifest")
    payload = gzip.decompress(store.verified_path(item, "raw").read_bytes())
    require(sha256(payload).hexdigest() == ref["response_sha256"], "Changed native band observations")
    data = parse(payload, day, extended=True)
    require(identity(data) == identity(rows), "Different original observations")
    return data, pin(ref)


def collect(base, *, fetch=False, probe=False, progress=False):
    parts, inputs, _ = plan(base)
    root = base / AREA
    if fetch:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(root.is_dir(), "Missing paired receipts")
    store = DataStore(root)
    refs, counts = {}, Counter()
    result = {}
    with _command_lock(root, "pairs") as acquired, httpx.Client(follow_redirects=False) as http:
        require(acquired, "Limit checks already running")
        client = None
        if fetch and not (root / "all.json").exists():
            require(not (root / "refused.json").exists(), "Previous limit response refused")
            token = os.environ.get("TUSHARE_TOKEN") or load_env_value(str(base.parents[1] / ".env"), "TUSHARE_TOKEN")
            client = Transport(token or "", http, interval=1.0)
        for stage, days in zip(("probe", "all"), parts, strict=True):
            path = root / (stage + ".json")
            require(stage != "probe" or probe or path.is_file(), "Run and validate the original probe first")
            reader = None if path.exists() else client
            for day in days:
                data, receipt = checked(root, store, inputs, day, reader)
                refs[request(day).key] = receipt
                counts.update(dict(rows=len(data), absent=sum(r["pre_close"] is None for r in data),
                                   repeated=len(data) - len({r["ts_code"] for r in data})))
                if progress and (len(refs) <= 6 or len(refs) % 100 == 0):
                    print(json.dumps(dict(days=len(refs), stage=stage, totals=counts)), flush=True)
            result = dict(scope=SCOPE, original=FIXED, documents=len(refs), totals=dict(counts),
                          receipts=pin(refs), holdout_locked=True, outcomes_examined=False, strategy_input_approved=False)
            payload = dict(result, records=dict(refs))
            if fetch and not path.exists():
                write_json(path, payload)
            require(json.loads(path.read_bytes()) == payload, "Mismatching paired receipts")
            if stage == "probe" and not probe:
                require(PROBE == pin(refs), "Changed initial six requests")
            if probe:
                break
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--probe", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(collect(**vars(cli.parse_args())), sort_keys=True))
