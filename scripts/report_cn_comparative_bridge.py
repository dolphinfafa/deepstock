"""Verify 600321 annual profit against the published quarter grid, earlier filings and equity notes."""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import FOLDER, locations, observation
from scripts.capture_cn_comparative_documents import ROOT
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_advanced_quarter_grid import (
    PAGES, PROOF, QUARTERS, READINGS, amount, interval, measure as annual, pin, require, value,
)
from scripts.report_cn_prior_readings import expanded


PAPERS = (
    ("finalpage/2016-04-30/1202283082.PDF", "20160331", "\u7b2c\u4e00\u5b63\u5ea6", (1, 3, 13, 14)),
    ("finalpage/2016-08-26/1202618396.PDF", "20160630", "\u534a\u5e74\u5ea6", (1, 5, 34)),
    ("finalpage/2016-10-26/1202786152.PDF", "20160930", "\u7b2c\u4e09\u5b63\u5ea6", (1, 3, 15, 16, 17)),
    ("finalpage/2017-03-29/1203216902.PDF", "20161231", "\u5e74\u5ea6", (1, *PAGES, 115, 116, 153, 154)),
)
ISSUER = "\u56db\u5ddd\u56fd\u680b\u5efa\u8bbe\u80a1\u4efd\u6709\u9650\u516c\u53f8"
OWNER = "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6"
HOLDER = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
UNIT = "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"
NET = "\u4e94\u3001\u51c0\u5229\u6da6(\u51c0\u4e8f\u635f\u4ee5\u201c-\u201d\u53f7\u586b\u5217)"
YTD = "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b"
COLUMNS = (0, 190, 282, 362, 453, 550)


def check(reading, heading):
    """Bind company and period to the same receipt. The two readers must reproduce the complete used lines."""
    tables = {}
    for n, page in reading.items():
        glyphs, runs = [axes(page[engine]) for engine in ("pdfium", "pypdf")]
        require(len(glyphs) == len(runs), "Changed positioned row count")
        tables[n] = (glyphs, runs)

    def read(page, index, low=0, high=600):
        glyphs, runs = tables[page]
        require(interval(glyphs, index) == interval(runs, index), "Different printed row")
        return interval(glyphs, index, low, high)

    title = "2016\u5e74" + heading + "\u62a5\u544a"
    require([read(1, j) for j in range(4)] == [title, "\u516c\u53f8\u4ee3\u7801:600321\u516c\u53f8\u7b80\u79f0:\u56fd\u680b\u5efa\u8bbe", ISSUER, title],
            "Different cover, issuer or report period")
    return read


def signed(text, *, minority=False):
    """Small minority allocations may fall below the headline earnings parser's minimum."""
    if minority and (hit := re.fullmatch(r"(-?)([1-9]\d{0,2}|0)\.(\d{2})", text)):
        return int(hit[1] + hit[2] + hit[3])
    return value(text)


def cells(read, page, index, bounds, label, *, continuation=""):
    require(read(page, index, 0, bounds[0]) + continuation == label, "Different net income caption")
    return [signed(read(page, index, lo, hi), minority=label == "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")
            for lo, hi in zip(bounds, bounds[1:])]


def balance(net, owner, minority):
    """Record even a one-fen discrepancy. Never turn the difference into a correction."""
    return [a - b - c for a, b, c in zip(net, owner, minority, strict=True)]


def statement(read, page, index, width):
    return [cells(read, page, index + j, width, label)
            for j, label in enumerate((NET, OWNER, "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca"))]


def first_period(read):
    require(read(3, 10) == UNIT and read(3, 30) + read(3, 32) == YTD and read(3, 34) + read(3, 36) == HOLDER
            and [read(13, j) for j in range(28, 33)] == [
                "\u5408\u5e76\u5229\u6da6\u8868", "2016\u5e741\u20143\u6708", "\u7f16\u5236\u5355\u4f4d:" + ISSUER, UNIT + "\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1", "\u9879\u76ee\u672c\u671f\u91d1\u989d\u4e0a\u671f\u91d1\u989d"],
            "Wrong three-month period")
    summary = cells(read, 3, 35, (210, 325, 442), "")
    total, owners, minority = statement(read, 14, 25, (319, 435, 550))
    require(summary == owners, "Three-month summary differs from statement")
    return owners, balance(total, owners, minority)


