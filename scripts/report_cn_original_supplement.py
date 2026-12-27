"""Recheck unresolved C1 reports in the original document stores, with no supplier amounts."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import shutil

from scripts.cn_prior_annual_fields import document as annual, signed
from scripts.cn_prior_fields import document
from scripts.cn_prior_text import VERSIONS
from scripts.report_cn_correction_evidence import MONEY, amount
from scripts.report_cn_other_leads import plain, compact
from scripts.report_cn_later_releases import read_original
from scripts.report_cn_other_controls import DEFAULT, FOLDER, READINGS, SAFETY, load, persist, pin, require, roster
from scripts.report_cn_other_readings import RESERVE, stores
from scripts.report_cn_unshared_pages import lookup, common

UNREAD = {
    "server": "922718fb3e6c635a9a27afae1a1bac6612ad3611f777250ee2135d1eacca9112",
    "quantitative": "194368cdaa461f7d4b1fb3b7ff3ecd31c322c36da46984e1fc5d8643616cbf80",
}


def selected(base, host):
    files = roster(base, host)
    packet = load(base / FOLDER / "readings", READINGS[host])
    require(packet["assignment"] == pin(files) and packet["host"] == host and packet["versions"] == VERSIONS
            and packet["results"].keys() == files.keys(), "Wrong host or reading set")
    subset = {}
    for path, v in sorted(packet["results"].items()):
        require(v["complete"] and v["source"] == files[path][3], "Report changed")
        if not v["native"] and v["table"]["status"] == "none":
            subset[path] = [*files[path][:3], pin(v)]
    require(pin(subset) == UNREAD[host], "Changed set of unresolved readings")
    return {k: (files[k], packet["results"][k]) for k in subset}


LISTED = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
BANK = "\u5f52\u5c5e\u4e8e\u672c\u884c\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
ORDINARY = "\u5f52\u5c5e\u4e8e\u516c\u53f8\u666e\u901a\u80a1\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
CURRENCIES = re.compile("\u7f8e\u5143|\u6e2f\u5143|\u6e2f\u5e01|\u65e5\u5143|\u6b27\u5143")
INTEGER = r"(?:[1-9]\d{0,2}(?:,\d{3})+|[1-9]\d{3,})"
COLUMNS = re.compile(r"-?" + INTEGER + r"(?:\.\d{2})?$")


def interval(head, end):
    """Index the current cumulative column. Some Q3 displays put a standalone quarter first."""
    year, quarter = end[:4], end[4:]
    previous = str(int(year)-1)
    if quarter == "1231":
        if re.search("\u5206\u5b63\u5ea6|\u7b2c\u56db\u5b63\u5ea6|10-12\u6708|\u5355\u5b63\u5ea6", head):
            return
        if previous + "\u5e74\u672c\u5e74\u6bd4\u4e0a\u5e74\u589e\u51cf" + str(int(year)-2) + "\u5e74\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e" + year + "\u5e74\u62a5\u8868\u6570\u539f\u540c\u671f\u6570" in head:
            return 0
        if year + "\u5e74" + previous + "\u5e74" in head or "\u9879\u76ee\u91d1\u989d" in head and "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e" in head:
            return 0
    if quarter == "0331":
        if ("\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f" in head or "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b" in head
                or "\u672c\u62a5\u544a\u671f" + year + "\u5e741-3\u6708\u4e0a\u5e74\u540c\u671f" + previous + "\u5e741-3\u6708" in head):
            return 0
    if quarter == "0630":
        if ("\u62a5\u544a\u671f(1-6\u6708)\u4e0a\u5e74\u540c\u671f" in head or "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f" in head
                or "\u672c\u62a5\u544a\u671f\u4e0a\u5e74\u540c\u671f\u672c\u62a5\u544a\u671f\u6bd4" + year + "\u5e74\u534a\u5e74\u5ea6\u62a5\u544a" in head and "(1-6\u6708)" in head
                or year + "\u5e741-6\u6708" + previous + "\u5e741-6\u6708" in head
                or "\u622a\u81f3" + year + "\u5e746\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4\u622a\u81f3" + previous + "\u5e746\u670830\u65e5\u6b626\u4e2a\u6708\u671f\u95f4" in head):
            return 0
    if quarter != "0930":
        return
    if ("\u62a5\u544a\u671f(7-9\u6708)\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b(1-9\u6708)" in head
            or year + "\u5e747-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)" + year + "\u5e741-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)" in head
            or "\u672c\u62a5\u544a\u671f" + year + "\u5e747-9\u6708\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b" + year + "\u5e741-9\u6708" in head):
        return 1
    if "\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)" + year + "\u5e741-9\u6708\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)" in head:
        return 2
    if re.search("\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f?\u672b\\(1-9\u6708\\)\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b\\(1-9\u6708\\)", head):
        return 0


def precision(head, caption, code):
    if CURRENCIES.search(head):
        return
    if code == "600036" and caption == BANK and "\u4eba\u6c11\u5e01\u767e\u4e07\u5143" in head:
        return 100_000_000
    if code == "601186":
        if caption == LISTED + "(\u5343\u5143)" or caption == LISTED and "\u5355\u4f4d:\u5343\u5143" in head:
            return 100_000
        if caption in (ORDINARY, LISTED) and "\u5355\u4f4d:\u767e\u4e07\u5143" in head:
            return 100_000_000
        return
    if re.search("\u5355\u4f4d:(?:\u4eba\u6c11\u5e01)?(?:\u5343|\u767e?\u4e07|\u4ebf)\u5143", head):
        return
    if caption == LISTED + "(\u5143)" or caption == LISTED and re.search("\u5355\u4f4d:(?:\u4eba\u6c11\u5e01)?\u5143", head):
        return 100


def decode(text, factor, column):
    """Do not upsample displayed amounts or borrow the sign of a neighbour."""
    if factor == 100:
        if column == 0:
            first = text.split()[0]
            if MONEY.fullmatch(first) and not re.match(r"\s*[)%]", text[len(first):]):
                parsed = signed(first)
                if parsed:
                    return parsed[0], 1
            return
        cells = signed(text)
        if not MONEY.match(text) or len(cells) <= column or column > 1:
            return
        return cells[column], 1
    tokens = text.split()
    if len(tokens) <= column or not COLUMNS.fullmatch(tokens[column]):
        return
    if column and not COLUMNS.fullmatch(tokens[0]):
        return
    if column == 2 and not re.fullmatch(r"-?\d+\.\d+", tokens[1]):
        return
    token = tokens[column].replace(",", "")
    step = factor // (100 if "." in token else 1)
    return int(token.replace(".", "")) * step, step


def summaries(pages, code, end):
    """Return supporting hashes, not the signed printed figures. Require an exact caption."""
    out = []
    previous = []
    for number, page in enumerate(pages[:14], 1):
        lines = [plain(x.strip()) for x in page.splitlines() if x.strip()]
        for j, line in enumerate(lines):
            first = re.search(r"-?\d", line)
            if not first:
                continue
            prefix = line[:first.start()]
            text = line[first.start():]
            for start in range(j, max(-1, j-16), -1):
                caption = compact("".join(lines[start:j]) + prefix)
                if not caption.startswith("\u5f52\u5c5e\u4e8e"):
                    continue
                head = compact("".join((previous[-42:] + lines[:start])[-195:]))[-540:]
                if "\u5206\u5b63\u5ea6" in head[-205:] or "\u9884\u6d4b" in head[-125:]:
                    continue
                factor, column = precision(head, caption, code), interval(head, end)
                if not factor or column is None:
                    continue
                cell = decode(text, factor, column)
                split = False
                if not cell and column == 0 and factor == 100 and len(text) == 1:
                    pieces = []
                    for ch in lines[j:j+25]:
                        if not re.fullmatch(r"[\d.,-]", ch):
                            break
                        pieces.append(ch)
                        if MONEY.fullmatch("".join(pieces)):
                            cell = decode("".join(pieces), factor, column)
                            split = True
                            break
                if not cell:
                    continue
                value, step = cell
                out.append(dict(page=number, column=column, factor=factor, step=step, printed=amount(value),
                                heading=pin(head), split=split, row=pin(compact(caption + text))))
                break
        previous = lines
    return out


def certify(views, supplemental):
    """One continuous token is mandatory. A reconstructed second view must agree on the full cell."""
    def key(row):
        return tuple(row[k] for k in ("page", "column", "factor", "step", "printed"))

    left, right = ({key(x) for x in rows} for rows in views)
    separate = {key(x) for rows in views for x in rows if not x["split"]}
    both = left & right & separate
    values = {(r[3], r[4]) for r in left | right}
    if supplemental:
        require(not any(supplemental["conflict"]) and supplemental["complete"]
                and not supplemental["competing"]
                and (not supplemental["checked_sum"] or supplemental["balanced"]), "Conflicting annual cells")
        values.update((1, row[-1]) for row in supplemental["common"])
    require(len(values) <= 1, "Conflicting current columns")
    if not both and not (supplemental and supplemental["common"]):
        return None, None, []
    step, value = values.pop()
    return step, value, sorted({z[0] for z in both})


def read(base, host, *, refresh=False):
    roots = stores(base)
    area = base.parent / "takeover-20261224" / "filing-readers30"
    output = {}
    for path, ([code, period, day, sha], v) in selected(base, host).items():
        require(shutil.disk_usage(area).free >= RESERVE, "Storage reserve")
        data, tag = read_original(base, roots, path, sha, refresh=refresh)
        native = document(data, code, period, tag)
        scope = common(*(lookup(data["pages"][e]) for e in ("pdfium", "pypdf")))
        require(tag == v["text"] and pin(native) == v["extraction"] and pin(scope) == v["scope"]
                and period < day and path[10:20].replace("-", "") == day, "Different underlying reading")
        extra = annual(data, code, period, tag) if period.endswith("1231") else {}
        views = [summaries(data["pages"][e], code, period) for e in ("pdfium", "pypdf")]
        step, shown, pages = certify(views, extra)
        output[path] = dict(source=sha, receipt=pin(v), views=views, code=code, end=period, day=day,
                            annual=pin(extra) if extra else None, annual_pages=[t[:2] for t in extra.get("common", [])],
                            summary=pages, printed=shown, step=step, split=any(r["split"] for view in views for r in view))
    return output


def report(base, host, *, save=False, refresh=False):
    records = read(base, host, refresh=refresh)
    result = dict(host=host, basis=UNREAD[host], inputs=READINGS[host], readers=VERSIONS, records=records, **SAFETY)
    if save:
        persist(base / FOLDER / "additional", result)
    return dict(host=host, proof=pin(result), reports=len(records),
                precision=Counter(str(v["step"]) for v in records.values()),
                summaries=sum(bool(v["summary"]) for v in records.values()),
                annuals=sum(bool(v["annual_pages"]) for v in records.values()),
                split=sum(v["split"] for v in records.values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(READINGS))
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
