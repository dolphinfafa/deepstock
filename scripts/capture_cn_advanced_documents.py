"""Verify existing and additional public filings for the fixed fiscal-advance audit, offline by default."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import shutil

import httpx

from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import Bounded, RESERVE
from scripts.cn_public_reports import pin, resolve, retrieve
from scripts.report_cn_interim_comparisons import SECURITY
from scripts.report_cn_statement_evidence import require

FOLDER = "cn-advanced-reports-20261227"
BUDGET = 7 * 2**29
PREFIX = "0b179ce9e8497e49aec5cdd46066c6c593e72667dd2a00e5de77c1df13a5f587"
TAIL = 8 * 2**20
DOCUMENTS = {
    "server": (445, 1100148, "15d251dcddb56a99060543bb838aacc1aebb88124cc27087e6fb786ad301ddf3"),
    "previous": (28, 75129, "983c9da3efbd9f40c1ca8523ce11a70036fcf955ada8791ffc4b356fb23bedfe"),
    "additional": (1747, 3008905, "dfdd50e793c26f5ed38ca4447d3656dbae56f4ef68ab882671a9476f28021963"),
}
PRIOR = ("cn-prior-documents-20261227", "cn-prior-annual-20261227", "cn-prior-covers-20261227",
         "cn-band-announcements-20261227", "cn-listing-dates-20261227")
SERVER = ("cn-allocation-notices-20261227", "cn-component-evidence-20261226", "cn-doc-evidence-20261226",
          "cn-issuer-evidence-20261225", "cn-late-evidence-20261226")

NOTES = {
    "1201924525": ("002639", "20150930", "2015\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u66f4\u6b63\u516c\u544a"),
    "59242907": ("600580", "20101231", "\u5e74\u62a5\u66f4\u6b63\u516c\u544a"),
    "1206457842": ("002450", "20190331", "\u5173\u4e8e2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u90e8\u5206\u8d22\u52a1\u6570\u636e\u7684\u66f4\u6b63\u516c\u544a"),
    "1204154065": ("000755", "20161231", "\u5173\u4e8e\u524d\u671f\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u7684\u516c\u544a"),
    "1207951257": ("002575", "20190630", "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u540e\u7684\u8d22\u52a1\u62a5\u8868\u53ca\u9644\u6ce8"),
    "1207951249": ("002575", "20190630", "\u5173\u4e8e\u524d\u671f\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u7684\u516c\u544a"),
    "1208444767": ("002629", "20191231", "\u524d\u671f\u91cd\u5927\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u4e13\u9879\u8bf4\u660e\u7684\u5ba1\u6838\u62a5\u544a"),
    "1208444764": ("002629", "20191231", "\u5173\u4e8e\u516c\u53f8\u524d\u671f\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63\u53ca\u8ffd\u6eaf\u8c03\u6574\u7684\u516c\u544a"),
    "1203017866": ("002848", "20160930", "\u5ba1\u9605\u62a5\u544a"),
    "1203017865": ("002848", "20160930", "\u5ba1\u8ba1\u62a5\u544a"),
    "1203017880": ("002848", "20160930", "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u62db\u80a1\u610f\u5411\u4e66"),
    "59790401": ("601901", "20110630", "\u9996\u6b21\u516c\u5f00\u53d1\u884cA\u80a1\u80a1\u7968\u62db\u80a1\u8bf4\u660e\u4e66"),
    "59790400": ("601901", "20110630", "\u9996\u6b21\u516c\u5f00\u53d1\u884cA\u80a1\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66"),
}


def verify_claims(rows, scope):
    validate_manifest(rows, DOCUMENTS[scope])


def validate_manifest(rows, expected, *, earliest="20100101"):
    n, kb, proof = expected
    require(len(rows) == n and pin(rows) == proof and sum(v[-1] for v in rows.values()) == kb,
            "Different public filing list")
    names = set()
    for path, (period, code, estimate) in rows.items():
        require(SECURITY.fullmatch(path) and re.fullmatch("[0-9]{6}", code) and type(estimate) is int
                and 0 < estimate <= 40960 and earliest <= period < path[10:20].replace("-", "") <= "20201231"
                and period[4:] in {"0331", "0630", "0930", "1231"}, "Out-of-scope fiscal document")
        names.add(path.split("/")[-1].lower())
    require(len(names) == n, "Repeated local file name")


def claims(base, scope):
    metadata = json.loads((base / FOLDER / (scope + ".json")).read_bytes())
    verify_claims(metadata, scope)
    return metadata


def locations(base, scope):
    require(scope in DOCUMENTS, "Unknown local archive")
    return [base / folder for folder in (SERVER if scope == "server" else PRIOR if scope == "previous" else [FOLDER])]


def observation(file, version):
    header = json.loads(file.with_suffix(".json").read_bytes())
    field = "seen" if file.parent.parent.name == "cn-issuer-evidence-20261225" else "received_at"
    require(datetime.fromisoformat(header[field]).utcoffset() is not None and
            version == header["sha256"] and header["nbytes"] == file.stat().st_size, "Changed public receipt")
    return [version, header[field], header["nbytes"]]


def allowance(schedule, present):
    """Only the original verified prefix can use the separate final three-document provision."""
    if len(present) < 1744 or pin(schedule) != DOCUMENTS["additional"][-1]:
        return BUDGET
    prefix = {path: present.get(path) for path in sorted(schedule)[:1744]}
    require(pin(prefix) == PREFIX and sum(row[-1] for row in prefix.values()) == 3757790032,
            "Changed acquisition prefix")
    return 3757790032 + TAIL


def acquire(base, schedule, client, *, progress=False):
    return collect_fixed(base / FOLDER, schedule, client, allowance, 40 * 2**20, progress=progress)


def collect_fixed(root, schedule, client, provision, maximum, *, progress=False):
    """Reserve for the whole verified inventory, including resumed files."""
    reserve = root / "refused.json"
    require(not reserve.exists(), "Review previous refusal")
    saved = root / "additional-receipts.json"
    total, present = 0, {}
    for path in sorted(schedule):
        existing = resolve(path, [root])
        if existing:
            present[path] = observation(*existing)
            total += present[path][-1]
    budget = provision(schedule, present)
    require(total <= budget and all(row[-1] <= maximum for row in present.values()),
            "Existing inventory over budget")
    failures = []
    for i, path in enumerate(sorted(schedule), 1):
        if path not in present:
            require(client is not None and not saved.exists(), "Incomplete sealed inventory")
            limit = min(budget - total, shutil.disk_usage(root).free - RESERVE - 2**22, maximum)
            require(limit > 0, "Insufficient free space for public document")
            try:
                result = retrieve(Bounded(client, limit), path, root)
            except httpx.TransportError:
                failures.append(path)
                require(len(failures) <= 5, "Repeated transport errors")
                continue
            present[path] = observation(*result)
            total += present[path][-1]
            require(total <= budget and present[path][-1] <= limit, "Unexpected cumulative size")
        if progress and (i == 1 or i % 50 == 0 or i == len(schedule)):
            print(json.dumps(dict(processed=i, present=len(present), bytes=total, failures=len(failures))), flush=True)
    require(not failures and present.keys() == schedule.keys(), "Incomplete collection, retain verified receipts")
    return present


def refusal(root, response):
    if response.status_code != 200:
        write_json(root / "refused.json", dict(status=response.status_code,
                   received_at=datetime.now(timezone.utc).isoformat()))
        require(False, "Stop on unavailable public document")


def fixed_ledger(root, scope, rows, locations, held, provision, maximum, *, fetch=False, progress=False):
    """A new manifest may read other verified archives but can never overwrite their originals."""
    require(not fetch or scope == "additional", "No requests for retained documents")
    saved = root / "additional-receipts.json"
    if fetch:
        with _command_lock(root, "acquisition") as acquired:
            require(acquired, "Parallel public collection prohibited")
            old = locations["previous"] + locations["server"]
            require(not any(resolve(p, old) for p in rows), "Already held report")
            hooks = {"response": [lambda response: refusal(root, response)]}
            with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                data = collect_fixed(root, rows, client, provision, maximum, progress=progress)
            if not saved.exists():
                write_json(saved, data)
    elif scope == "additional":
        data = collect_fixed(root, rows, None, provision, maximum)
    else:
        data = {}
        for p in sorted(rows):
            result = resolve(p, locations[scope])
            require(result is not None, "Missing retained original")
            data[p] = observation(*result)
    if scope == "additional":
        require(saved.is_file() and data == json.loads(saved.read_bytes()), "Changed report receipts")
    else:
        require(pin(data) == held[scope], "Changed earlier host receipts")
    return data

def verify(base, scope, *, fetch=False, progress=False):
    require(not fetch or scope == "additional", "Existing documents are strictly offline")
    root = base / FOLDER
    schedule = claims(base, scope)
    saved = root / (scope + "-receipts.json")
    if fetch:
        require(not any(resolve(path, locations(base, "previous")) for path in schedule),
                "Do not acquire an existing file")
        with _command_lock(root, "acquisition") as acquired:
            require(acquired, "Parallel acquisition prohibited")
            hooks = {"response": [lambda response: refusal(root, response)]}
            with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                records = acquire(base, schedule, client, progress=progress)
            if not saved.exists():
                write_json(saved, records)
    else:
        records = {}
        trees = locations(base, scope)
        for path in sorted(schedule):
            entry = resolve(path, trees)
            require(entry is not None, "Missing dated public PDF")
            records[path] = observation(*entry)
    if scope == "additional" or saved.exists():
        require(json.loads(saved.read_bytes()) == records, "Different document observations")
    return dict(scope=scope, descriptions=DOCUMENTS[scope][-1], number=len(records),
                bytes=sum(v[-1] for v in records.values()), proof=pin(records),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(DOCUMENTS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(verify(**vars(cli.parse_args())), sort_keys=True))
