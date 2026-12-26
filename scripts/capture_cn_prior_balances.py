"""Retain extended income evidence only for exact, original development requests. Default offline."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil

import httpx

from deepstock.data.cn_panel import Archive, CAPS, FIELDS, KIND, MAINLAND, Request, Transport
from deepstock.data.store import DataStore, digest, write_json
from deepstock.massive import load_env_value
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import verify_scope
from scripts.capture_cn_panel_inputs import DEFAULT, reference
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_prior_sample import PRIOR, open_register
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import require

AREA = "cn-prior-balances-20261227"
SCOPE = "8b2ddd47456e9bb4bb202c2a2fbe2310ef15c234469d4dd5eb8718a83a42740a"
PROBE = "208c532d8875842cb3c4c4a73530653741c7cac3154aca7dbeaf1fd6b9d14f2b"
EXTRA_FIELDS = ("n_income", "minority_gain", "revenue", "total_profit", "basic_eps")
BASE = ("ts_code", "ann_date", "f_ann_date", "end_date", "report_type", "n_income_attr_p", "update_flag")
FIRST = ("000063.SZ", "600188.SH", "000856.SZ", "002002.SZ", "600848.SH")
RESERVE = 12 * 2**30 + 16 * 2**20


class Extended(Request):
    @property
    def body(self):
        return dict(super().body, fields=",".join((*BASE, *EXTRA_FIELDS)))


def request(code, kind):
    require(MAINLAND.fullmatch(code) and kind in ("1", "4", "5")
            and FIELDS["income"] == ",".join(BASE), "Unexpected issuer or base contract")
    params = dict(ts_code=code, start_date="20100101", end_date="20201231")
    if kind != "1":
        params["report_type"] = kind
    return Extended("income", params)


def plan(base):
    packet = open_register(base / EXTRA.name / "review", PRIOR)
    pairs = set()
    for row in packet["records"]:
        c = row["item"][0]
        pairs.add((c, "4"))
        for role in ("prior", "current", "intervening"):
            pairs.update((c, typ) for typ, _ in row[role][-1][1])
    probe = sorted(k for k in pairs if k[0] in FIRST)
    require(pin(sorted(pairs)) == SCOPE and len(pairs) == 2715 and len(probe) == 11,
            "Changed prior earnings inventory")
    return probe, sorted(pairs - set(probe))


def contexts(base):
    source = base / DEFAULT.name
    added = base / EXTRA.name
    days, names, refs = reference(Archive(source), "development")
    mapping, notes = verified_manifests(source, "development", ["issuers"], days, names, refs)
    require(notes["issuers"]["versions_sha256"] == ISSUER_SHA, "Different original monthly archive")
    return (source, mapping), (added, verify_scope(added, "development"))


def parse(payload, code, kind, *, extended):
    doc = json.loads(payload, parse_float=Decimal)
    status = doc.get("code") if isinstance(doc, dict) else None
    require(type(status) is int and status == 0 and isinstance(doc.get("data"), dict),
            f"Provider status {status if type(status) is int else 'unknown'} on extended income")
    data = doc["data"]
    fields = list(BASE) + (list(EXTRA_FIELDS) if extended else [])
    require(not data.get("has_more") and isinstance(data.get("fields"), list)
            and all(isinstance(f, str) for f in data["fields"]) and sorted(data["fields"]) == sorted(fields)
            and isinstance(data["items"], list) and len(data["items"]) < CAPS["income"], "Invalid income response")
    rows = []
    for values in data["items"]:
        require(isinstance(values, list) and len(values) == len(fields), "Incomplete income columns")
        row = dict(zip(data["fields"], values, strict=True))
        require(row["ts_code"] == code and str(row["report_type"]) == kind, "Different issuer or filing type")
        for name in ("n_income_attr_p", *EXTRA_FIELDS):
            value = row.get(name)
            require(value is None or (type(value) in (int, Decimal) and Decimal(value).is_finite()),
                    "Unsupported income literal")
        rows.append(row)
    return rows


def identity(rows):
    return Counter(tuple(r[k] for k in BASE) for r in rows)


def original(req, kind, inputs):
    path, versions = inputs[0 if kind == "1" else 1]
    prior = Request("income", req.params)
    receipt = json.loads((path / "requests" / "income" / (prior.key + ".json")).read_bytes())
    raw = path / "native" / "income" / (prior.key + ".json.gz")
    payload = gzip.decompress(raw.read_bytes())
    require(versions[prior.key] == receipt["version"] and receipt["request"] == prior.body
            and digest(raw) == receipt["raw_sha256"] and sha256(payload).hexdigest() == receipt["response_sha256"],
            "Changed base income receipt")
    rows = parse(payload, req.params["ts_code"], kind, extended=False)
    require(receipt["rows"] == len(rows), "Changed original length")
    return rows, receipt["version"]


def checked(root, store, inputs, code, kind, fetch=None):
    req = request(code, kind)
    rows, parent = original(req, kind, inputs)
    raw = root / "native" / (req.key + ".json.gz")
    path = root / "requests" / (req.key + ".json")
    if not path.exists():
        require(fetch is not None and not (root / "refused.json").exists(), "No unverified or refused fetch")
        require(shutil.disk_usage(root).free > RESERVE, "Insufficient free reserve")
        if not raw.exists():
            payload = None
            try:
                payload = fetch(req)
                require(len(payload) < 2**21, "Unexpected income response size")
                fresh = parse(payload, code, kind, extended=True)
                require(identity(fresh) == identity(rows), "Extended data differ from prior issuer rows")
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
        require(identity(parse(payload, code, kind, extended=True)) == identity(rows), "Unverified partial response")
        observed = datetime.fromtimestamp(raw.stat().st_mtime, timezone.utc).isoformat()
        meta = dict(kind=KIND, provider="Tushare", origin="provider_response", market="CN",
                    endpoint="income", restricted=True, retrieved_at_utc=observed)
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
                                         endpoint="income", restricted=True, retrieved_at_utc=ref["observed"])
            and datetime.fromisoformat(ref["observed"]).tzinfo and item["status"] == "evidence"
            and item["preview_allowed"] is False, "Changed accounting manifest")
    payload = gzip.decompress(store.verified_path(item, "raw").read_bytes())
    require(sha256(payload).hexdigest() == ref["response_sha256"], "Changed native statement")
    data = parse(payload, code, kind, extended=True)
    require(identity(data) == identity(rows), "Different archived reports")
    return data, pin(ref)


def collect(base, *, fetch=False, probe=False, progress=False):
    root = base / AREA
    parts = plan(base)
    if fetch:
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
    require(root.is_dir(), "Missing extended archive")
    inputs, store = contexts(base), DataStore(root)
    refs, counts = {}, Counter()
    result = {}
    with _command_lock(root, "extended") as acquired, httpx.Client(follow_redirects=False) as http:
        require(acquired, "Active extended statement capture")
        client = None
        if fetch and not (root / "all.json").exists():
            require(not (root / "refused.json").exists(), "Previous probe was unsuccessful")
            token = os.environ.get("TUSHARE_TOKEN") or load_env_value(str(base.parents[1] / ".env"), "TUSHARE_TOKEN")
            client = Transport(token or "", http, interval=1.0)
        for stage, tasks in zip(("probe", "all"), parts, strict=True):
            path = root / (stage + ".json")
            require(stage != "probe" or probe or path.is_file(), "Verify the five issuers before continuing")
            reader = None if path.exists() else client
            for code, kind in tasks:
                data, ref = checked(root, store, inputs, code, kind, reader)
                refs[request(code, kind).key] = ref
                counts[kind] += len(data)
                if progress and (len(refs) == 1 or len(refs) % 100 == 0):
                    print(json.dumps(dict(checked=len(refs), rows=counts, stage=stage)), flush=True)
            result = dict(stage=stage, scope=SCOPE, original=PRIOR, checked=len(refs), rows=dict(counts),
                          sources=pin(refs), strategy_input_approved=False, holdout_locked=True,
                          returns_examined=False)
            packet = dict(result, records=dict(refs))
            if fetch and not path.exists():
                write_json(path, packet)
            require(json.loads(path.read_bytes()) == packet, "Different accounting capture register")
            if stage == "probe" and not probe:
                require(pin(refs) == PROBE, "Changed five-issuer verification")
            if probe:
                break
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--probe", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    args = cli.parse_args()
    print(json.dumps(collect(args.base, fetch=args.fetch, probe=args.probe, progress=args.progress), sort_keys=True))
