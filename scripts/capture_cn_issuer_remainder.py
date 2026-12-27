"""Verify the remaining fixed issuer covers while preserving the separately rejected 000528 PDF."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

import httpx

from deepstock.data.store import write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import collect_fixed, refusal
from scripts.capture_cn_issuer_covers import AREA, BUDGET, DEFAULT, LIMIT, LOCKS, manifest, pin, require, roots
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_covers import read_rows


REJECTED = "finalpage/2016-08-30/1202650497.PDF"
FIRST = "822afe8fb4510326ec644a79b1cb3d62b362271137427d0b1d7e945912114f45"
REST = "ed6d33771d14f1209e7a03210a8bb043abd57faab09323a3b0eb1fdf16d495a7"
FAILED = {"seen": "2026-12-27T11:43:38.949336+00:00", "sha": "ff9b7df48b6678e7e3353f0e0f13400602daf4070502bf8d3de1c7b9376ba2d0",
          "length": 4330486, "begin": 0, "end": 3039756, "status": 200, "markup": False, "pdf_end": False}
RECEIPTS = "partial-cover-receipts.json"


def selection(rows):
    ordered = sorted(rows)
    require(len(rows) == 1729 and ordered[1374] == REJECTED and rows[REJECTED] == ["20160630", "000528", 4230]
            and pin({p: rows[p] for p in ordered[1375:]}) == REST, "Changed prefix, exception or later inventory")
    return {p: rows[p] for p in ordered if p != REJECTED}


def budget(rows, existing):
    prefix = {p: existing.get(p) for p in sorted(rows)[:1374]}
    require(pin(prefix) == FIRST and len(rows) == 1728 and existing.keys() <= rows.keys() and REJECTED not in rows
            and sum(v[2] for v in prefix.values()) == 1507806762, "Missing initial receipts")
    # Keep capacity for both the one rejected response and the earlier unknown response up to the per-file limit.
    return BUDGET - FAILED["length"] - LIMIT


def review(top, data):
    require(data == FAILED and data["status"] == 200 and not data["markup"] and data["begin"] == 0
            and 0 <= data["end"] < data["length"] - 2048 and not data["pdf_end"]
            and not (top / "refused.json").exists() and not (top / "additional-receipts.json").exists()
            and not resolve(REJECTED, [top]), "Check for a refusal, prior seal or changed file")
    return pin(data)


def acquire(base, rows, *, fetch=False, progress=False):
    top = base / AREA
    failed = review(top, json.loads((top / "format-1202650497.json").read_bytes()))
    saved = top / RECEIPTS
    if fetch:
        with _command_lock(top, "public") as one, _command_lock(top, "acquisition") as two:
            require(one and two and not saved.exists() and not (top / "refused.json").exists()
                    and shutil.disk_usage(base).free > 28 * 2**30 + BUDGET, "Closed, active or insufficient disk")
            previous = roots(base, "previous") + roots(base, "server")
            require(not any(resolve(p, previous) for p in rows), "Unexpected previous cover")
            hooks = {"response": [lambda response: refusal(top, response)]}
            with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                data = collect_fixed(top, rows, client, budget, LIMIT, progress=progress)
            write_json(saved, dict(rejected=REJECTED, diagnostic=failed, earlier=FIRST, later=REST, records=data))
    else:
        data = collect_fixed(top, rows, None, budget, LIMIT, progress=progress)
    require(len(data) == 1728 and saved.is_file() and json.loads(saved.read_bytes()) ==
            dict(rejected=REJECTED, diagnostic=failed, earlier=FIRST, later=REST, records=data), "Partial seal changed")
    return data


def report(base, *, fetch=False, read=False, save=False, progress=False):
    require(not save or read, "Require original readings when saving")
    original = manifest(base, "additional")
    rows = selection(original)
    data = acquire(base, rows, fetch=fetch, progress=progress)
    stats = dict(group="additional", files=len(rows), rejected=1, bytes=sum(v[-1] for v in data.values()),
                 receipts=pin(data), provider_values_used=False, **LOCKS)
    if not read:
        return dict(proof=pin(data), **stats)
    obj = read_rows("additional", rows, data, roots(base, "additional"), pin(rows), progress=progress)
    obj.update(group="additional", rejected={REJECTED: pin(FAILED)}, requested=pin(original),
               provider_values_used=False, **LOCKS)
    key = pin(obj)
    if save:
        require(persist(base / AREA / "readings", obj) == key, "Changed partial cover readings")
    entries = list(obj["records"].values())
    return dict(proof=key, status=Counter(r["status"] for r in entries), forms=Counter(r["form"] for r in entries),
                pages=sum(r["pages"][0] for r in entries), explicit=sum(r["printed"] and r["complete"] for r in entries),
                **stats)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--read", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
