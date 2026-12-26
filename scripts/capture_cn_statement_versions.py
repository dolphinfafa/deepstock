"""Capture explicit consolidated statement types for a separate development-only evidence review."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess

import httpx

from deepstock.data.cn_panel import Archive, MAINLAND, Request, Transport
from deepstock.data.store import ROOT, write_json
from deepstock.massive import load_env_value
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_panel_inputs import DEFAULT, reference
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA, THROUGH
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import GAP_SHA, gap_archive, require

EXTRA = DEFAULT.with_name("cn-vintages-20261226")
TYPES = ("5", "4")
SIZES = {"priority": 432, "development": 3086}


def population(root):
    """Use the original development universe. Probe previously reported gaps first."""
    original = Archive(root)
    days, names, refs = reference(original, "development")
    _, pinned = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pinned["issuers"]["versions_sha256"] == ISSUER_SHA, "Different base issuer archive")
    codes = {m["ts_code"] for m in names}
    gaps, dated = gap_archive(root)
    require(pin([gaps, dated]) == GAP_SHA and set(gaps) < codes, "Changed priority set")
    require(len(gaps) == SIZES["priority"] and len(codes) == SIZES["development"], "Unexpected population")
    return sorted(gaps) + sorted(codes - gaps.keys())


def request(symbol, typ):
    require(typ in TYPES and MAINLAND.fullmatch(symbol), "Unexpected security or filing type")
    return Request("income", {"ts_code": symbol, "start_date": "20100101", "end_date": THROUGH,
                              "report_type": typ})


def records(archive, req, *, offline):
    """Check explicit types even when a server echoes valid fields for the default report."""
    if offline:
        require((archive.root / "requests/income" / (req.key + ".json")).is_file(), "Missing receipt")
    rows, version = archive.read(req)
    require(all(str(r["report_type"]) == req.params["report_type"] and r["ts_code"] == req.params["ts_code"]
                for r in rows), "Unexpected issuer or consolidated report type")
    return rows, version


def envelope(codes, scope, versions, counts):
    require(len(codes) == len(set(codes)) == SIZES[scope] and
            set(versions) == {request(code, t).key for code in codes for t in TYPES},
            "Incomplete or duplicated supplement")
    require(all(re.fullmatch("[a-f0-9]{64}", v) for v in versions.values())
            and len(versions) == len(set(versions.values())), "Repeated or invalid evidence version")
    return {"scope": scope, "issuer_count": len(codes), "base_sha256": ISSUER_SHA, "priority_sha256": GAP_SHA,
            "order_sha256": pin(codes), "requests": len(versions), "rows": dict(counts), "versions": versions,
            "versions_sha256": pin(versions), "complete": True, "strategy_input_approved": False}


def verify_or_save(root, record, revision, offline):
    path = root / "manifests" / (record["scope"] + ".json")
    if path.exists():
        prior = json.loads(path.read_bytes())
        saved = prior.pop("commit")
        require(re.fullmatch(r"[a-f0-9]{40}", saved) and prior == record, "Changed supplement manifest")
    else:
        require(not offline and re.fullmatch(r"[a-f0-9]{40}", revision), "Missing captured manifest")
        write_json(path, {**record, "commit": revision})


def collect(archive, codes, revision, *, offline, scope="development"):
    n = SIZES[scope]
    require(len(codes) >= n and len(set(codes[:n])) == n, "Wrong issuer scope")
    versions, counts = {}, Counter()
    for i, symbol in enumerate(codes[:n], 1):
        for t in TYPES:
            req = request(symbol, t)
            rows, versions[req.key] = records(archive, req, offline=offline)
            counts[t] += len(rows)
        if not offline and (i == 1 or i % 50 == 0 or i in SIZES.values()):
            progress = dict(issuers=i, requested=n, rows=dict(counts), downloaded=archive.downloaded,
                            reused=archive.reused, at=datetime.now(timezone.utc).isoformat())
            write_json(archive.root / "progress.json", progress)
            print(json.dumps(progress, sort_keys=True), flush=True)
        for name, size in SIZES.items():
            if i == size:
                packet = envelope(codes[:i], name, dict(versions), counts)
                verify_or_save(archive.root, packet, revision, offline)
                print(json.dumps({k: v for k, v in packet.items() if k != "versions"}, sort_keys=True), flush=True)


def run(source, target, offline, scope):
    require(target.resolve() != source.resolve() and source.resolve() not in target.resolve().parents
            and target.resolve() not in source.resolve().parents, "Supplement needs independent storage")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    require(not subprocess.check_output(["git", "status", "--porcelain", "-uno"], cwd=ROOT),
            "Use a verified, clean checkout")
    if offline:
        collect(Archive(target), population(source), commit, offline=True, scope=scope)
        return
    require(not (target / "income-denied.json").exists(), "Income access declined on this host")
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    with _command_lock(target, "vintages") as acquired, httpx.Client(follow_redirects=False) as client:
        require(acquired, "A statement capture is already running")
        token = os.environ.get("TUSHARE_TOKEN") or load_env_value(str(ROOT / ".env"), "TUSHARE_TOKEN")
        transport = Transport(token or "", client)

        def fetch(req):
            packet = transport(req)
            try:
                response = json.loads(packet)
            except (ValueError, UnicodeDecodeError):
                return packet
            if isinstance(response, dict) and response.get("code") == 40203:
                write_json(target / "income-denied.json", {"api": "income", "code": response["code"],
                           "time": datetime.now(timezone.utc).isoformat()})
            return packet

        archive = Archive(target, fetch, min_free_bytes=12 * 1024**3)
        collect(archive, population(source), commit, offline=False, scope=scope)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT)
    parser.add_argument("--target", type=Path, default=EXTRA)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--scope", choices=SIZES, default="development")
    args = parser.parse_args()
    run(args.source, args.target, args.offline, args.scope)
