"""Read same-day excerpt columns on the host with the original PDF, without any supplier amount."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.cn_primary_excerpt_audit import load
from scripts.cn_primary_excerpt_files import (
    CONFIRMED, DEFAULT, INVENTORY, LEDGER, MANIFEST, ROOT, SAFETY, SELECTION, SERVER, persist, pin, receipts,
    require, resolve, sources, stores,
)
from scripts.cn_prior_text import VERSIONS, extract
from scripts.report_cn_excerpt_fields import NUMBER, PARENT, amount, compact, numeric, period_head, plain
from scripts.report_cn_layout_review import DATING, FORMS, INDICATOR, LEGAL, YEARS, caption

READINGS = {"server": "b6927ed285f561688a5a6285b3d9e7224faf580075519826192399e406657e8b",
            "quantitative": "1775d8e7d2d324f088952ad01c2ef97d13d2617e669949cee64f1d6dc0f620b9"}
PERCENT = re.compile(r"[+-]?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[1-9][0-9]*|0)\.[0-9]{1,2}%")
BOUND = {
    "60133778": (6, 1, "20110930", "MMM%MMM%", 6, "adjusted_comparative",
                 "b02faa052cde9e297a39b89dc2f1d6e423e538fdf21bfc765292bd4a1774bb7c"),
    "63013633": (4, 1, "20130630", "MM%", 0, "current",
                 "dc57f4374479247dbc60d502a5d3086b19868d4480fc182f85759620a8e1f52e"),
    "63200110": (22, 3, "20130930", "M%M%", 2, "current",
                 "dc57f4374479247dbc60d502a5d3086b19868d4480fc182f85759620a8e1f52e"),
    "1205545624": (14, 3, "20180930", "M%M%", 2, "current",
                   "dbc27fc2b5c4a40631672e85c8ce275ab8b17c79e08da40ad96836c61abe14c2"),
    "1207671443": (5, 2, "20200331", "MMR", 1, "comparative",
                   "5d3d00dbe764857f2f31f9d38ddff6dedd59f33faaaf8ee211661866e03f9cf8"),
}


def locate(lines, heading, layout):
    """Require a complete ownership label. Retain signs and all sibling cells on their physical line."""
    hits = []
    for pos, line in enumerate(lines):
        fields = line.split()
        j = next((n for n, t in enumerate(fields) if NUMBER.fullmatch(t)), None)
        if j is None:
            continue
        lead = "".join(fields[:j])
        starts = [k for k in range(max(0, pos-4), pos+1) if compact("".join(lines[k:pos]) + lead) == heading]
        if not starts:
            continue
        parts = fields[j:]
        require(len(starts) == 1 and len(parts) == len(layout), "Ambiguous excerpt location or split amount")
        tokens = []
        for char, value in zip(layout, parts, strict=True):
            if char == "M":
                tokens.append(amount(numeric(value)))
            else:
                ratio = (char == "%" and PERCENT.fullmatch(value)) or (char == "R" and NUMBER.fullmatch(value))
                require(ratio, "Invalid printed percentage field")
                tokens.append(None)
        hits.append(dict(start=starts[0]+1, stop=pos+1, source=pin(lines[starts[0]:pos+1]),
                         fields=pin(parts), tokens=tokens))
    require(len(hits) == 1, "No unique exact excerpt caption")
    return hits[0]


def markers(stem):
    if stem == "60133778":
        return ["\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u53ca\u8d22\u52a1\u6307\u6807", "\u5355\u4f4d:\u5143", "2011\u5e747-9\u6708", "2010\u5e747-9\u6708",
                "2011\u5e741-9\u6708", "2010\u5e741-9\u6708", "\u8c03\u6574\u524d\u8c03\u6574\u540e\u8c03\u6574\u524d\u8c03\u6574\u540e"]
    if stem == "63013633":
        return ["\u4e3b\u8981\u8d22\u52a1\u6570\u636e", "\u25a1\u662f\u221a\u5426", "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)"]
    if stem in ("63200110", "1205545624"):
        end = "(%)" if stem == "63200110" else ""
        return ["\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u548c\u8d22\u52a1\u6307\u6807", "\u25a1\u662f\u221a\u5426", "\u672c\u62a5\u544a\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf" + end,
                "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf" + end]
    require(stem == "1207671443", "Unregistered report")
    return ["\u4e3b\u8981\u8d22\u52a1\u6570\u636e", "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u7ecf\u8425\u6d3b\u52a8\u4ea7\u751f\u7684\u73b0\u91d1\u6d41\u91cf\u51c0\u989d",
            "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)"]


def read(pages, stem, item):
    length, index, period, layout, column, kind, issuer = BOUND[stem]
    require(len(pages) == length and caption(pages, period) == "exact", "Different printed period")
    first = compact(pages[0])
    legal = {pin(m[1]) for line in pages[0].splitlines()[:20] if (m := LEGAL.match(compact(line)))}
    label = "\u62a5\u544a\u6458\u8981" if period.endswith("0630") else "\u62a5\u544a\u6b63\u6587"
    title_form = period[:4] + r"\u5e74?" + FORMS[period[4:]] + label
    require(legal == {issuer} and set(INDICATOR.findall(first)) == {item["code"]}
            and re.search(title_form, first[:1350].translate(YEARS).translate(DATING)),
            "Unverified printed issuer, role or security code")
    entry = pages[index-1]
    raw = [plain(line).strip() for line in entry.splitlines() if line.strip()]
    unit = "" if stem == "1207671443" else "(\u5143)"
    revenue = ("\u8425\u4e1a\u603b\u6536\u5165" if stem == "60133778" else "\u8425\u4e1a\u6536\u5165") + unit
    title = PARENT + unit
    first_row = locate(raw, revenue, layout)
    second_row = locate(raw, title, layout)
    require(first_row["stop"] + 1 == second_row["start"], "Displaced ownership row")
    header = compact("".join(raw[:first_row["start"]-1]))
    period_head(header, markers(stem))
    require(compact(entry).count(title) == 1, "Competing ownership label")
    return dict(heading=pin(first), header=pin(header), first=first_row, second=second_row, issuer=issuer,
                period=period, unit=1, kind=kind, page=index, layout=layout, column=column,
                value=second_row["tokens"][column])


def agreement(views):
    require(set(views) == {"pdfium", "pypdf"}, "Unexpected reader set")
    a, b = [views[k] for k in ("pdfium", "pypdf")]
    require(all(a[k] == b[k] for k in ("issuer", "period", "unit", "kind", "page", "layout", "column", "value"))
            and all(a[k]["tokens"] == b[k]["tokens"] and a[k]["fields"] == b[k]["fields"]
                    for k in ("first", "second")) and a["value"], "Different complete printed rows")
    require(a["second"]["tokens"][a["column"]] == a["value"], "Selected a different column")
    return {k: a[k] for k in ("issuer", "period", "unit", "kind", "page", "layout", "column", "value")}


def collect(base, host):
    root = base / ROOT
    if host == "server":
        stored = load(root / "inventory", INVENTORY)
        require(stored["selected"] == MANIFEST and set(stored["held"]) == {SERVER}, "Different held report")
        originals = stored["held"]
    else:
        require(host == "quantitative", "Wrong host")
        ledger = receipts(root, sources(base))
        require(pin(ledger) == LEDGER and load(root / "files", CONFIRMED)["ledger"] == ledger, "Changed receipts")
        originals = {p: v[0] for p, v in ledger.items()}
    results = {}
    for path, sha in sorted(originals.items()):
        file, version = resolve(path, stores(base))
        require(version == sha, "Changed report")
        data = extract(file)
        require(digest(file) == sha and data["readers"] == VERSIONS and not any(data["issues"].values()),
                "Different reader, report or page failure")
        views = {k: read(pages, Path(path).stem, MANIFEST[path]) for k, pages in data["pages"].items()}
        results[path] = dict(source=sha, raw=pin(data), views=views, fields=agreement(views))
    return dict(host=host, selection=SELECTION, inventory=INVENTORY, records=results, **SAFETY)


def report(host, base=DEFAULT, *, save=False):
    packet = collect(base, host)
    require(pin(packet) == READINGS[host], "Changed scanned companion evidence")
    if save:
        persist(base / ROOT / "readings", packet)
    return dict(proof=pin(packet), host=host, reports=len(packet["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
