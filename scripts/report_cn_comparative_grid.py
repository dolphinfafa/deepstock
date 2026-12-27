"""Reconcile the separated summary, consolidated and company-only grids in a displaced 2010 income statement."""
from __future__ import annotations

import argparse
from decimal import Decimal, ROUND_HALF_UP
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import observation
from scripts.capture_cn_comparative_documents import ROOT, locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_advanced_quarter_grid import amount, interval, value


DOCUMENT = "finalpage/2010-10-29/58594663.PDF"
FILE = "197377d512583a55f4f8205c4ae5b806ac9a7dd1a99b9ad716e26936cb0aa79f"
SERVER = "3044fe76c2706afea377803a07feb8209bde62f268918897221c981fbfbc9586"
GRID = "bb094b333671e197d95d8fe5cac204d23e804f5e64188ea74522e496ee812380"
NAME = "\u5357\u4eac\u7eba\u7ec7\u54c1\u8fdb\u51fa\u53e3\u80a1\u4efd\u6709\u9650\u516c\u53f8"
COLUMNS = (0, 270, 340, 407, 475, 580)
HEAD = ["\u9879\u76ee", "\u672c\u671f\u91d1\u989d", "\u4e0a\u671f\u91d1\u989d", "\u672c\u671f7-9\u6708", "\u4e0a\u671f7-9\u6708"]
LABELS = ["\u56db\u3001\u51c0\u5229\u989d(\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"]
SUMMARY = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)"


def together(lines, index, bounds):
    return [interval(lines, index, a, b) for a, b in zip(bounds[:-1], bounds[1:], strict=True)]


def components(rows, consolidated):
    require([r[0] for r in rows] == LABELS and all(len(r) == 5 for r in rows), "Different earnings caption")
    total, owner = [[value(x) for x in r[1:]] for r in rows[:2]]
    if consolidated:
        other = [value(x) for x in rows[2][1:]]
        require(all(a + b == c for a, b, c in zip(owner, other, total, strict=True)), "Minority bridge failed")
    else:
        require(rows[2][1:] == ["-"] * 4 and total == owner, "Company presentation changed")
    return owner


def statement(source, consolidated):
    glyphs, lines = [axes(source[v]) for v in ("pdfium", "pypdf")]
    title = "\u5408\u5e76\u5229\u6da6\u8868" if consolidated else "\u6bcd\u516c\u53f8\u5229\u6da6\u8868"
    require(len(glyphs) == len(lines) == 33 and all(interval(glyphs, j) == interval(lines, j)
            for j in [0, 1, 2, 3, 4, 21, 22, 23]), "Independent text runs disagree")
    require([interval(glyphs, j) for j in range(4)] == [
                NAME + "2010\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a600250", title, "2010\u5e741-9\u6708\u4f1a\u4f0102\u8868", "\u7f16\u5236\u5355\u4f4d:" + NAME + "\u5355\u4f4d:\u5143"]
            and together(glyphs, 4, COLUMNS) == HEAD, "Wrong quarter, currency, period or reporting scope")
    rows = [together(glyphs, j, COLUMNS) for j in (21, 22, 23)]
    return components(rows, consolidated)


def match_summary(source, columns):
    glyphs, lines = [axes(source[v]) for v in ("pdfium", "pypdf")]
    bounds = (0, 266, 354, 450, 560)
    top, suffix, cells = [together(glyphs, k, bounds) for k in (30, 31, 32)]
    heads = [a + b for a, b in zip(top, suffix, strict=True)]
    require(heads == ["", "\u62a5\u544a\u671f(7-9\u6708)", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b(1-9\u6708)", "\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf(%)"]
            and cells[0] == SUMMARY and interval(lines, 27) == "".join(heads)
            and interval(lines, 28) == "".join(cells), "Changed summary dates or earnings")
    require([value(cells[i]) for i in (1, 2)] == [columns[2], columns[0]] and columns[3] > 0,
            "Summary and consolidated periods differ")
    rate = (Decimal(columns[2] - columns[3]) * 100 / columns[3]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    require(format(rate, "f") == cells[3], "Quarterly percentage does not refer to its own period")


def measure(base):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS, "Wrong native readers")
    first = open_register(base / ROOT / "readings", SERVER)
    file, source = resolve(DOCUMENT, locations(base, "server"))
    original = first["records"][DOCUMENT]
    require(source == original["source"] == FILE and observation(file, source) == first["ledger"][DOCUMENT]
            and original["complete"] and original["status"] == "direct" and original["period"] == "20100930"
            and original["code"] == "600250" and original["conflict"] == [True, True, False]
            and not original["common"] and not original["physical"]["common"], "Different historical conflict")
    pages = {j: page_chars(file, j) for j in (3, 9, 10)}
    require(pin(pages) == GRID and digest(file) == FILE, "Different source or text transformations")
    issuer = statement(pages[9], True)
    parent = statement(pages[10], False)
    match_summary(pages[3], issuer)
    group, company = [list(map(amount, x)) for x in (issuer, parent)]
    for engine, expected in zip(("pdfium", "pypdf"), (company[:2][::-1], company[:2]), strict=True):
        entry, = original[engine]["cells"]
        require(entry[0] == 10 and entry[2:] == ["statement_pair", *expected, None],
                "Earlier result differs from company-only reading")
    require(not set(group) & set(company), "Indistinguishable statement positions")
    return dict(issuer=group, company=company, original=pin(original), sources=[FILE, GRID, SERVER],
                summary_agrees=True, quarterly_rate_agrees=True, reconciled=4, original_conflict_retained=True,
                provider_values_used=False, **LOCKS)


def report(base, *, save=False):
    data = measure(base)
    proof = pin(data)
    require(proof == "0a1a9b02cc2d8bd4288b8c481e0c7c7d6622d7b8dbc4ebd8b9e1a7ae3cd5d642", "Different scope review")
    if save:
        require(persist(base / ROOT / "scope-check", data) == proof, "Changed reconciled positions")
    return dict(proof=proof, pages=[3, 9, 10], reconciled=data["reconciled"], summary=data["summary_agrees"],
                original_conflict_retained=True, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
