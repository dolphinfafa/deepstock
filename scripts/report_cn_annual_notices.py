"""Reconcile printed annual correction columns for all three issuers located in the blank-page audit."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts import report_cn_prior_minority_join as minority
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_leads import DEFAULT, FOLDER_NAME, ROOT, site
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_lead_image_inventory import ORIGINAL, REGISTRY
from scripts.report_cn_lead_statements import SIGN, cents


SCANS = "2b404bdc040153d38b142239759fe8cdddb6608361f02114bee4c6e28c4f440f"
REVIEW = "annual-notices"
REPORTS = [
    ("finalpage/2019-07-27/1206475432.PDF", 5,
     "bf4e48578c73ec2ad8e76ee13e83ca29d68c2422092ee5f4fac1d53f294c660b",
     "373f5a41b8fc23b002f8df4e049c28b999367dd336ba0be6f3415d4f2434bcfa"),
    ("finalpage/2020-08-01/1208113982.PDF", 4,
     "9f926292510a20c5180bfce58c9d9c5751e7aa64fe985c1b9b79f224cf698d82",
     "8b7134cb7da0ee06d52909df50d82709b8d7ae25d2adf338344734217e2192ba"),
]
USES = {
    "600249": ["20121231", "20130817", [209, 210], ["20130830", "20130930"]],
    "600778": ["20181231", "20190727", [311, 312], ["20190830", "20190930"]],
    "603166": ["20191231", "20200801", [399, 400, 401, 402], ["20200831", "20200930", "20201030", "20201130"]],
}
COLUMNS = ["\u8c03\u6574\u524d\u91d1\u989d", "\u8c03\u6574\u91d1\u989d", "\u8c03\u6574\u540e\u91d1\u989d"]


def audit(base):
    root = base / ROOT
    links = load(root / FOLDER_NAME / "image-inventory", SCANS)
    original = load(root / REGISTRY, ORIGINAL)
    require(links["original"] == ORIGINAL and links["single_reader"] and not links["provider_values_used"],
            "Changed single-reader search")
    flagged = {int(i): sorted(p for p, flags in paths.items() if "aligned" in flags and "dated_scope" in flags)
               for i, paths in links["mapped"]["uses"].items()}
    selected = {i: v for i, v in flagged.items() if v}
    require(set(selected) == {i for _, _, ids, _ in USES.values() for i in ids}, "Different lead population")
    proof = []
    for code, (period, day, ids, cuts) in USES.items():
        for i, cut in zip(ids, cuts, strict=True):
            row = original["records"][i]
            paths = sorted(p for group in row["paths"].values() for p in group)
            require(row["symbol"] == code + ".SH" and row["cutoff"] == cut and row["role"] == "annual"
                    and row["period"] == period and row["day"] == day < cut and set(selected[i]) <= set(paths)
                    and len(paths) == {"600249": 2, "600778": 5, "603166": 2}[code]
                    and all(p[10:20].replace("-", "") == day for p in paths), "Changed correction use")
            require((minority.AUDIT if code == "600249" else REPORTS[int(code == "603166")][0]) in paths,
                    "Different issuer attachment")
            proof.append([i, paths, selected[i]])
    return proof


def grid(points, edges):
    out = []
    for _, row in axes(points):
        fields = ["", "", "", ""]
        for x, val in row:
            fields[sum(x >= edge for edge in edges)] += val
        out.append(fields)
    return out


def triplet(row, name):
    require(len(row) == 4 and row[0] == name and all(SIGN.fullmatch(x) for x in row[1:]),
            "Different parent, unit or column")
    values = [cents(t) for t in row[1:]]
    require(values[0] + values[1] == values[2], "Signed adjustment does not reconcile")
    return values


def retail_table(pages, a, b):
    require("\u8bc1\u5238\u4ee3\u7801:600778" in pages[0] and "\u4e342019-042" in pages[0]
            and all("\u51cf\u5c11\u516c\u53f82018\u5e74\u5ea6\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6113.29\u4e07\u5143" in x and
                    "\u589e\u52a0\u516c\u53f82017\u5e74\u5ea6\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da61,536.11\u4e07\u5143" in x for x in pages[:2]),
            "Changed issuer, direction or scope")
    require("".join(a[25]) == "(\u4e8c)\u5408\u5e76\u5229\u6da6\u8868" and "".join(a[26]) == "\u5355\u4f4d:\u5143"
            and a[27] == ["\u5e74\u5ea6\u62a5\u8868\u9879\u76ee", *COLUMNS] and "".join(a[30]) == "2018" and "".join(a[32]) == "\u5e74\u5ea6"
            and "".join(a[36]) == "2017" and "".join(a[38]) == "\u5e74\u5ea6" and "".join(a[40]) == "3",
            "Different units or years")
    result = {}
    for fiscal, rows, prose in (("2018", [a[j] for j in (28, 29, 31, 33, 34)], "-113.29"),
                                ("2017", [a[35], a[37], a[39], b[0], b[1]], "1536.11")):
        names = ["\u8425\u4e1a\u6536\u5165", "\u7ba1\u7406\u8d39\u7528", "\u6295\u8d44\u6536\u76ca", "\u5176\u4ed6\u6536\u76ca", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u51c0\u5229\u6da6"]
        values = [triplet(r, k) for r, k in zip(rows, names, strict=True)]
        rev, admin, investment, other, parent = [t[1] for t in values]
        require(rev - admin + investment + other == parent
                and (Decimal(parent) / 1000000).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == Decimal(prose),
                "Adjustment or rounded announcement differs")
        result[fiscal] = values
    return result


def grant_table(pages, rows):
    require("\u8bc1\u5238\u4ee3\u7801:603166" in pages[0] and "2020-050" in pages[0]
            and all("\u8c03\u51cf2019\u5e74\u5ea6\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da68,937,834.71\u5143" in p for p in pages[:2])
            and "".join(rows[23]) == "(2)\u5bf9\u5408\u5e76\u5229\u6da6\u8868\u7684\u5f71\u54cd" and rows[24] == ["\u62a5\u8868\u9879\u76ee", *COLUMNS]
            and rows[29] == ["\u5176\u4e2d:\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709", "", "", ""]
            and rows[31] == ["\u8005\u7684\u51c0\u5229\u6da6", "", "", ""], "Wrong notice, unit or parent label")
    labels = ["\u5176\u4ed6\u6536\u76ca", "\u5229\u6da6\u603b\u989d", "\u6240\u5f97\u7a0e\u8d39\u7528", "\u51c0\u5229\u6da6", ""]
    amounts = [triplet(rows[n], k) for n, k in zip((25, 26, 27, 28, 30), labels, strict=True)]
    other, total, tax, net, parent = amounts
    require(parent == net and parent[1] == -893783471 and total[1] == other[1] and
            all(r - t == p for r, t, p in zip(total, tax, net, strict=True)), "Different tax or attribution")
    return amounts


def reading(base, cache, *, refresh=False):
    uses = audit(base)
    page = minority.verified(base)
    holdings, prior = minority.server(base, cache, page["checked"])
    require(prior["annual"] == minority.MANUAL[0][1], "Different visually reviewed adjustment")
    originals = []
    for path, n, sha, key in REPORTS:
        file, source = resolve(path, site(base, "server"))
        require(source == sha == digest(file), "Wrong notice")
        record, text = cached(file, source, cache / "comparative", refresh=refresh)
        require(text == key and not any(record["issues"].values())
                and all(len(v) == n for v in record["pages"].values()), "Wrong native evidence")
        originals.append((file, record["pages"]))
    points = [page_chars(originals[i][0], n) for i, n in [(0, 3), (0, 4), (1, 2)]]
    data = []
    for key in ("pdfium", "pypdf"):
        texts = [[norm(p) for p in record[key]] for file, record in originals]
        retail = retail_table(texts[0], *(grid(q[key], (230, 330, 425)) for q in points[:2]))
        grant = grant_table(texts[1], grid(points[2][key], (205, 320, 432)))
        data.append(dict(retail=retail, grant=grant))
    require(data[0] == data[1] and all(digest(f) == r[2] for (f, _), r in zip(originals, REPORTS, strict=True)),
            "Competing signed statements")
    rows = [minority.MANUAL[0], data[0]["retail"]["2018"][-1], data[0]["grant"][-1]]
    return dict(scans=SCANS, dates=USES, uses=uses, notices=pin(REPORTS), minority=pin(holdings), manual=[minority.AUDIT, 3],
                positions=pin(points), table=pin(data[0]), values={code: [amount(n) for n in row]
                for code, row in zip(USES, rows, strict=True)}, provider_values_used=False, **LOCKS)


def report(base, cache, *, refresh=False, save=False):
    data = reading(base, cache, refresh=refresh)
    key = pin(data)
    if save:
        require(persist(base / ROOT / REVIEW, data) == key, "Changed original announcements")
    return dict(proof=key, observations=len(data["uses"]), issuers=len(data["values"]), manual=1,
                independent=2, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
