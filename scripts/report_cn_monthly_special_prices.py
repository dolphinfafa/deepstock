"""Verify printed first-day price roles on four absorptions and two separations. No fills."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal
import json
from pathlib import Path
import re

from scripts.report_cn_issue_prices import body, extract, norm, resolve, reuse, title_record
from scripts.report_cn_monthly_opening_classes import (
    DEFAULT, FIRST, GUARDS, ISSUES, LITERAL, PROOF as CLASSES, ROOT, SESSION_SHA, cents,
    load, persist, pin, pinned_sessions, require,
)


PROOF = "3069c20951778207083cdf4fe05a13176d167c518cc78880d5b4e77dfdc6c220"
SOURCES = [CLASSES, FIRST, LITERAL, SESSION_SHA]
PAGES = {"001965.SZ": [3, 14], "600023.SH": [8], "601155.SH": [2], "601188.SH": [11],
         "601518.SH": [11], "601992.SH": [2]}
NUMBER = r"([0-9]+\.[0-9]{2})"
SEPARATION = r"\u9690\u542b\u7684\u672c\u516c\u53f8\u80a1\u7968\u4ef7\u683c\u7ea6\u4e3a"+NUMBER+r"\u5143/\u80a1"
AVERAGE = r"\u53d6\u7b97\u672f\u5e73\u5747,\u4e0a\u8ff0\u4e1c\u5317\u9ad8\u901f\u80a1\u7968\u6536\u76d8\u4ef7"+SEPARATION+r"\u3002\u8be5\u4ef7\u683c\u4e3a\u8ba1\u7b97\u672c\u516c\u53f8\u80a1\u7968\u9996\u65e5\u5f00\u76d8\u96c6\u5408\u7ade\u4ef7\u9636\u6bb5\u6709\u6548\u7533\u62a5\u4ef7\u683c\u7684\u4f9d\u636e,\u5373\u672c\u516c\u53f8\u80a1\u7968\u9996\u65e5\u5f00\u76d8\u7684\u53c2\u8003\u4ef7"
ORIGINAL = r"\u4e1c\u5317\u9ad8\u901f\u80a1\u7968\u9000\u5e02\u524d\u6700\u540e\u4e00\u4e2a\u4ea4\u6613\u65e5\u7684\u6536\u76d8\u4ef7\u4e3a"+NUMBER+r"\u5143/\u80a1"
MERGER = r"\u4e0a\u5e02\u9996\u65e5\u5f00\u76d8\u53c2\u8003\u4ef7\(\u5373\u65f6\u884c\u60c5\u663e\u793a\u7684\u524d\u6536\u76d8\u4ef7\)[^;\u3002]{1,96}\u786e\u5b9a\u4e3a"+NUMBER+r"\u5143/\u80a1"
OFFER = r"\u53d1\u884c\u4ef7\u683c:"+NUMBER+r"\u5143/\u80a1\u4e09\u3001\u53d1\u884c\u65b9\u5f0f:\u53d1\u884cA\u80a1\u80a1\u4efd\u6362\u80a1\u5438\u6536\u5408\u5e76\u6d59\u6c5f\u4e1c\u5357\u53d1\u7535\u80a1\u4efd\u6709\u9650\u516c\u53f8"
EXCHANGE = r"\u91d1\u9685\u80a1\u4efd\u6362\u80a1\u4ef7\u683c\("+NUMBER+r"\u5143/\u80a1\)"
CAP = "\u5f00\u76d8\u96c6\u5408\u7ade\u4ef7\u7684\u6709\u6548\u7ade\u4ef7\u8303\u56f4\u4e3a\u5373\u65f6\u884c\u60c5\u663e\u793a\u7684\u524d\u6536\u76d8\u4ef7\u7684900%\u4ee5\u5185"
BOTH = "\u96c6\u5408\u7ade\u4ef7\u9636\u6bb5\u7684\u80a1\u7968\u4ea4\u6613\u7533\u62a5\u4ef7\u683c\u4e0d\u9ad8\u4e8e\u524d\u6536\u76d8\u4ef7\u683c\u7684900%,\u5e76\u4e14\u4e0d\u4f4e\u4e8e\u524d\u6536\u76d8\u4ef7\u683c\u768450%"


def amounts(pattern, text):
    return [cents(Decimal(v)) for v in re.findall(pattern, text)]


def only(pattern, text):
    values = amounts(pattern, text)
    require(values and len(set(values)) == 1, "Missing or contradictory printed amount")
    return values[0]


def separate(text):
    previous = only(ORIGINAL, text)
    quoted = only(AVERAGE, text)
    values = amounts(SEPARATION, text)
    require(len(values) == 3 and values[-1] == quoted and sum(values[:2]) == 2*quoted
            and "\u5f00\u76d8\u53c2\u8003\u4ef7\u683c" in text and "\u51c0\u5229\u6da6" in text and "\u51c0\u8d44\u4ea7" in text, "Unverified split calculation")
    return dict(role="separation_reference", value=quoted, prior=previous, parts=values[:2], bounds=None)


def read_price(sym, kind, page):
    text = norm(page)
    if kind == "separation":
        require(sym in ("601188.SH", "601518.SH") and sym[:6] in text, "Different split issuer")
        return separate(text)
    require(kind == "merger" and sym in PAGES and sym not in ("601188.SH", "601518.SH"), "Other transaction")
    if sym in ("600023.SH", "601992.SH"):
        require("\u5f00\u76d8\u53c2\u8003" not in text, "Opening statement needs review")
        if sym == "600023.SH":
            return dict(role="issue_only", value=only(OFFER, text), bounds=None)
        return dict(role="exchange_only", value=only(EXCHANGE, text), bounds=None)
    amount = only(MERGER, text)
    sz = sym.endswith(".SZ")
    require("\u4e0a\u5e02\u9996\u65e5\u4e0d\u5b9e\u884c\u4ef7\u683c\u6da8\u8dcc\u5e45\u9650\u5236" in text and (CAP in text) == sz and (BOTH in text) != sz,
            "Missing first-day auction condition")
    return dict(role="merger_reference", value=amount, bounds=[None if sz else (amount+1)//2, 9*amount])


def paired(a, b):
    require(a["role"] == b["role"] == "separation_reference" and a["prior"] == b["prior"] == a["value"]+b["value"]
            and all(x+y == a["prior"] for x, y in zip(a["parts"], b["parts"], strict=True)),
            "Separation values do not reconcile")


def compare_quote(data, bar):
    require(cents(bar["pre_close"]) == data["value"], "Unmatched daily reference")
    if not data["bounds"]:
        return None
    opening = cents(bar["open"])
    bottom, top = data["bounds"]
    require((bottom is None or bottom <= opening) and opening <= top,
            "Observed price outside the printed range")
    return "inside"


def verify_file(sources, sym, day, kind, source, paper):
    path, checksum = resolve(source, sources)
    stamp = paper["publication"]
    require(stamp < day and paper["digest"] == checksum and
            source.split("/")[1].replace("-", "") == stamp, "Different date or announcement")
    both = []
    for reader, expected in zip((extract, body), paper["native"], strict=True):
        pages = reader(path)
        require(title_record(pages, sym[:6]) == expected, "Issuer, role or date changed")
        if sym in ("600023.SH", "601992.SH"):
            require(not any(re.search(r"\u5f00\u76d8|\u6da8\u8dcc\u5e45|\u524d\u6536\u76d8|\u53c2\u8003\u4ef7", norm(t)) for t in pages),
                    "Recheck original reference")
        for i in PAGES[sym]:
            both.append(read_price(sym, kind, pages[i-1]))
    require(len(both) == 2*len(PAGES[sym]) and all(x == both[0] for x in both), "Inconsistent readings")
    return dict(source=source, sha256=checksum, pages=PAGES[sym], published=stamp, clause=both[0])


def inspect(base, *, dates=None):
    prior = load(base / ROOT / "opening-classes", CLASSES) if dates is None else dates
    documents = load(base / ISSUES / "review", LITERAL)
    first = load(base / ISSUES / "evidence", FIRST)
    require(pin(prior) == CLASSES and first["sessions"] == SESSION_SHA, "Changed exception list")
    registered = {(r["code"], r["day"]): r for r in documents["rows"]}
    initial = {(r["symbol"], r["day"]): r for r in first["records"]}
    root = base / ISSUES / "listings"
    sources = reuse(base) + [root, root / "additional"]
    _, days, _, read = pinned_sessions(base / DEFAULT.name)
    output = {}
    for item in prior["records"]:
        if item.get("issuer") not in ("merger", "separation"):
            continue
        sym, day = item["symbol"], item["day"]
        row, initial_day = registered[sym[:6], day], initial[sym, day]
        require(sym in PAGES and sym not in output and day in days and pin(row) == item["reading"]
                and row["kind"] == item["issuer"] and row["earlier"] and row["full"] and row["outside"]
                and initial_day["state"] == "missing" and initial_day["issue_fen"] is None,
                "Unexpected corporate action or missing reference")
        path, = row["versions"]
        report = verify_file(sources, sym, day, row["kind"], path, documents["files"][path])
        bar, = [b for b in read(day, "daily") if b["ts_code"] == sym and b["trade_date"] == day]
        opening = compare_quote(report["clause"], bar)
        output[sym] = dict(day=day, linked=pin(item), timing=item["timing"], slot=item["slot"],
                           range_check=opening, **report)
    require(output.keys() == PAGES.keys(), "Unknown exception")
    paired(output["601188.SH"]["clause"], output["601518.SH"]["clause"])
    return dict(host="server", inputs=SOURCES, records=output, **GUARDS)


def counts(data):
    rows = list(data["records"].values())
    return dict(kinds=Counter(r["clause"]["role"] for r in rows), clocks=sum(r["timing"] for r in rows),
                ranges=sum(bool(r["range_check"]) for r in rows), slots=Counter(r["slot"] for r in rows))


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed special listing evidence")
    if save:
        require(persist(base / ROOT / "special-prices", doc) == PROOF, "Different retained references")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
