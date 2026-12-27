"""Collect only missing issuer-day directories and enumerate all registered periods without accessing any PDF."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil
from urllib.parse import parse_qsl

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_directory import verify
from scripts.cn_comparative_gaps import ADDITIONS
from scripts.cn_comparative_unfiltered import (
    ALL, API, MISSING, PENDING, PLAN, REGISTER, ROOT, TRACE, compare, params, periodic, pin, prepare, require,
)
from scripts.cn_issuer_directory import metadata
from scripts.cn_listing_directory import window
from scripts.report_cn_preceding_dates import LOCKS, classify


SECTION = "unfiltered"
LIMIT = 182
BYTES = 64 * 2**20
# The original listing history excluded this board resolution linked to a .js file.
# Keep the directory row. Never follow, retrieve or execute a metadata link.
BOARD = "ca3fb602a2735fb8b0118035077a941465888ec07f9939babc54dd84cdbb3551"


def footprint(root):
    folder = root / "directory"
    files = list(folder.glob("*.json.gz"))
    headers = {f.stem for f in folder.glob("*.json")}
    require({f.name[:-8] for f in files} == headers and len(headers) <= LIMIT
            and not (root / "refused.json").exists(), "Refused, partial or excessive directory capture")
    storage = sum(p.stat().st_size for p in files)
    require(storage <= BYTES, "Directory storage exceeded")
    return headers, storage


def guard(root, pending):
    targets = {(c, d): org for c, org, d in pending}
    sent = set()

    def check(request):
        known, size = footprint(root)
        require(len(known) < LIMIT and size + 5 * 2**20 <= BYTES
                and shutil.disk_usage(root).free > 12 * 2**30 + 16 * 2**20,
                "Directory or capacity limit")
        require(request.method == "POST" and str(request.url) == API, "Unknown directory endpoint")
        sequence = parse_qsl(request.content.decode("ascii"), keep_blank_values=True, strict_parsing=True)
        actual = dict(sequence)
        code, _, org = actual.get("stock", "").partition(",")
        stamp = actual.get("seDate", "").split("~")[0].replace("-", "")
        page = actual.get("pageNum", "")
        require(len(sequence) == len(actual) and (code, stamp) in targets and targets[code, stamp] == org
                and page.isdigit() and actual == params(code, org, stamp, stamp, int(page)), "Unplanned request")
        key = pin(actual)
        require(key not in sent | known and (int(page) == 1 or
                pin(params(code, org, stamp, stamp, int(page) - 1)) in known), "Repeat or skipped page")
        sent.add(key)

    return check


def acquire(root, pending, client=None, progress=False):
    require(pin(pending) == PENDING and len(pending) == 91, "Changed issuer-day set")
    footprint(root)
    found, refs = {}, {}
    for i, (code, org, stamp) in enumerate(pending, 1):
        rows, pages, count = window(root, code, org, stamp, stamp, client)
        key = code, stamp
        require(key not in found and not refs.keys() & pages.keys() and count == len(rows), "Duplicate key")
        found[key] = sorted(rows)
        refs.update(pages)
        if progress and i % 10 == 0:
            print(json.dumps(dict(issuer_days=i, pages=len(refs))), flush=True)
    require(footprint(root)[0] == refs.keys() and pin(sorted(found)) == MISSING, "Unexpected directory page")
    return found, refs


def collect(root, pending, fetch=False, progress=False):
    if not fetch:
        return acquire(root, pending)
    root.mkdir(parents=True, exist_ok=True)
    with _command_lock(root, "directory") as acquired:
        require(acquired, "Directory collector already active")
        hooks = {"request": [guard(root, pending)], "response": [lambda r: verify(root, r)]}
        with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
            return acquire(root, pending, client, progress)


def inspect_day(code, org, day, rows, old, uses, issues):
    previous = compare(old, rows, code, org, day)
    periods = sorted({issues[i]["period"] for i in uses})
    require(uses and len(uses) == len(set(uses)) and all(issues[i]["reported"] == day for i in uses),
            "Incorrect source date or missing use")
    marks = {}
    for row in rows:
        path = row[1]
        require(row[7] == "dated" or (row[7] == "metadata" and (pin(row) == BOARD or metadata(row[:4]))),
                "Unexpected path or conflicting announcement time")
        tags = {p: classify(row, p, previous) for p in periods}
        if pin(row) == BOARD:
            tags = {p: "board_metadata" for p in periods}
        if path in ADDITIONS:
            period, issuer, kb = ADDITIONS[path]
            require(issuer == code and kb == row[4] and tags.get(period) == "periodic"
                    and any(path in issues[i]["conditional"] for i in uses), "Unverified candidate title")
            tags[period] = "conditional"
        marks[path] = [row[4], pin(row), tags]
    return dict(code=code, day=day, publisher=pin(org), uses=uses, periods=periods,
                previous=previous, entries=marks)


def evaluate(issues, wanted, known, papers, listings):
    require(listings.keys() == wanted.keys() and pin(sorted(wanted)) == ALL, "Different all-category search")
    records = []
    for (code, stamp), indices in sorted(wanted.items()):
        original = periodic(papers, (code, stamp))
        record = inspect_day(code, known[code], stamp, listings[code, stamp], original, indices, issues)
        records.append(record)
    paths = [key for row in records for key in row["entries"]]
    require(len(paths) == len(set(paths)) and ADDITIONS.keys() <= set(paths)
            and sorted(i for row in records for i in row["uses"]) == list(range(427)),
            "Lost, duplicate or unverified announcement")
    return records


def describe(records, issues):
    entries, days, periods, uses = (Counter() for _ in range(4))
    for row in records:
        distinct = set()
        for _, _, mapping in row["entries"].values():
            labels = set(mapping.values())
            entries.update(labels)
            distinct.update(labels)
        days.update(distinct)
        for p in row["periods"]:
            kinds = {item[-1][p] for item in row["entries"].values()}
            periods.update(kinds)
            n = sum(issues[i]["period"] == p for i in row["uses"])
            uses.update({k: n for k in kinds})
    return dict(per_entry=entries, per_day=days, per_period=periods, per_use=uses,
                issuers=len({v["code"] for v in records}), days=len(records),
                documents=sum(len(v["entries"]) for v in records), empty=sum(not v["entries"] for v in records))


def measure(base, *, fetch=False, progress=False):
    issues, wanted, known, papers, held, pending, trace, plan = prepare(base)
    days, receipts = collect(base / ROOT / SECTION, pending, fetch, progress)
    require(not held.keys() & days.keys(), "Duplicated issuer-day lookup")
    records = evaluate(issues, wanted, known, papers, held | days)
    return dict(records=records, sources=[REGISTER, PENDING, TRACE, PLAN, pin(receipts)],
                added_pages=len(receipts), totals=describe(records, issues), **LOCKS)


def report(base, *, fetch=False, progress=False, save=False):
    packet = measure(base, fetch=fetch, progress=progress)
    key = pin(packet)
    if save:
        require(persist(base / ROOT / SECTION / "review", packet) == key, "Changed all-category directory")
    return dict(proof=key, pages=packet["added_pages"], requests=packet["sources"][-1],
                **packet["totals"], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