def half(read):
    require(read(5, 4) == UNIT and read(5, 5, 300, 470) == "\u4e0a\u5e74\u540c\u671f"
            and read(5, 6) + read(5, 8) == "\u672c\u62a5\u544a\u671f(1-6\u6708)" and read(5, 7, 290, 390) == "\u8c03\u6574\u540e"
            and read(5, 7, 390, 488) == "\u8c03\u6574\u524d" and [read(34, j) for j in range(4, 8)] == [
                "\u5408\u5e76\u5229\u6da6\u8868", "2016\u5e741\u20146\u6708", UNIT, "\u9879\u76ee\u9644\u6ce8\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d"], "Wrong half-year headings")
    summary = cells(read, 5, 11, (190, 290, 390, 488), HOLDER)
    sales = cells(read, 5, 10, (190, 290, 390, 488), "\u8425\u4e1a\u6536\u5165")
    total, owners, minority = statement(read, 34, 40, (338, 440, 550))
    reported = cells(read, 34, 8, (338, 440, 550), "\u4e00\u3001\u8425\u4e1a\u603b\u6536\u5165")
    require(summary[0] == owners[0] and reported[0] == sales[0] and len(set(summary[1:] + [owners[1]])) == 3
            and sales[1] == sales[2] != reported[1], "Unexpected six-month or comparator amounts")
    return owners, balance(total, owners, minority), summary, reported


def third_period(read):
    require(read(3, 10) == UNIT and read(3, 22, 0, 445) + read(3, 23, 0, 445) ==
            "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f(1-9\u6708)\u672b(1-9\u6708)" and [read(15, j) for j in range(32, 36)] == [
                "\u5408\u5e76\u5229\u6da6\u8868", "2016\u5e741\u20149\u6708", "\u7f16\u5236\u5355\u4f4d:" + ISSUER, UNIT + "\u5ba1\u8ba1\u7c7b\u578b:\u672a\u7ecf\u5ba1\u8ba1"], "Wrong nine-month scope")
    header = ["".join(read(15, j, x, y) for j in range(36, 41)) for x, y in zip(COLUMNS, COLUMNS[1:])]
    require(header == ["\u9879\u76ee", "\u672c\u671f\u91d1\u989d(7-9\u6708)", "\u4e0a\u671f\u91d1\u989d(7-9\u6708)", "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)",
                       "\u4e0a\u5e74\u5e74\u521d\u81f3\u62a5\u544a\u671f\u671f\u672b\u91d1\u989d(1-9\u6708)"], "Quarter or cumulative label changed")
    total = cells(read, 16, 43, COLUMNS[1:], NET, continuation=read(17, 1))
    owners = cells(read, 17, 2, COLUMNS[1:], OWNER, continuation=read(17, 3))
    minority = cells(read, 17, 4, COLUMNS[1:], "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")
    require(cells(read, 3, 25, (220, 325, 445), HOLDER) == owners[2:], "Nine-month summary differs")
    return owners, balance(total, owners, minority)


def notes(read, owners):
    require(read(115, 34) == "61\u3001\u672a\u5206\u914d\u5229\u6da6" and read(115, 36) == UNIT and read(115, 37) == "\u9879\u76ee\u672c\u671f\u4e0a\u671f",
            "Missing retained earnings heading")
    start = cells(read, 116, 4, (300, 421, 550), "\u8c03\u6574\u540e\u671f\u521d\u672a\u5206\u914d\u5229\u6da6")
    earnings = cells(read, 116, 5, (300, 421, 550), "\u52a0:\u672c\u671f" + OWNER, continuation=read(116, 6))
    reserve, = cells(read, 116, 7, (300, 421), "\u51cf:\u63d0\u53d6\u6cd5\u5b9a\u76c8\u4f59\u516c\u79ef")
    end = cells(read, 116, 12, (300, 421, 550), "\u671f\u672b\u672a\u5206\u914d\u5229\u6da6")
    require(owners == earnings and start[0] == end[1] and start[0] + earnings[0] - reserve == end[0]
            and all(not read(116, j, 300, 421) for j in (8, 9, 10, 11)), "Retained earnings disagree")
    for page, line in ((153, 33), (154, 13)):
        require(read(page, line - 1) == "\u9879\u76ee\u5e8f\u53f7\u672c\u671f\u6570" and
                cells(read, page, line, (415, 550), "\u5f52\u5c5e\u4e8e\u516c\u53f8\u666e\u901a\u80a1\u80a1\u4e1c\u7684\u51c0\u5229\u6da6A") == owners[:1],
                "Ordinary shareholder table disagrees")
    return pin([start, owners, reserve, end])


