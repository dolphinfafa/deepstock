"""Retain all directory entries and accounting correction titles for three dated allocation disputes."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
import re

import httpx

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_balances import AREA
from scripts.cn_listing_directory import window
from scripts.cn_prior_directory import seeds
from scripts.cn_prior_sample import open_register
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_minority_join import REGISTER
from scripts.report_cn_statement_evidence import require

FOCUS = "596135471901345db00094aeef95ef579bef29f89c64c00ad6bb7f6baa228bfe"
IDS = "b97e82d1529be971800f037ddd985d9743c0fcb622e0bbe3e8236354d449e426"
HOME = "cn-allocation-notices-20261227"
NOTICE = re.compile(r"\u5e74\u62a5|\u4f1a\u8ba1\u653f\u7b56|\u4f1a\u8ba1\u4f30\u8ba1|\u524d\u671f\u5dee\u9519|\u66f4\u6b63|\u8865\u5145|\u4fee\u8ba2|\u66f4\u65b0|\u4e13\u9879\u8bf4\u660e|\u4e13\u9879\u62a5\u544a|\u80a1\u4e1c\u635f\u76ca|"
                    r"\u524d\u4e09\u5b63|\u4e09\u5b63\u62a5|\u5e74\u5ea6\u62a5\u544a|\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a|\u4e09\u5b63\u5ea6\u62a5\u544a|\u8d22\u52a1\u62a5\u544a|\u8ffd\u6eaf\u8c03\u6574|\u91cd\u8ff0|\u5229\u6da6\u8868|\u4f1a\u8ba1\u5e08\u4e8b\u52a1\u6240\u5173\u4e8e")


def subjects(base):
    packet = open_register(base / AREA / "review", REGISTER)
    items = [r["item"] for r in packet["records"] if r["opposite"] or r["swapped"]]
    require(len(items) == 13 and pin(items) == FOCUS, "Different fiscal comparison population")
    codes = {entry[0][:6] for entry in items}
    organizations, version = seeds(base, codes)
    require(codes == organizations.keys() and version == IDS, "Changed issuers in original evidence")
    result = {}
    for code in sorted(codes):
        sample = [row for row in items if row[0][:6] == code]
        low = min(item[2] for item in sample)
        high = max(item[6] for item in sample)
        last = (date.fromisoformat(high) - timedelta(days=1)).strftime("%Y%m%d")
        result[code] = [organizations[code], low, last]
    return result


def titles(base, client=None):
    selected, history, sources = {}, {}, {}
    for code, (org, low, last) in subjects(base).items():
        rows, receipts, count = window(base / HOME, code, org, low, last, client)
        require(count == len(rows) > 0 and not sources.keys() & receipts.keys(), "Changed issuer history")
        sources.update(receipts)
        history[code] = rows
        for row in rows:
            if NOTICE.search(row[2]):
                require(row[1] not in selected, "Conflicting company or date")
                selected[row[1]] = row
    return selected, dict(subjects=FOCUS, identifiers=IDS, directory=pin(sources), rows=pin(history),
                          selected=pin(selected), counts={c: len(rows) for c, rows in history.items()},
                          pages=len(sources), labels=Counter(row[0] for row in selected.values()),
                          formats=Counter(row[-1] for row in selected.values()),
                          strategy_input_approved=False, holdout_locked=True, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    with httpx.Client(follow_redirects=False) as http:
        _, result = titles(args.base, http if args.fetch else None)
    print(json.dumps(result, sort_keys=True))
