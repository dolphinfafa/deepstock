"""Reconcile supporting versions and the later publication before any dated C1 comparison."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, ROOT, locations, manifest
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_lead_statements import (
    DEST, MINORITY, NET, PARENT, SALES, SHARE, UNIT, capture, cents, compact, headers, pair,
)


STATEMENTS = "03c55d8c3b354cece081f7ad180054cf36595bf54fe9db8cbc0825dee2c6dcc9"
CONTEXT = "lead-other-roles"
SUPPORT = [
    ("finalpage/2016-04-28/1202261840.PDF", 143,
     "c0a117f84c4770e8e3880963ed0e8e0815fedde3789a3fd6ebd08a42869692bc",
     "a181741f1e6e05a5e285be5b50b11b99e295fe90a09a9d88918a77bb1b3c7f8b"),
    ("finalpage/2016-06-22/1202383270.PDF", 140,
     "337e7e0acf3264fa8db7487ec0d081511bad244f937c0d5b145746f4e52c7b66",
     "fb7c41bfae65301863a5397e024089150f7f836cc51a58d145166c2d89530e5a"),
    ("finalpage/2017-04-13/1203290715.PDF", 129,
     "bb9fb9b33ef5e401891fd563b6cc75c0fb8750dc2b6ee49f07b9c1556d8d5069",
     "685e204dac2de8d1df2728b6c0de1cc19b131ee8af0ed1357c285ab040563311"),
    ("finalpage/2017-06-13/1203611502.PDF", 134,
     "6d12198bb3ef57a9ba4dd8b721250f69710a632e9c558b5b4c7af95b83fb4233",
     "f1861ffa467949f033c469fb2489647f2e0aebad145a11bf41e7bb01d41aade2"),
    ("finalpage/2017-08-23/1203847976.PDF", 87,
     "4120d377a915f9692b1820f97a9708b46ee9ea725e98cf820c891adc5d42e888",
     "bbe5124155415dbc699e1dcd83a8e6e3f5a69e5a0cae616b57398b374609c72a"),
]
PAGES = {
    (0, 8): "quarters", (0, 51): "annual", (0, 52): "annual",
    (1, 8): "quarters", (1, 54): "annual", (1, 55): "annual",
    (2, 5): "year", (2, 63): "second", (3, 5): "year", (3, 68): "second",
    (4, 5): "half", (4, 34): "earnings", (4, 70): "retained",
}
CUTS = {"quarters": (222, 307, 380, 453), "annual": (333, 428, 547), "year": (233, 315, 400),
        "second": (403, 474, 546), "half": (254, 368, 456), "earnings": (333, 462, 551),
        "retained": (308, 436, 553)}


def table(points, name):
    cols = CUTS[name]
    result = []
    for _, row in axes(points):
        cells = [""] * (len(cols) + 1)
        for x, text in row:
            cells[sum(x >= b for b in cols)] += text
        result.append(cells)
    return result


def annual_145(i, grids, pages):
    q = grids[i, 8]
    start, at, row, end, owner = ((22, 51, 37, 52, 27), (7, 54, 44, 55, 34))[i]
    flows, totals = grids[i, at], grids[i, end]
    require("\u516c\u53f8\u4ee3\u7801:600145" in pages[0] and "2015\u5e74\u5e74\u5ea6\u62a5\u544a" in pages[0]
            and "2015\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e" + UNIT in pages[7]
            and "\u5408\u5e76\u5229\u6da6\u88682015\u5e741\u201412\u6708" + UNIT in pages[at - 1], "Wrong annual comparisons")
    require(q[start-2][1:] == ["\u7b2c\u4e00\u5b63\u5ea6", "\u7b2c\u4e8c\u5b63\u5ea6", "\u7b2c\u4e09\u5b63\u5ea6", "\u7b2c\u56db\u5b63\u5ea6"]
            and q[start][0] == SALES and q[start+1][0] == SHARE, "Wrong quarterly grid")
    headers(flows, row, "\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d")
    revenue = pair(flows if i == 0 else totals, 38 if i == 0 else 1, "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165")
    return dict(quarters=[[cents(n) for n in q[r][1:]] for r in (start, start + 1)], revenue=revenue,
                net=pair(totals, owner-1, "\u4e94" + NET), parent=pair(totals, owner, PARENT),
                minority=pair(totals, owner+1, MINORITY))


def annual_777(i, grids, pages):
    at = 63 if i == 2 else 68
    a, b = grids[i, 5], grids[i, at]
    require("\u516c\u53f8\u4ee3\u7801:600777" in pages[0] and "2016\u5e74\u5e74\u5ea6\u62a5\u544a" in pages[0]
            and ("\u4fee\u8ba2\u7a3f" in pages[0]) == (i == 3) and "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e" + UNIT in pages[4]
            and "\u5408\u5e76\u5229\u6da6\u88682016\u5e741\u201412\u6708" + UNIT in pages[at - 1], "Different annual filing")
    headers(a, 5, "2016\u5e74", "2015\u5e74")
    headers(b, 4, "\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d")
    require(pair(a, 7, SALES) == pair(b, 5, "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165")
            and pair(a, 8, SHARE) == pair(b, 36, PARENT), "Summary and statement differ")
    return dict(sales=pair(a, 7, SALES), net=pair(b, 35, "\u4e94" + NET), parent=pair(b, 36, PARENT),
                minority=pair(b, 37, MINORITY))


def later(grids, pages):
    a, b, c = (grids[4, k] for k in (5, 34, 70))
    require("\u516c\u53f8\u4ee3\u7801:600777" in pages[0] and "2017\u5e74\u534a\u5e74\u5ea6\u62a5\u544a" in pages[0]
            and "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e" + UNIT in pages[4] and "\u672c\u62a5\u544a\u671f(1-6\u6708)\u4e0a\u5e74\u540c\u671f" in pages[4]
            and "\u5408\u5e76\u5229\u6da6\u88682017\u5e741\u20146\u6708" + UNIT in pages[33], "Different subsequent release")
    require(a[6][1] == "\u672c\u62a5\u544a\u671f" and a[7][2] == "\u4e0a\u5e74\u540c\u671f" and a[8][1] == "(1-6\u6708)",
            "Different half-year positions")
    headers(b, 4, "\u672c\u671f\u53d1\u751f\u989d", "\u4e0a\u671f\u53d1\u751f\u989d")
    headers(c, 55, "\u672c\u671f", "\u4e0a\u671f")
    require(pair(a, 9, SALES) == pair(b, 5, "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165") and pair(a, 10, SHARE) == pair(b, 37, PARENT)
            == pair(c, 59, "\u52a0:\u672c\u671f" + PARENT), "Subsequent positions differ")
    return dict(sales=pair(a, 9, SALES), net=pair(b, 36, "\u4e94" + NET), parent=pair(b, 37, PARENT),
                minority=pair(b, 38, MINORITY, missing=True))


def verify(rows, statements):
    q, h = statements["quarter"], statements["half"]
    first, again, second, other, last = rows
    require(first == again and second == other, "Different annual figures")
    for v in rows[:4]:
        require(all(p + m == n for p, m, n in zip(v["parent"], v["minority"], v["net"], strict=True)),
                "Attribution check failed")
    sales, profit = first["quarters"]
    require(first["revenue"][0] == sum(sales) == q["0"]["sales"][1]
            and sales[0] == q["2"]["sales"][1] == q["6"]["sales"][0]
            and profit[0] == q["6"]["owner"][0] == q["2"]["owner"][1]
            and sum(profit) != first["parent"][0], "Unexpected quarterly relation")
    require(last["minority"][0] is None and last["net"][0] == last["parent"][0]
            and all(last[k][1] == h[k][0] for k in ("parent", "net", "sales", "minority"))
            and last["parent"][1] != h["owner_change"][0] and last["net"][1] != h["audited_net"][0],
            "Unexpected later comparative or lost blank")
    return dict(annual_gap=amount(sum(profit) - first["parent"][0]), sales_repeated=True,
                latest_interim="original", same_annual=True, current_minority="empty")


def report(base, root, *, save=False, refresh=False):
    initial = load(base / ROOT / DEST, STATEMENTS)
    statements, positions, images = capture(base, root)
    require(pin(statements) == initial["checks"] and initial["images"] == images and positions == initial["pages"]
            and compact(statements["quarter"], statements["half"]) == initial["values"], "Different original cases")
    schedule = manifest(base, "additional")
    documents, files = [], []
    for i, (path, length, sha, expected) in enumerate(SUPPORT):
        period, issuer = ("20151231", "600145") if i < 2 else ("20161231" if i < 4 else "20170630", "600777")
        require(schedule[path][:2] == [period, issuer], "Different statement path")
        file, actual = resolve(path, locations(base, "additional"))
        require(actual == sha, "Changed annual or interim")
        doc, key = cached(file, sha, root / "comparative", refresh=refresh)
        require(key == expected and not any(doc["issues"].values())
                and all(len(pp) == length for pp in doc["pages"].values()), "Changed context reading")
        documents.append(doc)
        files.append(file)
    points = {(i, n): page_chars(files[i], n) for i, n in PAGES}
    results = []
    for reader in ("pdfium", "pypdf"):
        views = {k: table(points[k][reader], label) for k, label in PAGES.items()}
        readings = [[norm(page) for page in doc["pages"][reader]] for doc in documents]
        annual = [annual_145(i, views, readings[i]) for i in (0, 1)]
        annual.extend(annual_777(i, views, readings[i]) for i in (2, 3))
        results.append(annual + [later(views, readings[4])])
    require(results[0] == results[1] and all(digest(f) == v[2] for f, v in zip(files, SUPPORT)),
            "Different statement positions")
    rows = results[0]
    facts = verify(rows, statements)
    cells = [[i, n, pin(values)] for (i, n), values in sorted(points.items())]
    values = [list(map(amount, row["parent"])) for row in rows]
    packet = dict(earlier=STATEMENTS, support=pin(SUPPORT), observations=pin(rows), values=values, pages=cells,
                  facts=facts, provider_values_used=False, **LOCKS)
    proof = pin(packet)
    if save:
        persist(root / "lead-amounts", dict(statements=rows, pages=cells, summary=proof, **LOCKS))
        require(persist(base / ROOT / CONTEXT, packet) == proof, "Changed context packet")
    return dict(proof=proof, statements=STATEMENTS, sources=len(SUPPORT), pages=len(points), facts=facts,
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--root", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
