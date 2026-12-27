"""Collect the 288 absent public originals on the quantitative computer. Default to offline verification."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
import shutil

from scripts.capture_cn_advanced_documents import RESERVE, fixed_ledger
from scripts.cn_other_directory import (
    DEFAULT, INVENTORY, LEADS, ORIGINALS, ROOT, SAFETY, SECURITY, load, persist, pin, require,
)

ARCHIVE = "cn-other-documents-20261228"
CONFIRMED = "edd76318659db2425f098aee872bf6b771b66887d8ce8533db2b696c29a7170d"
MANIFEST = "8f3d99399eabe89580c54364ab8a8e66dd7b2fe0dc3d3c3e4e872d919219a5e1"
BUDGET = 448 * 2**20
MAXIMUM = 16 * 2**20
PREFIX = "c143a19ee86f8d3c7b2d7db129fe738b7ac3742d1aa68b2be05674b06a76a924"
TAIL = 40 * 2**20
PERIODS = {"0331": 125, "0630": 83, "0930": 62, "1231": 8, "lead": 10}


def validate_claim(path, record):
    match = SECURITY.fullmatch(path)
    c, role, day, size = record
    require(match and date.fromisoformat(match[1]).strftime("%Y%m%d") == day
            and re.fullmatch("[0-9]{6}", c) and type(size) is int and 0 < size <= 8746,
            "Invalid public filing metadata")
    if match[2] in LEADS:
        require((c, day, role) == LEADS[match[2]], "Different special issuer or announcement")
        return "lead"
    require(re.fullmatch(r"20[12][0-9][0-9]{4}", role) and role[4:] in ("0331", "0630", "0930", "1231")
            and "20100930" <= role < day <= "20201231", "Unexpected fiscal period")
    return role[4:]


def claims(files):
    require(pin(files) == MANIFEST and len(files) == 288 and len({p.split("/")[-1].lower() for p in files}) == 288
            and sum(x[3] for x in files.values()) == 339850 and len({v[0] for v in files.values()}) == 73,
            "Different fixed public document set")
    require(Counter(validate_claim(p, r) for p, r in files.items()) == PERIODS, "Changed public document groups")
    return dict(files=files, inventory=CONFIRMED, **SAFETY)


def request(base, *, save=False):
    catalog = load(base / ROOT / "confirmed", CONFIRMED)
    require(catalog["sources"][0] == INVENTORY and not catalog["held"].keys() & catalog["missing"].keys()
            and catalog["missing"].keys() | catalog["held"].keys() >= catalog["reports"].keys() | catalog["leads"].keys(),
            "Incomplete or repeated historical file")
    message = claims(catalog["missing"])
    if save:
        persist(base / ARCHIVE / "request", message)
    return dict(proof=pin(message), papers=len(message["files"]), **SAFETY)


def obtain(base):
    packet = json.loads((base / ARCHIVE / "manifest.json").read_bytes())
    require(packet == claims(packet["files"]), "Changed pinned request")
    return packet


def provision(schedule, present):
    require(pin(schedule) == MANIFEST and present.keys() <= schedule.keys(), "Unplanned original")
    if len(present) < 281:
        return BUDGET
    prefix = {k: present.get(k) for k in sorted(schedule)[:281]}
    require(pin(prefix) == PREFIX and sum(r[-1] for r in prefix.values()) == 469559416
            and sum(schedule[k][-1] for k in sorted(schedule)[281:]) == 11067,
            "Changed fixed prefix or remaining inventory")
    return 469559416 + TAIL


def collect(base=DEFAULT, *, fetch=False, progress=False, save=False):
    root = base / ARCHIVE
    plan = obtain(base)
    if fetch:
        require(shutil.disk_usage(root).free > RESERVE + BUDGET + TAIL, "Insufficient free space")
    prior = [base / name for name in ORIGINALS["quantitative"]]
    require(all((path / "pdf").is_dir() for path in prior), "Missing earlier public inventory")
    versions = fixed_ledger(root, "additional", plan["files"], dict(previous=prior, server=[]), {},
                            provision, MAXIMUM, fetch=fetch, progress=progress)
    require(versions.keys() == plan["files"].keys(), "Incomplete return set")
    result = dict(host="quantitative", request=pin(plan), versions=versions, **SAFETY)
    if save:
        persist(root / "receipts", result)
    return dict(proof=pin(result), files=len(versions), bytes=sum(v[-1] for v in versions.values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["request", "collect"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    if args.mode == "request":
        require(not args.fetch, "No requests on the server")
        summary = request(args.base, save=args.save)
    else:
        summary = collect(args.base, fetch=args.fetch, progress=args.progress, save=args.save)
    print(json.dumps(summary, sort_keys=True))
