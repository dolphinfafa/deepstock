"""One fixed closing-auction check against the existing Tushare entitlement. No minute requests."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

import httpx

from deepstock.data.cn_panel import KIND, Request, Transport
from deepstock.data.store import DataStore, digest, write_json
from deepstock.massive import load_env_value
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_turnover_intraday import (
    AREA, DAYS, DEFAULT, DEST, SAFETY, SELECTION, pairing, pin, read_batch, require, selected, sequence,
)
from scripts.report_cn_turnover_intraday import OBSERVATIONS

API = "stk_auction_c"
COLUMNS = ("ts_code", "trade_date", "close", "vol", "amount")
STORE = "cn-close-evidence-20261227"


class ClosingRequest(Request):
    @property
    def body(self):
        require(self.api == API and set(self.params) == {"trade_date", "ts_code"}
                and self.params["trade_date"] in DAYS, "Incorrect auction request")
        return dict(api_name=API, params=self.params, fields=",".join(COLUMNS))


def selected_requests(base):
    pairs, _ = pairing(base)
    cases = selected(pairs)
    _, version = read_batch(base / AREA / DEST, cases)
    require(pin(version) == OBSERVATIONS, "Different base controls")
    keys = sequence(cases, False)
    require(keys[0][0] == "20200221" and keys[:6] == sequence(cases, True), "Unexpected case order")
    return [ClosingRequest(API, dict(trade_date=d, ts_code=c)) for d, c in keys]


def parse(body, req):
    data = json.loads(body, parse_float=Decimal)
    require(type(data) is dict and type(data.get("code")) is int and data["code"] == 0, "Auction request refused")
    table = data["data"]
    require(sorted(table["fields"]) == sorted(COLUMNS) and not table.get("has_more")
            and type(table["items"]) is list and len(table["items"]) <= 1, "Different closing-auction schema")
    if not table["items"]:
        return None
    values, = table["items"]
    require(type(values) is list and len(values) == len(COLUMNS), "Wrong auction response shape")
    row = dict(zip(table["fields"], values, strict=True))
    require(all(row[k] == v for k, v in req.params.items()), "Wrong date or issuer")
    require(all(row[k] is None or type(row[k]) in (Decimal, int) and Decimal(row[k]).is_finite()
                and row[k] >= 0 for k in COLUMNS[2:]), "Invalid closing measurement")
    return row


def contract(observed):
    return dict(kind=KIND, provider="Tushare", origin="provider_response", market="CN", endpoint=API,
                restricted=True, retrieved_at_utc=observed)


def evidence(root, store, req, reader=None, *, scope=SELECTION):
    target = root / "native" / (req.key + ".json.gz")
    stamp = root / "requests" / (req.key + ".json")
    if not stamp.exists():
        require(reader and not (root / "stopped.json").exists() and shutil.disk_usage(root).free > 12 * 2**30 + 2**24,
                "Missing auction receipt, prior stop or insufficient space")
        if not target.exists():
            status = None
            try:
                body = reader(req)
                require(len(body) < 2**18, "Overlarge auction response")
                decoded = json.loads(body)
                value = decoded.get("code") if type(decoded) is dict else None
                status = value if type(value) is int else None
                parse(body, req)
            except Exception as exc:
                write_json(root / "stopped.json", dict(request=req.key, reason=type(exc).__name__, code=status,
                                                       observed=datetime.now(timezone.utc).isoformat()))
                raise
            target.parent.mkdir(exist_ok=True)
            with target.open("xb") as out:
                out.write(gzip.compress(body, mtime=0))
        actual = gzip.decompress(target.read_bytes())
        row = parse(actual, req)
        observed = datetime.fromtimestamp(target.stat().st_mtime, timezone.utc).isoformat()
        entry = store.import_file(target, contract(observed))
        require(entry["status"] == "evidence" and not entry["preview_allowed"], "Unrestricted closing evidence")
        write_json(stamp, dict(version=entry["id"], request=req.body, observed=observed,
                               present=row is not None, digest=sha256(actual).hexdigest(),
                               raw=digest(target), scope=scope))
    doc = json.loads(stamp.read_bytes())
    item = store.get(doc["version"])
    identity = dict(source=str(target.resolve()), sha256=digest(target), rules=item["rules"],
                    metadata=contract(doc["observed"]), node=store.node)
    require(sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest() == item["id"] == doc["version"]
            and item["source_path"] == identity["source"] and item["contract"] == identity["metadata"]
            and item["raw_sha256"] == item["source_sha256"] == doc["raw"] == identity["sha256"]
            and item["status"] == "evidence" and not item["preview_allowed"] and item["node"] == store.node
            and item["provider"] == "Tushare" and item["market"] == "CN" and doc["request"] == req.body
            and doc["scope"] == scope and datetime.fromisoformat(doc["observed"]).utcoffset() is not None,
            "Changed closing evidence")
    actual = gzip.decompress(store.verified_path(item, "raw").read_bytes())
    row = parse(actual, req)
    require(sha256(actual).hexdigest() == doc["digest"] and doc["present"] == (row is not None),
            "Changed closing response")
    return row, pin(doc)


def collect(base, *, stage="all", fetch=False):
    require(stage in ("first", "probe", "all"), "Unsupported closing sample")
    requests = selected_requests(base)
    root = base / STORE
    if fetch:
        root.mkdir(mode=0o700, exist_ok=True)
    require(root.is_dir(), "No closing auction evidence")
    stop = root / "stopped.json"
    if stop.exists():
        refused = json.loads(stop.read_bytes())
        require(refused["request"] in {req.key for req in requests}, "Unrecognized stop")
        return {}, dict(stopped=True, status=refused["code"], proof=pin(refused), **SAFETY)
    results, proofs = {}, {}
    with _command_lock(root, "capture") as acquired, httpx.Client(follow_redirects=False) as http:
        require(acquired and not stop.exists(), "Concurrent or stopped auction check")
        store = DataStore(root)
        for name, batch in (("first", requests[:1]), ("probe", requests[1:6]), ("all", requests[6:])):
            dest = root / (name + ".json")
            transport = None
            if not dest.exists():
                require(fetch and stage == name, "Verify previous batch first")
                token = os.environ.get("TUSHARE_TOKEN") or load_env_value(str(base.parents[1] / ".env"), "TUSHARE_TOKEN")
                transport = Transport(token or "", http, interval=1.1)
            for req in batch:
                row, key = evidence(root, store, req, transport)
                results[req.params["trade_date"], req.params["ts_code"]] = row
                proofs[req.key] = key
            packet = dict(proof=pin(proofs), scope=SELECTION, earlier=OBSERVATIONS, requests=len(proofs),
                          missing=sum(r is None for r in results.values()),
                          partial=sum(r is not None and None in r.values() for r in results.values()),
                          stopped=False, **SAFETY)
            doc = dict(packet, receipts=proofs)
            if transport:
                write_json(dest, doc)
            require(json.loads(dest.read_bytes()) == doc, "Closing receipts changed")
            if stage == name:
                return results, packet
    raise AssertionError("Unreachable stage")


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--stage", choices=("first", "probe", "all"), default="all")
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    print(json.dumps(collect(**vars(args))[1], sort_keys=True))