def chronology(quarters, annual_value, current, third):
    require(len(quarters) == 4 and len(current) == 3 and all(
        type(v) is int for v in [*quarters, annual_value, *current, third]), "Missing or unsigned amount")
    matches = [sum(quarters[:i]) == v for i, v in enumerate([*current, annual_value], 1)]
    require(matches == [True, True, True, False] and third == quarters[2]
            and annual_value == -sum(quarters) > 0, "Different signed annual contradiction")
    return dict(cumulative_matches=matches, third_matches=True, equal_and_opposite=True, fourth_inferred=False)


def measure(base):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS, "Different reader build")
    previous = annual(base)
    require(pin(previous) == PROOF, "Changed earlier annual grid")
    packet = open_register(base / FOLDER / "readings", READINGS)
    records = expanded(packet)
    proofs, readings, common = {}, [], []
    for path, period, heading, pages in PAPERS:
        file, source = resolve(path, locations(base, "additional"))
        row = records[path]
        require(row["status"] == "direct" and row["complete"] and row["code"] == "600321" and row["period"] == period
                and source == row["source"] and observation(file, source) == packet["ledger"][path],
                "Changed original, date or issuer")
        positions = {n: page_chars(file, n) for n in pages}
        require(digest(file) == source, "Changed paper during verification")
        proofs[path] = [source, pin(positions), pin(row), pin(packet["ledger"][path])]
        readings.append(check(positions, heading))
        common.append(row["common"])
    a, b, c, year = readings
    q1, a_delta = first_period(a)
    h1, b_delta, summary, sales = half(b)
    q3, c_delta = third_period(c)
    total, owners, minority = statement(year, 62, 42, (340, 435, 540))
    result = previous["measurements"]
    published = [value(year(6, 24, lo, hi)) for lo, hi in zip(QUARTERS, QUARTERS[1:])]
    require(list(map(amount, owners)) == result["year"] and list(map(amount, published)) == result["quarters"]
            and h1[1] == owners[1] and sales[1] == value(year(62, 10, 435, 540)) == value(year(5, 22, 300, 390)),
            "Different quarter or comparative column")
    require(common == [[[14, "statement_pair", amount(q1[0]), amount(q1[1]), None]],
                       [[34, "statement_pair", amount(h1[0]), amount(h1[1]), None]],
                       [[3, "summary_pair", amount(q3[2]), amount(q3[3]), None]],
                       [[62, "statement", amount(owners[0])]]], "Original statement positions changed")
    residuals = [a_delta, b_delta, c_delta, balance(total, owners, minority)]
    require(residuals == [[-1, 0], [0, 0], [0, 0, 0, 0], [0, 0]], "Unexpected minority balance")
    return dict(evidence=proofs, annual=PROOF, identity=READINGS, note=notes(year, owners),
                annual_prior_repeated=["revenue", "parent_profit"], h1_summary=list(map(amount, summary)),
                minority_residuals_fen=residuals, h1_prior_ambiguous=True, original_conflict_retained=True,
                **chronology(published, owners[0], [q1[0], h1[0], q3[2]], q3[0]),
                provider_values_used=False, **LOCKS)


def report(base, *, save=False):
    data = measure(base)
    proof = pin(data)
    require(proof == "cf745e82da1c0a80e95272cbcb7ecdafdd9726b6a9c05a1174be490745ef889e", "Different interim or annual records")
    if save:
        require(persist(base / ROOT / "scope-check", data) == proof, "Different saved quarterly check")
    return dict(proof=proof, cumulative_matches=data["cumulative_matches"], third_matches=data["third_matches"],
                equal_and_opposite=True, h1_prior_ambiguous=True, minority_residuals_fen=data["minority_residuals_fen"],
                fourth_inferred=False, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
