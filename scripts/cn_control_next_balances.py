"""Recover the adjacent nine 002357/58/63/64 tables on the original document host."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.cn_control_fixed_balances import intervals
from scripts.cn_control_next_readings import (
    DEFAULT, ENGINES, INDEX, PUBLICATIONS, ROOT, SAFETY, assignments, load, local, norm, observation, persist,
    pin, require, resolve, review, stores,
)
from scripts.cn_paired_fiscal_borders import VERSIONS, borders, cells, coordinate, panel
from scripts.cn_paired_table_readings import integer, interpret, ratio
from scripts.cn_preceding_share_releases import PIN as RELEASES, TARGETS, claims, gather, ROOT as PRIOR


QUANT = "quantitative"
ISSUE = ("63050153", "63050154")
ALLOCATION, RELEASE = "1200890800", "1202210897"
CLASSES = ("limited", "open", "issued")
FIELDS = {
    "62973393": ("002357", "20130822", "20130630", None, [(22, 1, 14)]),
    "63013805": ("002358", "20130829", "20130630", None, [(32, 1, 11)]),
    "63050153": ("002358", "20130905", None, "20130912", [(18, 8, 13)]),
    "63050154": ("002358", "20130905", None, "20130912", [(15, 14, 19)]),
    "63617078": ("002357", "20140228", "20131231", None, [(38, 1, 10)]),
    "63846694": ("002358", "20140416", "20131231", None, [(39, 1, 10)]),
    ALLOCATION: ("002563", "20150423", None, "20150430", [(2, 12, 16), (3, 0, 2)]),
    "1202033982": ("002564", "20160310", "20151231", None, [(43, 1, 18)]),
    RELEASE: ("002564", "20160421", None, "20160425", [(3, 14, 19), (4, 1, 3)]),
}
PROOF = "1a2ea4656b96022df9fcd9535622f7f0da53e8a579763d1c64e9a83cf61dfa23"


def balanced(row):
    require(row.keys() >= set(CLASSES) and all(type(row[k]) is int and row[k] >= 0 for k in CLASSES)
            and row["open"] > 0 and row["limited"] + row["open"] == row["issued"], "Invalid printed class balance")
    return {k: row[k] for k in CLASSES}


def endpoints(rows, columns, *, percent=True):
    results = []
    for i in columns:
        values = balanced({k: integer(row[i]) for k, row in zip(CLASSES, rows, strict=True)})
        if percent:
            require(all(ratio(r[i+1], values[k], values["issued"]) == "agrees"
                        for k, r in zip(CLASSES, rows, strict=True)), "Inconsistent displayed percentage")
        results.append(values)
    return results


def issue(table):
    require(len(table) == 5 and all(len(row) == 6 for row in table)
            and "".join(table[0]) == "\u672c\u6b21\u53d1\u884c\u524d\u672c\u6b21\u53d1\u884c\u540e"
            and table[1][1:] == ["\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b(%)", "\u672c\u6b21\u589e\u52a0", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b(%)"]
            and [r[0] for r in table[2:]] == ["\u6709\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1\u4efd", "\u65e0\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1\u4efd", "\u80a1\u4efd\u603b\u989d"],
            "Invalid issue columns")
    a, b = endpoints(table[2:], (1, 4))
    require(table[3][3] == "-" and a["open"] == b["open"]
            and 0 < b["limited"] - a["limited"] == integer(table[2][3]) == integer(table[4][3]),
            "Inconsistent placement changes")
    return [a, b]


def allocation(table):
    require(len(table) == 6 and all(len(row) == 6 for row in table)
            and "".join(table[0]) == "\u672c\u6b21\u53d8\u52a8\u524d\u589e\u51cf(+/-)\u672c\u6b21\u53d8\u52a8\u540e"
            and table[1][1:3] == table[1][4:] == ["\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b%"] and table[1][3].endswith("\u8f6c\u589e\u80a1\u672c")
            and [r[0] for r in table[2:]] == ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1", "\u5176\u4e2d:\u9ad8\u7ba1\u9501\u5b9a\u80a1", "\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "\u4e09\u3001\u603b\u80a1\u672c"]
            and table[2][1:] == table[3][1:], "Allocation or management row mismatch")
    rows = [table[j] for j in (2, 4, 5)]
    a, b = endpoints(rows, (1, 4))
    require(all(integer(row[3]) == a[k] == b[k]-a[k] for k, row in zip(CLASSES, rows, strict=True)),
            "Change does not double each of the three classes")
    return [a, b]


def signed(text):
    require(text and text[0] in "+-" and integer(text[1:]) is not None, "Missing signed change")
    return integer(text[1:]) * (1 if text[0] == "+" else -1)


def released(table):
    require(len(table) == 7 and all(len(r) == 4 for r in table)
            and table[0] == ["\u80a1\u4efd\u7c7b\u578b", "\u672c\u6b21\u9650\u552e\u80a1\u4efd\u4e0a\u5e02\u6d41\u901a\u524d", "\u672c\u6b21\u53d8\u52a8\u589e\u51cf(+,-)(\u80a1)", "\u672c\u6b21\u9650\u552e\u80a1\u4efd\u4e0a\u5e02\u6d41\u901a\u540e"]
            and table[1] == ["", "\u80a1\u6570", "", "\u80a1\u6570"]
            and [table[i][0] for i in (2, 5, 6)] == ["\u4e00\u3001\u9650\u552e\u6d41\u901a\u80a1", "\u4e8c\u3001\u65e0\u9650\u552e\u6d41\u901a\u80a1", "\u4e09\u3001\u80a1\u4efd\u603b\u6570"]
            and table[3][0].endswith("\u9650\u552e\u80a1") and table[4][0].endswith("\u9ad8\u7ba1\u9501\u5b9a\u80a1")
            and table[2][2] == table[6][2] == "", "Invalid release table")
    a, b = endpoints([table[j] for j in (2, 5, 6)], (1, 3), percent=False)
    for column in (1, 3):
        parts = [integer(table[j][column]) for j in (3, 4)]
        require(None not in parts and sum(parts) == integer(table[2][column]), "Invalid release detail")
    require(a["issued"] == b["issued"] and signed(table[3][2]) < 0 < signed(table[4][2])
            and 0 < signed(table[5][2]) == a["limited"]-b["limited"]
            and all(integer(r[1])+signed(r[2]) == integer(r[3]) for r in table[3:6]), "Inconsistent release changes")
    return [a, b]


def ruled(bounds, start, stop, placement):
    x, y = panel(bounds, start, stop)
    if placement:
        # These open-sided tables draw only the inner vertical rules.
        edges = [(l, r) for l, b, r, t in bounds if 0 <= t-b < 2.5 and r-l >= 7 and y[-1]-2 <= b and t <= y[0]+2]
        require(len(x) == 5 and edges, "Unknown placement boundaries")
        left, right = min(l for l, _ in edges), max(r for _, r in edges)
        require(left < x[0] < x[-1] < right, "Invalid horizontal extents")
        x = [left, *x, right]
    return [x, y]


def identity(number, doc, head, page):
    code, day, period, effective, _ = FIELDS[number]
    require((doc["code"], doc["day"], doc["period"]) == (code, day, period)
            and re.search(r"(?<![0-9])"+code+r"(?![0-9])", head)
            and not re.search(r"\u5355\u4f4d:[\u767e\u5343\u4e07\u4ebf]\u80a1", page), "Issuer, period or unit mismatch")
    if period:
        heading = "\u534a\u5e74\u5ea6\u62a5\u544a" if period.endswith("0630") else "\u5e74\u5ea6\u62a5\u544a"
        require(doc["form"] == "full" and doc["standard"] and period < day and period[:4]+"\u5e74" in head
                and heading in head, "Invalid fiscal statement")
    else:
        if number in ISSUE:
            phrase, role = "\u5c06\u4e8e2013\u5e749\u670812\u65e5\u5728\u6df1\u5733\u8bc1\u5238\u4ea4\u6613\u6240\u4e0a\u5e02", "issue"
        elif number == ALLOCATION:
            phrase, role = "\u4ea4\u6613\u65e5\u4e3a2015\u5e744\u670830\u65e5", "allocation"
        else:
            phrase, role = "\u9650\u552e\u80a1\u4efd\u53ef\u4e0a\u5e02\u6d41\u901a\u65e5\u4e3a2016\u5e744\u670825\u65e5", "release"
        require(day < effective and role in doc["kind"] and phrase in head, "Different event or listing date")
    return "\u5355\u4f4d:\u80a1" in page


def selected(base, *, progress=False):
    import pypdfium2 as pdfium

    ledger = assignments(base, QUANT)
    index = load(base / ROOT / "readings-index", INDEX[QUANT])
    titles = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    require(str(pdfium.PYPDFIUM_INFO) == VERSIONS[0] and index["ledger"] == pin(ledger)
            and index["selection"] == PUBLICATIONS, "Changed original archive or reader")
    roots, details, amounts = stores(base), {}, {}
    for path, stamp in sorted(ledger.items()):
        number = Path(path).stem
        if number not in FIELDS:
            continue
        if progress:
            print("checking", number, flush=True)
        code, day, period, effective, blocks = FIELDS[number]
        source = resolve(path, roots)
        require(source and observation(*source) == stamp and number not in amounts, "Changed source")
        item, key = local(base, path, stamp, roots)
        require(index["records"][path] == dict(text=key, source=stamp[0], **review(item)), "Different text")
        tables, sources, units = [[], []], [], []
        with pdfium.PdfDocument(str(source[0])) as pdf:
            for n, start, stop in blocks:
                bounds = borders(pdf, n)
                grid = ruled(bounds, start, stop, number in ISSUE)
                points = coordinate(*source, n, base / ROOT / "grid")
                sources.append([n, pin(bounds), pin(points), pin(grid)])
                for e, table in zip(ENGINES, tables, strict=True):
                    table.extend(cells(points[e], grid))
        for e in ENGINES:
            body = item["pages"][e]
            units.append(identity(number, titles[path], norm("".join(body[:6])),
                                  norm("".join(body[n-1] for n, _, _ in blocks))))
        if period:
            kind, info = interpret(tables)
            require(kind == "read" and info and info[0]["both_endpoints"]
                    and all(info[0][s]["full"] for s in ("opening", "closing")), "Incomplete fiscal comparison")
            changes = info[0]["movement"]
            pair = [balanced(row) for row in info[1:]]
        else:
            reader = issue if number in ISSUE else allocation if number == ALLOCATION else released
            pair = reader(tables[0])
            require(pair == reader(tables[1]) and tables[0][1:] == tables[1][1:], "Inconsistent event cells")
            changes = {k: "agrees" for k in CLASSES}
            if number in ISSUE:
                changes["open"] = "dash_unchanged"
            if number == RELEASE:
                changes.update(issued="blank_unchanged", limited="blank_detail_sum")
        details[number] = dict(code=code, day=day, period=period, effective=effective, input=pin(index["records"][path]),
                               units=units, grids=sources, readings=pin(tables), rows=len(tables[0]),
                               identical=sum(a == b for a, b in zip(*tables, strict=True)), changes=changes)
        amounts[number] = pair
    require(details.keys() == FIELDS.keys() and amounts[ISSUE[0]] == amounts[ISSUE[1]], "Placement discrepancy")
    return details, amounts


def compare(facts, amounts):
    matches = {}
    for a, states in sorted(amounts.items()):
        for b, other in sorted(amounts.items()):
            if a >= b or facts[a]["code"] != facts[b]["code"]:
                continue
            for i, left in enumerate(states):
                for j, right in enumerate(other):
                    fields = [k for k in CLASSES if left[k] == right[k]]
                    if fields:
                        matches[f"{a}/{i}/{b}/{j}"] = fields
    return matches


def inspect(base, *, progress=False):
    facts, amounts = selected(base, progress=progress)
    previous = load(base / PRIOR / "releases", RELEASES)
    documents, releases = gather(base)
    for n in ("62115627", "62121114"):
        code, day, _, when, _ = TARGETS[n]
        require(previous["records"][n] == documents[n] and previous["claims"][n] == claims(n, releases[n]),
                "Changed February release")
        facts[n] = dict(code=code, day=day, period=None, effective=when, input=pin(documents[n]))
        amounts[n] = [balanced(row) for row in releases[n][0]]
    for n, pair in amounts.items():
        facts[n]["tests"] = [intervals(row["open"], code=facts[n]["code"]) for row in pair]
    return dict(host=QUANT, inputs=[PUBLICATIONS, INDEX[QUANT], RELEASES], records=facts,
                same=compare(facts, amounts), **SAFETY)


def counts(data):
    rows = [data["records"][key] for key in FIELDS]
    return dict(documents=len(rows), original=len(data["records"]), rows=sum(v["rows"] for v in rows),
                identical=sum(v["identical"] for v in rows), unit=sum(all(v["units"]) for v in rows),
                changes=Counter(v for r in rows for v in r["changes"].values()),
                complete=sum(len(m) == 3 for m in data["same"].values()))


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed balance checks")
    if save:
        persist(base / ROOT / "printed", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
