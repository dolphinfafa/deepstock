"""Read dated periodic excerpts and two IPO summaries without supplier fields."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.report_cn_other_leads import NUMBER, amount, compact, numeric, period_head, plain
from scripts.cn_prior_text import VERSIONS, extract
from scripts.capture_cn_dated_excerpts import (
    DEFAULT, EXCERPTS, LISTINGS, FOLDER, REQUEST, SAFETY, collect, load, persist, pin, require, resolve, stores,
)

CAPTURE = "45a5d70b057926379cad0c85f866215e54cc9f99fd732e827c123cfee4233ed3"


def files(base):
    require(collect(base)["proof"] == CAPTURE, "Different excerpt receipts")
    verified = load(base / FOLDER / "verified", CAPTURE)
    roots = stores(base)
    for path, (sha, clock, size) in sorted({**verified["new"], **verified["previous"]}.items()):
        file, actual = resolve(path, roots)
        require(actual == sha and file.stat().st_size == size, "Different original")
        result = extract(file)
        require(not any(result["issues"].values()) and result["readers"] == VERSIONS
                and len(result["pages"]["pypdf"]) == len(result["pages"]["pdfium"]) > 0, "Missing native page")
        yield path, sha, result


SPEC = {
    "60912885": ("\u4e0a\u6d77\u8d85\u65e5\u592a\u9633\u80fd\u79d1\u6280\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2012\u5e74\u7b2c\u4e00\u5b63\u5ea6\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", 5, 1, "MM%"),
    "1204078588": ("\u4e2d\u5175\u7ea2\u7bad\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2017\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", 9, 3, "M%M%"),
    "1207704379": ("\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2019\u5e74\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 7, 2, "MM%M"),
    "1207704381": ("\u91d1\u6d32\u6148\u822a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2020\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a\u6b63\u6587", 8, 3, "MM%"),
    "1208355661": ("\u661f\u671f\u516d\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2020\u5e74\u534a\u5e74\u5ea6\u62a5\u544a\u6458\u8981", 6, 1, "MM%"),
}
PARENT = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
PC = re.compile(r"[+-]?(?:[1-9]\d{0,2}(?:,\d{3})+|[1-9]\d*|0)\.\d{2}%")


def cells(section, caption, layout):
    """Bind the row, width and printed percentages before interpreting a monetary column."""
    lines = [plain(t).strip() for t in section.splitlines() if t.strip()]
    found = []
    for i, line in enumerate(lines):
        parts = line.split()
        j = next((j for j, value in enumerate(parts) if NUMBER.fullmatch(value)), None)
        if j is None:
            continue
        lead = "".join(parts[:j])
        if not any(compact("".join(lines[z:i]) + lead) == caption for z in range(max(0, i-4), i+1)):
            continue
        items = parts[j:]
        require(len(items) == len(layout), "Incorrect number of excerpt fields")
        tokens = []
        for item, field in zip(items, layout, strict=True):
            if field == "M":
                tokens.append(numeric(item))
            else:
                require(field == "%" and PC.fullmatch(item), "Unverified percentage column")
                tokens.append(None)
        found.append(tokens)
    require(len(found) == 1, "Missing or ambiguous excerpt row")
    return found[0]


SUBLINES = ("\u8425\u4e1a\u6536\u5165", PARENT, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca\u7684\u51c0\u5229\u6da6", "\u7ecf\u8425\u6d3b\u52a8\u4ea7\u751f\u7684\u73b0\u91d1\u6d41\u91cf\u51c0\u989d")
LINES = ("revenue", "parent", "adjusted", "cash")


def published_totals(annual, interim, *, full=False):
    """Do not substitute a quarterly sum for a different annual amount."""
    period_head(compact(interim), ["\u5355\u4f4d:\u5143", "\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6", *SUBLINES,
                                   "\u4e0a\u8ff0\u8d22\u52a1\u6307\u6807\u6216\u5176\u52a0\u603b\u6570", "\u5b58\u5728\u91cd\u5927\u5dee\u5f02", "\u25a1\u662f\u221a\u5426"])
    result = {}
    for name, label in zip(LINES, SUBLINES, strict=True):
        original = cells(annual, label + ("(\u5143)" if full else ""), "MM%M")[0]
        four = cells(interim, label, "MMMM")
        delta = original - sum(four)
        result[name] = dict(annual=amount(original), four=pin(four), sum=amount(sum(four)), equal=delta == 0,
                            direction=(delta > 0)-(delta < 0), within_two_fen=abs(delta) <= 2)
    return result


def periodic(pages, path):
    tag = Path(path).stem
    code, period, _ = EXCERPTS[path]
    issuer, label, count, i, layout = SPEC[tag]
    require(len(pages) == count, "Wrong periodic excerpt length")
    period_head(compact(pages[0]), [issuer, label, "\u8bc1\u5238\u4ee3\u7801:" + code])
    sec = pages[i-1]
    header = compact(sec)
    head = "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u548c\u8d22\u52a1\u6307\u6807"
    parent = PARENT + "(\u5143)"
    sales = "\u8425\u4e1a\u6536\u5165(\u5143)"
    pos = 0
    if tag == "60912885":
        sales = "\u8425\u4e1a\u603b\u6536\u5165(\u5143)"
        expected = ["\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u53ca\u8d22\u52a1\u6307\u6807\u5355\u4f4d:\u5143", "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f\u589e\u51cf\u53d8\u52a8(%)", sales, parent, "\u7ecf\u8425\u6d3b\u52a8\u4ea7\u751f\u7684\u73b0\u91d1\u6d41\u91cf\u51c0\u989d(\u5143)"]
    elif tag == "1204078588":
        expected = [head, "\u540c\u4e00\u63a7\u5236\u4e0b\u4f01\u4e1a\u5408\u5e76", "\u8c03\u6574\u524d\u8c03\u6574\u540e\u8c03\u6574\u540e", "\u672c\u62a5\u544a\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf",
                    "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf", sales, parent, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca"]
        pos = 2
    elif tag == "1207704379":
        sales, parent = "\u8425\u4e1a\u6536\u5165", PARENT
        expected = [head, "\u8fd1\u4e09\u5e74\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e\u548c\u8d22\u52a1\u6307\u6807", "\u25a1\u662f\u221a\u5426", "\u5355\u4f4d:\u5143", "2019\u5e742018\u5e74\u672c\u5e74\u6bd4\u4e0a\u5e74\u589e\u51cf2017\u5e74",
                    sales, parent, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca"]
    else:
        expected = [head, "\u25a1\u662f\u221a\u5426", "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf", sales, parent,
                    "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca"]
    period_head(header, expected)
    quarters = None
    if tag == "1207704379":
        rows = sec.splitlines()
        split = [n for n, row in enumerate(rows) if compact(row) == "(2)\u5206\u5b63\u5ea6\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e"]
        require(len(split) == 1, "Missing quarter subheading")
        sec = "\n".join(rows[:split[0]])
        tail = "\n".join(rows[split[0]:])
        period_head(compact(tail), ["\u5206\u5b63\u5ea6\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e", "\u5355\u4f4d:\u5143", "\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6",
                                    sales, parent, "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u6263\u9664\u975e\u7ecf\u5e38\u6027\u635f\u76ca"])
        quarters = published_totals(sec, tail)
    revenue = cells(sec, sales, layout)
    values = cells(sec, parent, layout)
    if quarters:
        require([quarters[name]["annual"] for name in LINES[:2]] == [amount(revenue[0]), amount(values[0])],
                "Changed annual fields")
    return dict(issuer=code, period=period, column=pos, page=i, unit=1, layout=layout, value=amount(values[pos]),
                rows=pin([revenue, values, quarters]), quarters=quarters, signature=check_dates(pages, tag), publication=None)


def check_dates(pages, tag):
    """Search the two dates under dispute without using a signing date as a release."""
    text = compact("".join(pages)).translate(str.maketrans("\u25cb\u3007O\u96f6", "0000"))
    if tag in ("1207704379", "1207704381"):
        require(not re.search(r"(?:2020|\u4e8c0\u4e8c0)\u5e74(?:0?4\u670830|0?5\u67080?1|\u56db\u6708\u4e09\u5341|\u4e94\u6708\u4e00)\u65e5", text),
                "Review potential April or May date")
    if tag == "1208355661":
        require(text.endswith("\u4e8c0\u4e8c0\u5e74\u516b\u6708\u4e8c\u5341\u516b\u65e5") and "\u8463\u4e8b\u957f:" in text[-48:]
                and not re.search(r"(?:2020|\u4e8c0\u4e8c0)\u5e74(?:0?8\u670831|0?9\u67080?1|\u516b\u6708\u4e09\u5341\u4e00|\u4e5d\u6708\u4e00)\u65e5", text),
                "Review potential August or September date")
        return "20200828"
    return None


def prospectus(pages, path):
    require(path in LISTINGS and len(pages) == 84, "Wrong abbreviated document")
    period_head(compact(pages[1]), ["\u6000\u96c6\u767b\u4e91\u6c7d\u914d\u80a1\u4efd\u6709\u9650\u516c\u53f8", "\u62db\u80a1\u610f\u5411\u4e66\u6458\u8981", "\u53d1\u884c\u4eba\u58f0\u660e"])
    period_head(compact(pages[15]), ["\u672a\u7ecf\u5ba1\u8ba1\u76842013\u5e74\u4e09\u5b63\u5ea6\u8d22\u52a1\u62a5\u544a", "\u5ba1\u9605\u62a5\u544a", "\u7b2c\u5341\u4e8c\u8282", "2013\u5e741\u81f39\u6708",
                                     "\u622a\u81f32013\u5e749\u670830\u65e5", "\u4ed4\u7ec6\u9605\u8bfb\u76f8\u5173\u90e8\u5206"])
    period_head(compact(pages[55]), ["2013\u5e741-6\u6708", "2012\u5e74\u5ea6", "2011\u5e74\u5ea6", "2010\u5e74\u5ea6", "\u51c0\u5229\u6da6"])
    mention = []
    for i, page in enumerate(pages, 1):
        body = compact(page)
        if re.search(r"2013\u5e74(?:1[-\u81f3~]9|1\u6708[-\u81f3~]9|[\u4e093]\u5b63\u5ea6|7[-\u81f3~]9|\u524d[\u4e093])", body):
            mention.append(i)
    require(mention == [2, 14, 16], "Unreviewed interim reference")
    return dict(issuer="002715", period="20130930", references=mention, half_year=56, pointer=16,
                value=None, publication=None)


def report(base=DEFAULT, *, save=False, progress=False):
    records = {}
    for path, sha, result in files(base):
        reader = periodic if path in EXCERPTS else prospectus
        a, b = [reader(result["pages"][key], path) for key in ("pdfium", "pypdf")]
        require(a == b, "Reader disagreement on excerpt")
        records[path] = dict(**a, source=sha, text=pin(result), day=path[10:20].replace("-", ""))
        if progress:
            print("verified", Path(path).stem, bool(a["value"]), flush=True)
    require(records.keys() == EXCERPTS.keys() | LISTINGS.keys(), "Missing excerpt")
    packet = dict(host="quantitative", capture=CAPTURE, selection=REQUEST, versions=VERSIONS, records=records, **SAFETY)
    if save:
        persist(base / FOLDER / "fields", packet)
    return dict(proof=pin(packet), documents=len(records), native=sum(bool(x["value"]) for x in records.values()),
                signed_dates=sum(bool(x.get("signature")) for x in records.values()),
                quarter_conflicts=[n for item in records.values() if item.get("quarters")
                                   for n, v in item["quarters"].items() if not v["equal"]], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
