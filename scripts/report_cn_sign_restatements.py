"""Check the two differently ordered restatement summaries on their original collecting host."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path

from scripts import cn_statement_units as units
from scripts.cn_comparative_flow import coordinate, digest
from scripts.cn_public_reports import resolve
from scripts.cn_unshared_income import amount, bounds, make_lines, positions
from scripts.report_cn_sign_readings import (
    DEFAULT, FOLDER, LIBRARIES, SAFETY, load, obtain, persist, pin, require, stores,
)

QUANT = "ac3cba680a78d793fac2bdbe650c7a2b114c6d1311a59e6857c32fb2b5d44e95"
FILES = {
    "finalpage/2019-10-31/1207046521.PDF": ["002228", "20190930", [3]],
    "finalpage/2020-08-29/1208325347.PDF": ["600095", "20200630", [5, 6]],
}
LABEL = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
BEFORE, AFTER = "\u8c03\u6574\u524d", "\u8c03\u6574\u540e"
CUMULATIVE = ("\u672c\u62a5\u544a\u671f", "\u4e0a\u5e74\u540c\u671f", "\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b", "\u4e0a\u5e74\u540c\u671f", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf")
HALF = ("\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e", "\u672c\u62a5\u544a\u671f(1-6\u6708)", "\u4e0a\u5e74\u540c\u671f\u8c03\u6574\u540e", BEFORE, "\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)")


def header(pages, period, reader):
    view = {n: make_lines({n: data}, reader) for n, data in pages.items()}
    if period == "20190930":
        rows = view[3]
        require(rows[4]["text"] == "\u221a\u662f\u25a1\u5426" and rows[6]["text"] == "\u4f1a\u8ba1\u5dee\u9519\u66f4\u6b63",
                "Unclear restatement reason")
        top = bounds(rows[15:24], CUMULATIVE)
        lower = bounds(rows[24:25], (BEFORE, AFTER, AFTER)*2)
        require(top and lower and all(lower[a][0] < top[b][0] < lower[a+1][0]
                for a, b in ((0, 1), (3, 4))), "Unclear quarterly and cumulative comparison columns")
        spans = [top[0], *lower[:3], top[3], *lower[3:]]
        require(rows[25]["text"] == "\u8425\u4e1a\u6536\u5165" and rows[27]["text"] == "(\u5143)"
                and rows[28]["text"] == LABEL[:5] and rows[30]["text"] == LABEL[10:] + "(\u5143)",
                "Wrong unit or ownership caption")
        line, prefix, reason, earlier, changed = rows[29], LABEL[5:10], "error_correction", 5, 6
        raw = rows[3:31]
    else:
        require(period == "20200630" and view[6][0]["text"] == "2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a"
                and bounds(view[5][29:30], ("\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01",)), "Wrong half-year unit or running title")
        labels = bounds(view[5][30:35], HALF)
        rows = view[6]
        require(labels and rows[1]["text"].startswith("\u8425\u4e1a\u6536\u5165") and rows[3]["text"] == LABEL[8:],
                "Unclear half-year header or net income caption")
        note = "".join(r["text"] for r in rows[31:37])
        require("\u540c\u4e00\u63a7\u5236\u4e0b\u4f01\u4e1a\u5408\u5e76" in note and "\u5408\u5e76\u8d22\u52a1\u62a5\u8868" in note and "\u8c03\u6574" in note,
                "Changed disclosure about the consolidation basis")
        spans = labels[1:]
        line, prefix, reason, earlier, changed = rows[2], LABEL[:8], "common_control_note", 2, 1
        raw = view[5][29:36] + rows[:7] + rows[31:37]
    require(line["text"].startswith(prefix), "Ownership label outside the numeric row")
    used, left = 0, None
    for x, run in line["runs"]:
        if used >= len(prefix):
            break
        used, left = used + len(run), x
    require(used == len(prefix) and left is not None, "A run combines a caption and amount")
    return dict(line=line, positions=spans, width=len(spans), left=left,
                prefix=len(prefix), earlier=earlier, changed=changed, reason=reason, details=pin(raw))


def signed(row, prefix):
    """All cells are signed decimals with no gaps or hidden signs inside a number."""
    glyphs = row["runs"]
    require("".join(t for _, t in glyphs) == row["text"] and all(len(t) == 1 for _, t in glyphs)
            and 0 < prefix < len(glyphs), "Incomplete glyph line")
    segments = []
    for i, (x, text) in enumerate(glyphs[prefix:], prefix):
        width = x - glyphs[i-1][0]
        require(width > 0, "Overlapping digits")
        if width > 12:
            segments.append([])
        require(segments, "Amount inside label")
        segments[-1].append((i, x, text))
    values, percent = [], []
    for column, group in enumerate(segments):
        text = "".join(t for _, _, t in group)
        if text.endswith("%"):
            percent.append(column)
            text = text[:-1]
        entry = units.number(text)
        require(entry and entry[1] == 2, "Changed decimal precision")
        values.append(entry[0])
    return dict(values=values, percent=percent, spans=[[g[0][1], g[-1][1]] for g in segments],
                starts=[g[0][0] for g in segments], left=glyphs[prefix-1][0])


def checked_ratio(now, then, rate):
    """All rates are displayed in hundredths of one percent."""
    require(then != 0 and (Decimal(10000*(now - then)) / abs(then)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP) == rate, "Inconsistent printed growth rate")


def extract(pages, period):
    a, b = sides = [header(pages, period, r) for r in LIBRARIES]
    require(all(a[k] == b[k] for k in ("width", "prefix", "earlier", "changed", "reason")), "Different table")
    evidence = signed(a["line"], a["prefix"])
    values = evidence["values"]
    require(len(values) == a["width"] and units.other_columns(b["line"], a["line"], evidence)
            and all(positions(h, [evidence]) for h in sides), "Amounts outside the displayed columns")
    now = a["changed"] - 2 if period == "20190930" else 0
    if period == "20190930":
        require(len(values) == 8 and evidence["percent"] == [3, 7], "Missing growth markers")
        checked_ratio(values[0], values[2], values[3])
    else:
        require(len(values) == 4 and not evidence["percent"], "Misplaced half-year rate")
    checked_ratio(values[now], values[a["changed"]], values[-1])
    tokens = [amount(values[k]) for k in (now, a["changed"], a["earlier"])]
    require(tokens[1] != tokens[2], "No adjustment in displayed row")
    return dict(before_first=a["earlier"] < a["changed"], reason=a["reason"], monetary=tokens,
                pages=sorted(pages), readers=[pin(t) for t in sides], cells=pin(evidence))


def audit(base, *, refresh=False):
    packet = load(base / FOLDER / "readings", QUANT)
    request = obtain(base, "quantitative")
    require(packet["request"] == pin(request), "Unknown quantitative archive")
    archive = base.parent / "takeover-20261224" / "filing-readers30" / "scope-pages"
    records = {}
    for path, (code, period, pages) in FILES.items():
        paper = packet["records"][path]
        f, sha = resolve(path, stores(base))
        require(sha == paper["source"] and request["files"][path][:2] == [code, period]
                and not any(paper["disputes"]) and paper["table"]["status"] == "verified", "Changed input")
        points = {n: coordinate(f, sha, n, archive, refresh=refresh) for n in pages}
        result = extract(points, period)
        require(sha == digest(f) and all(r["printed"] == result["monetary"][:2]
                for r in paper["table"]["tables"].values()), "Different consolidated result on primary table")
        records[path] = dict(result, source=sha, positions=pin([[n, pin(x)] for n, x in points.items()]))
    return dict(host="quantitative", records=records, source=QUANT, **SAFETY)


def report(base, *, save=False, refresh=False):
    packet = audit(base, refresh=refresh)
    if save:
        persist(base / FOLDER / "restatements", packet)
    return dict(proof=pin(packet), documents=len(packet["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
