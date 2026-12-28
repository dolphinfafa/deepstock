"""Keep a refused request separate from a rounded, independently viewed public lead."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re

from scripts.cn_control_fixed_balances import BITS, label
from scripts.cn_control_secondary_ledger import (
    CODE, DEFAULT, DIRECTORIES, OTHER, SAFETY, intervals, persist, pin, require,
)
from scripts.cn_control_publication_balance import load


ROOT = DIRECTORIES[OTHER]
DAYS = ("20141231", "20140912", "20140630", "20140523", "20140515", "20140311", "20131231")
LEAD = "6388ef68becb14841f3b17a0e3fa121bb7224aaa5d6a51316891e1f64d98ee8c"
PROOF = "e4f9896f0410deb78077339684e4f6c3a2a5ce63354e24306caf06d430a4d276"


def refusal(base):
    root = base / ROOT / "source"
    attempt, rejected = (json.loads((root / (name+".json")).read_bytes()) for name in ("attempt", "refused"))
    require(attempt["url"] == OTHER and rejected["status"] == 403 and not (root / "response.json").exists()
            and not list(root.glob("*.html")) and datetime.fromisoformat(attempt["started"]) <= datetime.fromisoformat(rejected["at"]),
            "Different source status or unexpected response")
    return dict(status=403, attempt=pin(attempt), refusal=pin(rejected))


def range_labels(lo, hi):
    require(type(lo) is int and type(hi) is int and 0 < lo <= hi < 1 << BITS, "Invalid public range")
    pending = [(BITS, 0)]
    result = []
    while pending:
        level, block = pending.pop()
        left, right = block << level, ((block+1) << level)-1
        if hi < left or right < lo:
            continue
        if lo <= left and right <= hi:
            result.append(label(level, block, code=CODE))
        else:
            require(level > 0, "Invalid range split")
            pending.extend(((level-1, 2*block), (level-1, 2*block+1)))
    return result


def amount(text):
    require(re.fullmatch(r"[0-9]+\.[0-9]{2}\u4ebf", text), "Unconfirmed public unit")
    return int(text[:-1].replace(".", ""))*1000000


def table(lines):
    require(len(lines) == len(DAYS), "Incomplete preview")
    result = {}
    for row, day in zip(lines, DAYS, strict=True):
        require(len(row) == 5 and row[0] == datetime.strptime(day, "%Y%m%d").date().isoformat()
                and row[1] and (day != "20140311" or row[1] == "\u9650\u552e\u80a1\u4efd\u4e0a\u5e02"), "Wrong preview entry")
        total, opened, locked = map(amount, row[2:])
        require(opened+locked == total and min(opened, locked) > 0, "Preview share arithmetic")
        first, last = opened-500000, opened+500000
        result[day] = dict(row=pin(row), low=intervals(first), high=intervals(last),
                           blocks=range_labels(first, last))
    return result


def lead(lines):
    return dict(host="quantitative", source=OTHER, code=CODE, excerpt=lines,
                original_receipt=False, reference_only=True, **SAFETY)


def inspect(base):
    data = load(base / ROOT / "preview", LEAD)
    require(data == lead(data["excerpt"]), "Different public lead")
    return dict(host="quantitative", inputs=[LEAD], receipt=refusal(base), reference_only=True,
                ranges=table(data["excerpt"]), **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed preview or response")
    if save:
        persist(base / ROOT / "ranges", data)
    return dict(proof=PROOF, status=data["receipt"]["status"], preview=len(data["ranges"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
