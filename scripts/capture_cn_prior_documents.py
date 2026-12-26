"""Collect the fixed public report inventory on the quantitative computer. Offline unless explicitly enabled."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil

import httpx

from deepstock.data.store import write_json
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import resolve, retrieve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import SECURITY
from scripts.report_cn_statement_evidence import URL, require

EXISTING = "fb5765d2659bd8e050cc0b3c161fd29daf1cdade5285b698cfee3a7805ab7773"
ADDITIONAL = "cbc9fd1c1931248ac7394b6bef0daff11156d177a87472c52c056e7c593ca99b"
PAPERS = "cn-prior-documents-20261227"
Y_EXISTING = "83fb9d7dc3cc700ac497d00c6aa2f9b64c8d2fe79fc1bee65ece70a7323a512a"
Y_ADDITIONAL = "7d74aca8e3486b44898eabe972a1418546a8d221b9586e9b1ac79db84e2a3915"
YEARS = "cn-prior-annual-20261227"
A_EXISTING = "562ded896b1931b5c74c805ce684f1f5f9a8a81a7ed732268c309dc54054c723"
A_REUSE = "411bbd866a72721a4d1fda637e2c99d9aae57a0bba09a99b8919afc89dd34678"
A_ADDITIONAL = "339071792e68ff155dd30a08dff731eaab9ccaf651092fd4ae575072fd05823f"
ANCHORS = "cn-prior-covers-20261227"
BUDGET = 5 * 2**28
RESERVE = 12 * 2**30


def check_inputs(descriptions, version=ADDITIONAL):
    anchors = version in (A_ADDITIONAL, A_EXISTING, A_REUSE)
    require((anchors or version in (EXISTING, ADDITIONAL, Y_EXISTING, Y_ADDITIONAL))
            and pin(descriptions) == version,
            "Changed public inventory")
    annual = version in (Y_EXISTING, Y_ADDITIONAL)
    periods = ("1231",) if annual else ("0331", "0630", "0930")
    limit = 32768 if annual else 20000
    if anchors:
        periods, limit = ("1231", "0630"), 32768
    earliest = "20091231" if anchors else "20100101"
    names = set()
    for path, (p, code, size) in descriptions.items():
        require(SECURITY.fullmatch(path) and re.fullmatch("[0-9]{6}", code)
                and p[4:] in periods and earliest <= p < path[10:20].replace("-", "")
                and type(size) is int and 0 < size <= limit, "Out-of-scope document metadata")
        names.add(path.split("/")[-1].lower())
    require(len(names) == len(descriptions), "Nonunique public file key")


def collection(annual, anchors):
    require(not (annual and anchors), "Choose a single public inventory")
    if anchors:
        return 361, 117761, A_ADDITIONAL, 192 * 2**20
    if annual:
        return 319, 887101, Y_ADDITIONAL, BUDGET
    return 883, 991755, ADDITIONAL, BUDGET


def descriptions(root, *, annual=False, anchors=False):
    claims = json.loads((root / "descriptions.json").read_bytes())
    check_inputs(claims, collection(annual, anchors)[2])
    return claims


class Bounded:
    def __init__(self, client, allowance):
        self.client = client
        self.remaining = allowance

    def get(self, url, **options):
        require(self.remaining > 0 and url.startswith(URL) and SECURITY.fullmatch(url[len(URL):]),
                "Public inventory budget exhausted or invalid URL")
        with self.client.stream("GET", url, **options) as response:
            require(response.status_code == 200 and str(response.url) == url, "Unexpected PDF response")
            data = bytearray()
            for block in response.iter_bytes():
                require(len(data) + len(block) <= self.remaining, "Too many PDF bytes")
                data.extend(block)
            return httpx.Response(200, request=response.request, content=bytes(data))


def verify(root, *, fetch=False, probe=False, progress=False, annual=False, anchors=False):
    claims = descriptions(root, annual=annual, anchors=anchors)
    number, kb, proof, budget = collection(annual, anchors)
    require(len(claims) == number and sum(v[-1] for v in claims.values()) == kb,
            "Wrong collection size")
    stamp = root / "manifests" / "additional.json"
    records = {}
    size = 0
    errors = []
    with httpx.Client(follow_redirects=False) as client:
        for i, path in enumerate(sorted(claims), 1):
            entry = resolve(path, [root])
            if entry is None:
                require(fetch and not stamp.exists(), "Incomplete original archive")
                limit = min(budget - size, shutil.disk_usage(root).free - RESERVE - 2**22, 32 * 2**20)
                require(limit > 0, "Insufficient storage")
                try:
                    entry = retrieve(Bounded(client, limit), path, root)
                except httpx.TransportError:
                    errors.append(path)
                    require(len(errors) <= 5, "Repeated public transport error")
                    continue
            doc, version = entry
            size += doc.stat().st_size
            require(size <= budget, "Cumulative size exceeded")
            meta = json.loads(doc.with_suffix(".json").read_bytes())
            require(datetime.fromisoformat(meta["received_at"]).tzinfo is not None, "Missing public observation clock")
            records[path] = [version, meta["received_at"], meta["nbytes"]]
            if progress and (i == 1 or i % 50 == 0 or i == len(claims)):
                status = dict(processed=i, present=len(records), bytes=size, errors=len(errors),
                              received_at=datetime.now(timezone.utc).isoformat())
                if fetch:
                    write_json(root / "progress.json", status)
                print(json.dumps(status), flush=True)
            if probe:
                return dict(checked=len(records), bytes=size, finished=False)
    require(not errors and len(records) == len(claims), "Incomplete public document inventory")
    saved = dict(records=records, sha256=pin(records), descriptions=proof, strategy_input_approved=False)
    if fetch and not stamp.exists():
        write_json(stamp, saved)
    require(json.loads(stamp.read_bytes()) == saved, "Changed collection manifest")
    return dict(checked=len(records), bytes=size, sha256=pin(records), finished=True,
                strategy_input_approved=False, holdout_locked=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    sources = cli.add_mutually_exclusive_group()
    sources.add_argument("--annual", action="store_true")
    sources.add_argument("--anchors", action="store_true")
    args = cli.parse_args()
    root = args.base / (ANCHORS if args.anchors else YEARS if args.annual else PAPERS)
    print(json.dumps(verify(root, annual=args.annual, anchors=args.anchors, fetch=args.fetch,
                            progress=args.progress), sort_keys=True))
