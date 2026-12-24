"""Immutable Tushare inputs for the independent mainland panel admission report."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time

import httpx

from deepstock.data.store import DataQualityError, DataStore, digest, write_json


FIELDS = {
    "stock_basic": "ts_code,exchange,market,list_date,delist_date,list_status",
    "trade_cal": "exchange,cal_date,is_open,pretrade_date",
    "daily": "ts_code,trade_date,open,high,low,close,pre_close,vol,amount",
    "daily_basic": "ts_code,trade_date,turnover_rate,total_share,float_share,total_mv,circ_mv",
    "adj_factor": "ts_code,trade_date,adj_factor",
    "stk_limit": "ts_code,trade_date,up_limit,down_limit",
    "suspend_d": "ts_code,trade_date,suspend_type,suspend_timing",
    "income": "ts_code,ann_date,f_ann_date,end_date,report_type,n_income_attr_p,update_flag",
    "namechange": "ts_code,name,start_date,end_date,ann_date,change_reason",
}
DAILY = ("daily", "daily_basic", "adj_factor", "stk_limit", "suspend_d")
CAPS = {"stock_basic": 6000, "daily": 6000, "daily_basic": 6000, "adj_factor": 6000,
        "stk_limit": 5800, "suspend_d": 5000, "trade_cal": 6000, "namechange": 1000, "income": 1000}
MAINLAND = re.compile(r"(?:60[0-9]{4}\.SH|00[0-9]{4}\.SZ)\Z")
KIND = "tushare_panel_response_v1"


def _hash(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class Request:
    api: str
    params: dict[str, str]

    @property
    def body(self):
        return {"api_name": self.api, "params": self.params, "fields": FIELDS[self.api]}

    @property
    def key(self):
        return _hash(json.dumps(self.body, sort_keys=True).encode())


def parse_response(request: Request, content: bytes) -> list[dict]:
    try:
        response = json.loads(content)
    except (ValueError, UnicodeError):
        raise DataQualityError(f"{request.api} returned invalid JSON") from None
    if not isinstance(response, dict) or response.get("code") != 0:
        code = response.get("code") if isinstance(response, dict) else None
        raise DataQualityError(f"{request.api} provider status {code if type(code) is int else 'unknown'}")
    data = response.get("data")
    if not isinstance(data, dict):
        raise DataQualityError(f"{request.api} missing response data")
    cols, items = data.get("fields"), data.get("items")
    if (not isinstance(cols, list) or not all(isinstance(c, str) for c in cols)
            or sorted(cols) != sorted(FIELDS[request.api].split(",")) or not isinstance(items, list)):
        raise DataQualityError(f"{request.api} field contract changed")
    if data.get("has_more") or len(items) >= CAPS[request.api]:
        raise DataQualityError(f"{request.api} possible pagination or truncation")
    if any(not isinstance(row, list) or len(row) != len(cols) for row in items):
        raise DataQualityError(f"{request.api} malformed row")
    rows = [dict(zip(cols, row)) for row in items]
    for field in ("trade_date", "ts_code", "exchange", "list_status"):
        if field in request.params and any(row.get(field) != request.params[field] for row in rows):
            raise DataQualityError(f"{request.api} returned rows outside {field} scope")
    if not rows and (request.api in DAILY[:-1] or request.api == "trade_cal"
                     or request.params.get("list_status") in ("L", "D")):
        raise DataQualityError(f"{request.api} unexpectedly empty")
    return rows


class Transport:
    """Credential stays in one HTTPS request body. Only status codes reach logs."""

    def __init__(self, token: str, client: httpx.Client, interval: float = 1.0):
        if not token or interval < .75:
            raise ValueError("Tushare credentials and a conservative request interval are required")
        self._token, self.client, self.interval = token, client, interval
        self.next_request = 0.0

    def __call__(self, request: Request) -> bytes:
        for attempt in range(3):
            time.sleep(max(0, self.next_request - time.monotonic()))
            self.next_request = time.monotonic() + self.interval
            try:
                response = self.client.post("https://api.tushare.pro", json={**request.body, "token": self._token},
                                            follow_redirects=False, timeout=35.0)
                status = response.status_code
                if status == 200:
                    if self._token.encode() in response.content:
                        raise DataQualityError("Refusing credential echo")
                    return response.content
                if status not in (502, 503, 504):
                    raise DataQualityError(f"{request.api} HTTP status {status}")
            except httpx.TransportError:
                status = "transport failed"
            self.next_request = time.monotonic() + 3 * (attempt + 1)
        raise DataQualityError(f"{request.api} request stopped ({status})")


class Archive:
    """Private study store. Requests, compressed native files and versions are independently pinned."""

    def __init__(self, root: Path, fetch=None, min_free_bytes: int = 0):
        self.root = root
        self.store = DataStore(root)
        self.fetch = fetch
        self.min_free_bytes = min_free_bytes
        self.downloaded = 0
        self.reused = 0

    def read(self, req: Request) -> tuple[list[dict], str]:
        receipt = self.root / "requests" / req.api / (req.key + ".json")
        if receipt.exists():
            ref = json.loads(receipt.read_bytes())
            manifest = self.store.get(ref["version"])
            contract = manifest["contract"]
            source = self.root / "native" / req.api / (req.key + ".json.gz")
            identity = {"source": str(source.resolve()), "sha256": ref["raw_sha256"],
                        "rules": manifest["rules"], "metadata": contract, "node": manifest["node"]}
            if (ref["request"] != req.body or manifest["id"] != ref["version"]
                    or _hash(json.dumps(identity, sort_keys=True).encode()) != ref["version"]
                    or manifest["source_sha256"] != ref["raw_sha256"] or manifest["raw_file"] != "raw.json.gz"
                    or manifest["source_path"] != str(source.resolve()) or digest(source) != ref["raw_sha256"]
                    or manifest["status"] != "evidence" or manifest["preview_allowed"] is not False
                    or manifest["source_name"] != req.key + ".json.gz" or contract.get("kind") != KIND
                    or contract.get("endpoint") != req.api or contract.get("restricted") is not True
                    or contract.get("market") != "CN" or contract.get("origin") != "provider_response"
                    or contract.get("provider") != "Tushare" or manifest["raw_sha256"] != ref["raw_sha256"]):
                raise DataQualityError(f"{req.api} receipt mismatch")
            payload = gzip.decompress(self.store.verified_path(manifest, "raw").read_bytes())
            if _hash(payload) != ref["response_sha256"]:
                raise DataQualityError(f"{req.api} response hash mismatch")
            rows = parse_response(req, payload)
            if len(rows) != ref["rows"]:
                raise DataQualityError(f"{req.api} row count mismatch")
            self.reused += 1
            return rows, manifest["id"]
        if self.fetch is None:
            raise DataQualityError(f"Uncaptured {req.api} request")
        path = self.root / "native" / req.api / (req.key + ".json.gz")
        path.parent.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(self.root).free < self.min_free_bytes:
            raise DataQualityError("Free-space floor reached")
        if not path.exists():
            payload = self.fetch(req)
            parse_response(req, payload)
            temporary = path.with_name(path.name + f".{os.getpid()}.tmp")
            temporary.write_bytes(gzip.compress(payload, compresslevel=4, mtime=0))
            temporary.replace(path)
            self.downloaded += 1
        else:
            # A previously interrupted registration can reuse the exact retained response.
            payload = gzip.decompress(path.read_bytes())
            self.reused += 1
        rows = parse_response(req, payload)
        capture = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
        meta = {"provider": "Tushare", "origin": "provider_response", "kind": KIND,
                "market": "CN", "endpoint": req.api, "restricted": True, "retrieved_at_utc": capture}
        manifest = self.store.import_file(path, meta)
        if manifest["raw_sha256"] != digest(path) or manifest["status"] != "evidence":
            raise DataQualityError(f"{req.api} raw registration failed")
        write_json(receipt, {"version": manifest["id"], "request": req.body, "rows": len(rows),
                             "response_sha256": _hash(payload), "raw_sha256": manifest["raw_sha256"]})
        return rows, manifest["id"]
