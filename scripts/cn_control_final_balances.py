"""Separate September distribution and October restricted issuance on 002563."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_control_final_readings import (
    DEFAULT, ENGINES, INDEX, PUBLICATIONS, ROOT, SAFETY, ledger, load, local, norm, original, persist, pin,
    require, review,
)
from scripts.cn_control_next_balances import (
    ALLOCATION, CLASSES, PROOF as OTHER, ROOT as PRIOR, VERSIONS, balanced, borders, cells, coordinate,
    endpoints, integer, interpret, intervals, panel, selected,
)


CODE = "002563"
HALF, BONUS, ISSUE, ANNUAL = "1201518146", "1201604070", "1201710121", "1202089161"
SCOPE = {
    HALF: ("20150829", "20150630", None, 29, 1, 10),
    BONUS: ("20150917", None, "20150925", 2, 0, 5),
    ISSUE: ("20151021", None, "20151026", 5, 4, 9),
    ANNUAL: ("20160329", "20151231", None, 48, 1, 10),
}
OPTIONS = {"1201639521", "1201639525", "1201639526"}
PROOF = "52b3a4c73447a9e62a5b1e20b88be5bae80cff6fe14cee6b812cf2914e19ec93"


def movement(pair, *, issue):
    require(all(len(t) == 5 and all(len(row) == 6 for row in t) for t in pair) and pair[0][2:] == pair[1][2:],
            "Different class amounts or columns")
    rows = pair[0][2:]
    a, b = endpoints(rows, (1, 4))
    for table in pair:
        if issue:
            require(table[0][1] == "\u672c\u6b21\u53d8\u52a8\u524d" and table[0][4] == "\u672c\u6b21\u53d8\u52a8\u540e"
                    and table[0][3]+table[1][3] == "\u672c\u6b21\u53d8\u52a8\u589e\u51cf"
                    and table[1][1:3] == table[1][4:] == ["\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b"]
                    and [r[0] for r in rows] == ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1(\u6216\u975e\u6d41\u901a\u80a1)", "\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "\u5408\u8ba1"],
                    "Unverified incentive issue header")
        else:
            require("".join(table[0]) == "\u672c\u6b21\u53d8\u52a8\u524d\u589e\u51cf(+/-)\u672c\u6b21\u53d8\u52a8\u540e"
                    and table[1][1:3] == table[1][4:] == ["\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b%"] and table[1][3].endswith("\u8f6c\u589e\u80a1\u672c")
                    and [r[0] for r in rows] == ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1", "\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "\u4e09\u3001\u603b\u80a1\u672c"],
                    "Different distribution header")
    if issue:
        require(rows[1][3] == "" and b["open"] == a["open"]
                and 0 < b["limited"]-a["limited"] == integer(rows[0][3]) == integer(rows[2][3]),
                "Issue arithmetic or unrestricted amount changed")
    else:
        require(all(a[k] == integer(row[3]) == b[k]-a[k] for k, row in zip(CLASSES, rows, strict=True)),
                "Different capitalization change")
    return [a, b]


def terms(text):
    return dict(incentive="\u9650\u5236\u6027\u80a1\u7968" in text, award="\u6388\u4e88" in text, listing="\u4e0a\u5e02\u65e5\u671f" in text,
                issued="\u80a1\u672c\u7ed3\u6784\u53d8\u52a8" in text, registration="2015\u5e749\u670824\u65e5" in text,
                change="2015\u5e749\u670825\u65e5" in text, october="2015\u5e7410\u670826\u65e5" in text,
                unrestricted="\u65e0\u9650\u552e\u6d41\u901a\u80a1" in text, code=bool(re.search(r"(?<!\d)002563(?!\d)", text)))


def detail(number, title, layers):
    day, period, listing, page, _, _ = SCOPE[number]
    require((title["code"], title["day"], title["period"]) == (CODE, day, period), "Changed issuer or date")
    for engine in ENGINES:
        pages = layers[engine]
        intro = norm("".join(pages[:6]))
        target = norm(pages[page-1])
        require(terms(intro)["code"] and not re.search(r"\u5355\u4f4d:[\u767e\u5343\u4e07\u4ebf]\u80a1", target), "Wrong issuer or scale")
        if period:
            label = "2015\u5e74\u534a\u5e74\u5ea6\u62a5\u544a" if number == HALF else "2015\u5e74\u5e74\u5ea6\u62a5\u544a"
            require(title["form"] == "full" and title["standard"] and period < day and label in intro
                    and "\u5355\u4f4d:\u80a1" in target, "Different report date, currency or label")
        elif number == ISSUE:
            require("option" in title["kind"] and day < listing and "\u4e0a\u5e02\u65e5\u671f\u4e3a2015\u5e7410\u670826\u65e5" in intro
                    and "2015\u5e747\u670829\u65e5" in intro, "Unknown award or issue date")
        else:
            require("allocation" in title["kind"] and day < listing and "\u80a1\u6743\u767b\u8bb0\u65e5\u4e3a:2015\u5e749\u670824\u65e5" in intro
                    and "\u4ea4\u6613\u65e5\u4e3a2015\u5e749\u670825\u65e5" in intro, "Unconfirmed registration or trading date")


def panels(base, p, entry, number, title, pages):
    import pypdfium2 as pdfium

    require(str(pdfium.PYPDFIUM_INFO) == VERSIONS[0], "Different PDF engine")
    detail(number, title, pages)
    day, period, effective, n, start, end = SCOPE[number]
    file, version = original(base, p, entry)
    with pdfium.PdfDocument(str(file)) as pdf:
        bounds = borders(pdf, n)
    grid = panel(bounds, start, end)
    points = coordinate(file, version, n, base / ROOT / "grid")
    tables = [cells(points[k], grid) for k in ENGINES]
    if period:
        state, info = interpret(tables)
        require(state == "read" and info and info[0]["both_endpoints"]
                and all(info[0][s]["full"] for s in ("opening", "closing")), "Incomplete fiscal reading")
        changes = info[0]["movement"]
        values = [balanced(row) for row in info[1:]]
    else:
        values = movement(tables, issue=number == ISSUE)
        changes = dict.fromkeys(CLASSES, "agrees")
        if number == ISSUE:
            changes["open"] = "blank_unchanged"
    return dict(day=day, period=period, effective=effective, page=n, source=version, grid=pin(grid),
                cells=pin(tables), rows=len(tables[0]), changes=changes, points=pin(points),
                identical=sum(a == b for a, b in zip(*tables, strict=True))), values


def carry(balances):
    pairs = ((HALF, 0, ANNUAL, 0), (ALLOCATION, 1, HALF, 1), (HALF, 1, BONUS, 0),
             (BONUS, 1, ISSUE, 0), (ISSUE, 1, ANNUAL, 1))
    return [[a, i, b, j, [k for k in CLASSES if balances[a][i][k] == balances[b][j][k]]] for a, i, b, j in pairs]


def inspect(base):
    papers = ledger(base)
    titles = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    index = load(base / ROOT / "readings-index", INDEX)["records"]
    printed = load(base / PRIOR / "printed", OTHER)["records"][ALLOCATION]
    _, previous = selected(base)
    old = previous[ALLOCATION]
    require([intervals(r["open"], code=CODE) for r in old] == printed["tests"], "Different April allocation")
    amounts = {ALLOCATION: old}
    documents, options = {}, {}
    for p, receipt in sorted(papers.items()):
        number = Path(p).stem
        if number not in SCOPE and number not in OPTIONS:
            continue
        item, stamp = local(base, p, receipt)
        require(index[p] == dict(text=stamp, source=receipt[0], **review(item)), "Changed public evidence")
        if number in SCOPE:
            documents[number], amounts[number] = panels(base, p, receipt, number, titles[p], item["pages"])
        else:
            require(titles[p]["day"] == "20150926" and titles[p]["code"] == CODE
                    and "option" in titles[p]["kind"], "Changed nearby option notice")
            a, b = [terms(norm("".join(item["pages"][engine]))) for engine in ENGINES]
            require(a == b and a["incentive"] and a["award"], "Incomplete incentive evidence")
            options[number] = dict(input=pin(index[p]), flags=a)
    require(documents.keys() == SCOPE.keys() and options.keys() == OPTIONS, "Different source selection")
    for number, row in documents.items():
        row["tests"] = [{k: intervals(value[k], code=CODE) for k in ("open", "issued")} for value in amounts[number]]
    return dict(host="quantitative", inputs=[PUBLICATIONS, INDEX, OTHER], records=documents, options=options,
                carry=carry(amounts), **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    packet = inspect(base)
    require(pin(packet) == PROOF, "Different balance statement")
    if save:
        persist(base / ROOT / "changes", packet)
    return dict(proof=PROOF, files=len(packet["records"]), links=sum(len(r[-1]) == 3 for r in packet["carry"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
