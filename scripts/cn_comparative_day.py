"""A limited independent day index for the sole unresolved historical code. Never infer a current organization."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import shutil

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_directory import (
    ALIAS, API, CATEGORIES, DAYS, LOCKS, MAX_PAGES, ROOT, dated_name, fetch_page, historical_coverage,
    inventory, normalize, periodic_params, pin, require, unique_directory, verify, window,
)
from scripts.report_cn_component_catalog import fits
from scripts.report_cn_interim_comparisons import ANNUALS, PERIODS, check_entry

TERMS = {"20111024": "20110930", "20120327": "20111231", "20121023": "20120930"}
INTERVAL = ("20111001", "20130228")
SECTION = "day-index"
TOTALS = {"20111024": 250, "20120327": 228, "20121023": 407}
PREFIX = "ec4c7e0d9bafd82b3cfbd7553d16aa14ccffcb193f90119d2341d748b3a9e697"


def original_prefix(root):
    observed = {}
    for stamp, count in TOTALS.items():
        for index in range(1, 1 + (count + 29) // 30):
            if stamp == "20121023" and index == 14:
                continue
            args = periodic_params("", "", stamp, stamp, PERIODS["0930"], index)
            if TERMS[stamp].endswith("1231"):
                args["category"] = ANNUALS
            _, sha = fetch_page(root, args, None)
            observed[pin(args)] = sha
    require(len(observed) == 30 and pin(observed) == PREFIX, "Changed initial day index")
    return observed


def guard(root, used):
    count = sum(1 for _ in (root / "directory").glob("*.json.gz"))

    def consume(request):
        nonlocal count
        require(request.method == "POST" and str(request.url) == API and 30 <= count < 32 and used + count < MAX_PAGES
                and shutil.disk_usage(root).free > 12 * 2**30 + 2**23, "Excessive historical day search")
        count += 1

    return consume


def one_day(root, stamp, name, client):
    require(stamp in DAYS and stamp in TERMS, "Out-of-scope original index")
    fiscal = TERMS[stamp]
    category = ANNUALS if fiscal.endswith("1231") else PERIODS["0930"]
    pages, group, paths = {}, [], set()
    total = None
    for number in range(1, 31):
        args = periodic_params("", "", stamp, stamp, PERIODS["0930"], number)
        args["category"] = category
        path, digest = fetch_page(root, args, client)
        packet = json.loads(gzip.decompress(path.read_bytes()))
        count = packet["totalAnnouncement"]
        rows = packet["announcements"] or []
        if total is None:
            total = count
        require(type(count) is int and count == total and count == TOTALS[stamp]
                and len(rows) == min(30, total - 30 * (number - 1)), "Invalid index total")
        for r in rows:
            entry = [r["secCode"], r["adjunctUrl"], r["announcementTitle"], r["announcementTime"]]
            key = tuple(entry[:2])
            require(key not in paths and check_entry(entry, entry[0], stamp) == stamp, "Duplicate or misdated entry")
            paths.add(key)
            if entry[0] == ALIAS:
                group.append(dict(r, secName=normalize(r["secName"])))
        pages[pin(args)] = digest
        if number * 30 >= count:
            break
    require(total == len(paths), "Incomplete original category day")
    identifier = unique_directory(group, len(group), ALIAS, normalize(name), stamp) if group else None
    candidates = [[ALIAS, r["adjunctUrl"], r["announcementTitle"], r["announcementTime"],
                   int(r.get("adjunctSize") or 0), r["orgId"]] for r in group]
    return dict(count=total, rows=candidates, full=sorted(r[1] for r in candidates if fits(r, fiscal)),
                organization=identifier), pages


def supported(items):
    require(set(items) == set(DAYS) == set(TERMS), "Missing day")
    ids = {v["organization"] for v in items.values() if v["rows"]}
    require(len(ids) <= 1 and None not in ids, "Inconsistent company")
    return next(iter(ids)) if sum(bool(v["full"]) for v in items.values()) >= 2 else None


def examine(root, name, client=None):
    require(not (root / "refused.json").exists(), "Review previous historical index refusal")
    old = original_prefix(root)
    result, pages = {}, {}
    for day in DAYS:
        result[day], batch = one_day(root, day, name, client)
        require(not pages.keys() & batch.keys(), "Repeated receipt")
        pages.update(batch)
    require(old.items() <= pages.items() and len(pages) == 31, "Wrong historical index scope")
    org = supported(result)
    entries = {}
    if org:
        rows, checks = window(root, ALIAS, org, *INTERVAL, CATEGORIES, client)
        require(len(checks) == 1 and not pages.keys() & checks.keys(), "Issuer directory overlapped day index")
        pages.update(checks)
        entries = {v[1]: v for v in rows}
        require(len(entries) == len(rows) and all(entries.get(r[1]) == r for v in result.values() for r in v["rows"]),
                "Original index disagrees with supplemental directory")
    require(31 <= len(pages) <= 32, "Outside independent search budget")
    return result, pages, entries


DAY_INDEX = "27717ccf9a1931c64fdc5832eceb8d922a792c4930f6c340030f73c38e4df4b7"
PAGES = "eaab55f38047309c6ffc6a1576d94cf00b5baa42dba678a720ba30709cef6b9d"
DIRECTORY = "48818bce134daf6f184f848387a802f0cb69b76226b54cb771ce4b17073766ca"


def supplement(base, *, fetch=False, progress=False):
    rows, terms, known, papers, receipts, searches = inventory(base, progress=progress)
    root = base / ROOT / SECTION
    used = len(receipts) + len(searches)
    name = dated_name(base, terms)
    require(not papers[ALIAS] and ALIAS not in known and historical_coverage(terms)[ALIAS],
            "Different remaining symbol")
    if fetch:
        root.mkdir(exist_ok=True, parents=True)
        with _command_lock(root, "directory") as acquired:
            require(acquired, "Concurrent search")
            hooks = {"request": [guard(root, used)], "response": [lambda response: verify(root, response)]}
            with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                result, pages, entries = examine(root, name, client)
    else:
        result, pages, entries = examine(root, name)
    require(len(pages) + used <= MAX_PAGES, "Over combined limit")
    papers[ALIAS] = entries
    require(pin(result) == DAY_INDEX and pin(pages) == PAGES and len(pages) == 32 and len(entries) == 12
            and pin(papers) == DIRECTORY, "Changed complete historical day index")
    return rows, terms, papers, result, pages


def report(base, *, fetch=False, progress=False):
    rows, terms, papers, result, pages = supplement(base, fetch=fetch, progress=progress)
    return dict(proof=pin(result), receipts=pin(pages), pages=len(pages), directory=pin(papers),
                totals={day: [v["count"], len(v["rows"]), len(v["full"])] for day, v in result.items()},
                supplementary=len(papers[ALIAS]), resolved=bool(supported(result)), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
