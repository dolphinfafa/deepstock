"""Read the earlier receipt, not just the headline, for incomplete monthly C1 timings."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
import gzip
import json
from pathlib import Path
import re

from scripts.cn_monthly_minute_notices import combine, content, extract
from scripts.cn_public_reports import URL, resolve
from scripts.report_cn_listing_readings import available
from scripts.report_cn_monthly_halt_candidates import (
    BASE, DISAGREE, PROOF as PRIOR, ROOT, SAFETY, WIDTHS, keyed, load, persist, pin, require,
)
from scripts.report_cn_monthly_halt_corroboration import EVIDENCE, FOCUS, FOCUS_SHA, PAST, PAST_SHA
from scripts.report_cn_status_evidence import HALT, HALT_SHA, memo_match, published, text_sha256


PROOF = "433bc663cd9b58fdd846e602e4a881827fbaf53baaf08e76f6440528ea211991"
WORDS = "\u80a1\u7968\u4ea4\u6613\u5f02\u5e38\u6ce2\u52a8\u516c\u544a"
HOUR = "\u505c\u724c\u4e00\u5c0f\u65f6"
ACTUAL = {
    ("000033.SZ", "20121205"): ("afternoon", "\u4e0b\u5348\u8d77\u505c\u724c"),
    ("002260.SZ", "20130401"): ("morning", "\u4e0a\u5348\u5373\u65f6\u505c\u724c"),
    ("600086.SH", "20130401"): ("start_1300", "\u4e0b\u53481\u70b9\u8d77\u505c\u724c"),
    ("002089.SZ", "20130806"): ("start_1300", "13:00\u8d77\u505c\u724c"),
}
RESUME = "\u80a1\u7968\u4e8e\u520a\u767b\u672c\u516c\u544a\u7684\u5f53\u65e5\u4e0a\u534810:30\u590d\u724c"


def terms(day):
    dt = date.fromisoformat(day)
    return f"{dt.year}\u5e74{dt.month}\u6708{dt.day}\u65e5"


def explicit(text, day):
    """The row has a date, but the announcement might describe a different day."""
    dt = date.fromisoformat(day)
    short = f"{dt.month}\u6708{dt.day}\u65e5\u4e0a\u5348"
    dated = re.escape(dt.isoformat())+"|"+re.escape(short)
    value = (r"(?:\u56e0)?\u520a\u767b"+WORDS+r",(?:"+dated+r")0?9:30-10:30"
             r"(?:\u505c\u724c(?:\u4e00\u5c0f\u65f6)?)?(?:,\u505c\u724c\u4e00\u5c0f\u65f6)?")
    return bool(re.fullmatch(value, text))


def bulletin(symbol, day, items):
    headings, bodies, mentions, times = [], [], [], []
    for j, (head, body) in enumerate(items):
        for target, value in ((headings, head), (bodies, body)):
            if explicit(value, day):
                target.append([j, pin(value)])
            if HOUR in value:
                mentions.append(pin(value))
        clause = extract(symbol, day, head, body)
        if clause:
            times.append(dict(row=j, **clause))
    review = combine(times)
    require(not review["conflict"] and not (review["periods"] and (headings or bodies)),
            "Competing statements on a retained bulletin")
    return dict(rows=pin(items), headline=headings, body=bodies, hour_mentions=len(set(mentions)), **review)


def check_text(key, publication, label, texts, page):
    s, d = key
    require(set(texts) == {"pypdf", "pdfium"} and all(1 <= page <= len(v) and s[:6] in "".join(v)
            for v in texts.values()), "Missing issuer or page in either reading")
    if label == "volatility_notice":
        return "title_only"
    if label == "resumed_1030":
        require(s == "000585.SZ" and d in ("20120504", "20120802") and publication == d,
                "Different publication date or resumption")
        kind, term = "resume_1030", RESUME
    else:
        require(key in ACTUAL and d <= publication, "No registered actual clause")
        kind, text = ACTUAL[key]
        term = terms(d)+text
    require(all(term in v[page-1] for v in texts.values()), "Different printed clock or operative date")
    return kind


def issuer(row, memo, base, cache):
    if not memo["source"]:
        require(not memo["issuer_page"] and not memo["document_sha256"], "Missing registered issuer source")
        return None
    publication = published(memo["source"])
    page = int(memo["issuer_page"])
    path, version = resolve(memo["source"].removeprefix(URL), [base / EVIDENCE.name])
    require(version == memo["document_sha256"], "Changed registered issuer notice")
    readings, proof = available(path, version, cache)
    require(proof["complete"] and page <= proof["pages"], "Earlier report has missing pages")
    key = row["symbol"], row["day"]
    checked = check_text(key, publication, memo["issuer_evidence"], readings, page)
    return dict(day=publication, receipt=version, readings=pin(proof), page=page, evidence=checked,
                printed=[pin(readings[k][page-1]) for k in ("pdfium", "pypdf")])


def table(source, version):
    require(text_sha256(source) == version, "Changed registered table")
    records = list(csv.DictReader(source.read_text(encoding="ascii").splitlines()))
    lookup = {(r["symbol"], r["session"]): r for r in records}
    require(len(lookup) == len(records), "Repeated earlier notice")
    return lookup


def inspect(base, cache):
    diagnostics = load(base / ROOT / "candidates", PRIOR)
    require(diagnostics["scope"] == "retrospective", "Wrong interruption inventory")
    files = [r for r in diagnostics["records"] if r["slot"] in WIDTHS and not r["candidate_seconds"]]
    previous = table(HALT, HALT_SHA)
    groups = {g: table(path, version) for g, path, version in (("past", PAST, PAST_SHA), ("focus", FOCUS, FOCUS_SHA))}
    require(len(keyed(files)) == 65 and not groups["past"].keys() & groups["focus"].keys(),
            "Different unresolved date set")
    result = []
    for r in files:
        s, d = k = r["symbol"], r["day"]
        focus = r["slot"] in WIDTHS[:2]
        earlier = previous.get(k)
        require(bool(earlier) == focus and r["opening_withheld"], "Changed monthly role")
        if k in DISAGREE:
            require(r["category"] == "period_conflict" and not focus, "Unexpected retained conflict")
            continue
        group, = [g for g, v in groups.items() if k in v]
        memo = groups[group][k]
        require(memo["assessment"] == r["evidence"]["heading"] and memo["slot"] == r["slot"],
                "Changed earlier source or calendar role")
        if earlier and earlier["issuer_source"]:
            require(earlier["issuer_source"] == memo["source"] and earlier["issuer_sha256"] == memo["document_sha256"],
                    "Month-edge issuer mismatch")
        root = base / EVIDENCE.name
        memo_match(memo, root, group)
        n = re.search(r"bw_([0-9]+)\.shtml$", memo["memo_source"])[1]
        raw = gzip.decompress((root / group / "memo" / s[:6] / (n+".gz")).read_bytes())
        bounds, _, items = content(raw, s, d)
        require(bounds[0] <= d <= bounds[1] and items, "Missing historical page")
        result.append(dict(symbol=s, day=d, stage=r["slot"], old=pin(r), focus=focus, label=memo["assessment"],
                           source=memo["memo_source"], inputs=[pin(memo), pin(earlier)], page=memo["memo_sha256"],
                           news=earlier["public_time"] if earlier else None, issuer=issuer(r, memo, base, cache),
                           notice=bulletin(s, d, items), opening_withheld=True))
    require(len(result) == 63 and sum(r["focus"] for r in result) == 13, "Changed incomplete set")
    return dict(host="server", inputs=[PRIOR, PAST_SHA, FOCUS_SHA, HALT_SHA], records=result, **SAFETY)


def profile(rows):
    clips = [r["notice"] for r in rows]
    return dict(dates=len(rows), pages=len({r["page"] for r in rows}), hours=sum(bool(v["body"]) for v in clips),
                headings=sum(bool(v["headline"]) for v in clips),
                headline_only=sum(bool(v["headline"] and not v["body"]) for v in clips),
                duration_only=sum(bool(v["hour_mentions"] and not (v["body"] or v["headline"])) for v in clips),
                explicit=sum(bool(v["periods"]) for v in clips), signed=sum(v["signed"] for v in clips),
                periods=sum(len(v["periods"]) for v in clips),
                issuer=Counter(r["issuer"]["evidence"] if r["issuer"] else "absent" for r in rows))


def counts(rows):
    return dict(all=profile(rows), edges=profile([r for r in rows if r["focus"]]))


def report(base=BASE, *, cache, save=False):
    doc = inspect(base, cache)
    require(pin(doc) == PROOF, "Different date-specific evidence")
    if save:
        persist(base / ROOT / "edge-notices", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
