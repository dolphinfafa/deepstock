"""Check restored trading and first-day clauses in the fixed nine issuer documents and three later notices."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
import gzip
import json
from pathlib import Path
import re

from scripts.cn_monthly_minute_source import BASE, SAFETY, pin, require
from scripts.cn_public_reports import URL, resolve
from scripts.report_cn_dated_repairs import persist
from scripts.report_cn_listing_clauses import AREA, LOG, PAGES, archive, available
from scripts.report_cn_opening_checks import NOTICES, NOTICES_SHA, reviewed_notices


ROOT = "cn-monthly-resumptions-20261228"
PROOF = "0953d11595ea02d5a26a31ead6df2c2847763716ea1a7e947825f89c07856358"
REQUESTS = {
    "600455.SH": ("20120703", "20120629", 2, 5),
    "600634.SH": ("20120703", "20120629", 2, 5),
    "000863.SZ": ("20120803", "20120731", 3, 10),
    "000672.SZ": ("20130426", "20130426", 0, 5),
    "000688.SZ": ("20130426", "20130426", 0, 10),
    "000820.SZ": ("20130426", "20130426", 0, 5),
    "600751.SH": ("20130604", "20130531", 2, None),
    "000751.SZ": ("20140806", "20140731", 4, 10),
    "600385.SH": ("20140806", "20140731", 4, 5),
}
EXTRA = {
    "000672.SZ": ("finalpage/2013-04-26/62427189.PDF", "3dc50845fab2ba345cc68b1991cd514bc111ffaf804041847c163c5d8f4d517e"),
    "000688.SZ": ("finalpage/2013-04-26/62427993.PDF", "c37119ba4c46dced5cea247e9229edd557a45bc773fd86761644ad382e65978c"),
    "600385.SH": ("finalpage/2014-08-02/1200096190.PDF", "e679eb09cc7a4b2fb4b024489d0f32d5fac713174b3420aeec35e8105b6bff17"),
}
SINGLE = "finalpage/2013-05-28/62529561.PDF"


def literal(session):
    day = date.fromisoformat(session)
    return f"{day.year}\u5e74{day.month}\u6708{day.day}\u65e5"


def wording(symbol, session, text, later=False):
    require(symbol in REQUESTS and session == REQUESTS[symbol][0] and (not later or symbol in EXTRA),
            "Unknown dated exception")
    require(symbol[:6] in text and "\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236" in text, "Missing code or exemption")
    if symbol == "600385.SH" and later:
        old, marker, change = text.partition("\u8865\u5145\u66f4\u6b63\u540e\u7684\u5185\u5bb9:")
        require(marker and all("\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236" in x for x in (old, change)) and
                "\u65b0\u80a1\u4e0a\u5e02\u9996\u65e5\u76d8\u4e2d\u4e34\u65f6\u505c\u724c" in old and "\u8bc1\u5238\u5f02\u5e38\u4ea4\u6613\u5b9e\u65f6\u76d1\u63a7\u7ec6\u5219" in change,
                "Different correction to the halt procedures")
        return dict(terms="corrected_halt", next_percent=None)
    require(literal(session) in text, "Missing exact session")
    if symbol == "600751.SH":
        require("2013\u5e746\u67084\u65e5\u516c\u53f8A\u80a1\u80a1\u7968\u590d\u724c" in text and "\u5f53\u65e5\u516c\u53f8A\u80a1\u80a1\u7968\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236" in text and
                "B\u80a1\u80a1\u4e1c\u8f6c\u589e\u80a1\u4efd\u4e0a\u5e02\u4ea4\u6613\u65e5\u4e3a2013\u5e746\u67087\u65e5" in text, "A and B share dates not distinguished")
        return dict(terms="separate_classes", next_percent=None)
    if symbol == "000672.SZ" and later:
        require("\u8bc1\u5238\u7b80\u79f0\u81ea2013\u5e744\u670826\u65e5\u8d77\u53d1\u751f\u53d8\u66f4" in text and "\u4e0a\u5cf0\u6c34\u6ce5" in text, "Different abbreviation")
    if symbol == "600385.SH":
        require("\u65b0\u80a1\u4e0a\u5e02\u9996\u65e5\u76d8\u4e2d\u4e34\u65f6\u505c\u724c" in text, "Changed initial halt reference")
    tail = text.split("\u4e0d\u8bbe\u6da8\u8dcc\u5e45\u9650\u5236", 1)[1][:210]
    expected = 10 if later else REQUESTS[symbol][3]
    match = re.search(r"(?:\u6b21\u65e5\u8d77|\u7b2c\u4e8c\u4e2a\u4ea4\u6613\u65e5|\u4e0b\u4e00\u4e2a\u4ea4\u6613\u65e5).{0,85}?\u6da8\u8dcc\u5e45(?:\u5ea6)?\u9650\u5236(?:\u4e3a)?(5|10)%", tail)
    require(match and int(match[1]) == expected, "Different following-day terms")
    return dict(terms="later_reminder" if later else "restored", next_percent=expected)


def check(file, version, cache, symbol, session, page, prior, *, later=False):
    texts, proof = available(file, version, cache)
    require(proof["complete"] and set(texts) == {"pdfium", "pypdf"} and
            1 <= page <= proof["pages"] and (prior is None or proof == prior["proof"]), "Changed document text")
    outcomes = [wording(symbol, session, texts[k][page-1], later) for k in ("pdfium", "pypdf")]
    require(outcomes[0] == outcomes[1], "Conflicting clause readings")
    return dict(page=page, version=version, text=proof["texts"], **outcomes[0])


def inspect(base, cache):
    notices = reviewed_notices()
    with NOTICES.open(encoding="ascii", newline="") as f:
        original = {(v["symbol"], v["session"]): v for v in csv.DictReader(f)}
    files, originals, ledger = archive(base, "quantitative")
    readings = json.loads(gzip.decompress((base / AREA / "readings" / (PAGES+".json.gz")).read_bytes()))
    require(pin(readings) == PAGES and readings["receipts"] == ledger == LOG and
            readings["input"] == pin(files) and readings["records"].keys() == originals.keys() and
            SINGLE not in originals, "Changed original announcement collection")
    extra_base = base / ROOT
    require((extra_base / "attempt.txt").read_text(encoding="ascii").splitlines() == [SINGLE],
            "Different additional request")
    rows = []
    for s, (d, cut, offset, _) in REQUESTS.items():
        source = original[s, d]
        path = source["source"].removeprefix(URL)
        stamp = notices[s, d]
        require(stamp == source["publication"] < d and source["date_page"] == source["rule_page"] and
                path[10:20].replace("-", "") == stamp, "Different original page or day")
        file, version = originals[path] if path != SINGLE else resolve(path, [extra_base])
        require(version == source["document_sha256"], "Changed PDF version")
        initial = check(file, version, cache, s, d, int(source["rule_page"]), readings["records"].get(path))
        following = None
        if s in EXTRA:
            other, expected = EXTRA[s]
            revised = other[10:20].replace("-", "")
            file, version = originals[other]
            require(version == expected and stamp < revised <= d, "Wrong original or later version")
            change = check(file, version, cache, s, d, 1, readings["records"][other], later=True)
            following = dict(publication=revised, source=other, **change)
        rows.append(dict(symbol=s, day=d, cutoff=cut, offset=offset, publication=stamp,
                         before_cut=stamp < cut, on_cut=stamp == cut, primary=initial, later=following,
                         notice=pin(source), source=path))
    require(len(rows) == 9 and sum(bool(v["later"]) for v in rows) == 3, "Incomplete calendar exceptions")
    single = json.loads((extra_base / "pdf/62529561.json").read_bytes())
    return dict(host="quantitative", inputs=[NOTICES_SHA, LOG, PAGES, pin(single)], records=rows, **SAFETY)


def counts(rows):
    return dict(days=len(rows), cutoff=sum(not r["offset"] for r in rows), earlier=sum(r["before_cut"] for r in rows),
                same=sum(r["on_cut"] for r in rows), initial=Counter(r["primary"]["terms"] for r in rows),
                later=Counter(r["later"]["terms"] for r in rows if r["later"]),
                change=sum(bool(r["later"] and r["later"]["next_percent"] and
                                r["later"]["next_percent"] != r["primary"]["next_percent"]) for r in rows))


def report(base=BASE, *, cache, save=False):
    doc = inspect(base, cache)
    require(pin(doc) == PROOF, "Changed trading resumption evidence")
    if save:
        persist(base / ROOT / "clauses", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
