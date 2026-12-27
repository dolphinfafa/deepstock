"""Independently check three page grids in the opposite-sign annual and quarterly exception."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import FOLDER, locations, observation
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import MONEY, amount, pin
from scripts.report_cn_statement_evidence import require

SOURCE = "53f23df3978649f9e8ba5b509dc1910f5f47a9283c3b212b9b8ea4f7dfeb14d4"
READINGS = "e64e403be78644b2a4777f94173e91b30277e56ab3650e82aa548000f2d4e564"
PROOF = "68168568f2b927249dc231be4dddce9667a52d56f7f32bb9de47f948e2c0ed04"
PAGES = (5, 6, 62)
QUARTERS = (193, 277, 369, 454, 545)
YEARS = (206, 300, 390, 450, 550)


def interval(rows, line, low=0, high=600):
    return "".join(v for x, v in rows[line][1] if low <= x < high)


def value(text):
    found = MONEY.fullmatch(text)
    require(found is not None, "Ambiguous sign or amount on the independently bound grid")
    return (-1 if found[1] else 1) * int(found[2].replace(",", "") + found[3])


def grid(points):
    yearly, quarter, statement = [axes(points[n]) for n in PAGES]
    require(all(interval(table, n, 410, 548) == "\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"
                for table, n in ((yearly, 18), (quarter, 19), (statement, 8))),
            "Unexpected currency or units")
    label = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
    require(interval(yearly, 20, 206, 300) == "2016\u5e74" and interval(yearly, 20, 300, 390) == "2015\u5e74"
            and interval(yearly, 20, 450, 550) == "2014\u5e74"
            and interval(yearly, 23, 0, 206) + interval(yearly, 24) == label,
            "Wrong year heading or parent label")
    annual = [value(interval(yearly, 23, YEARS[i], YEARS[i + 1])) for i in (0, 1)]
    require(interval(quarter, 20) == "\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6"
            and interval(quarter, 23) + interval(quarter, 25) == label
            and not interval(quarter, 24, 0, 193) and "\u5dee\u5f02\u8bf4\u660e" in interval(quarter, 32)
            and interval(quarter, 33) == "\u25a1\u9002\u7528\u221a\u4e0d\u9002\u7528", "Wrong quarter heading, row or note")
    separated = [value(interval(quarter, 24, x, y)) for x, y in zip(QUARTERS, QUARTERS[1:])]
    require("\u5408\u5e76\u5229\u6da6\u8868" in interval(statement, 6) and interval(statement, 9, 340, 435) == "\u672c\u671f\u53d1\u751f\u989d"
            and interval(statement, 9, 435, 540) == "\u4e0a\u671f\u53d1\u751f\u989d"
            and interval(statement, 43, 0, 340) == "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", "Wrong consolidated amount")
    columns = [value(interval(statement, 43, 340, 435)), value(interval(statement, 43, 435, 540))]
    require(columns == annual, "Statement and summary disagree")
    return dict(year=[amount(x) for x in annual], quarters=[amount(x) for x in separated],
                sum_digest=amount(sum(separated)), opposite=annual[0] * sum(separated) < 0, note="not_applicable")


def measure(base):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS, "Wrong grid readers")
    packet = open_register(base / FOLDER / "readings", READINGS)
    paths = [p for p, row in packet["records"].items() if row["source"] == SOURCE]
    require(len(paths) == 1 and packet["host"] == "quantitative", "Different independent filing")
    path, = paths
    row = packet["records"][path]
    entry = resolve(path, locations(base, "additional"))
    require(entry and entry[1] == SOURCE and observation(*entry) == packet["ledger"][path]
            and row["complete"] and row["checked_sum"] and not row["balanced"] and row["period"] == "20161231",
            "Different source original")
    points = {page: page_chars(entry[0], page) for page in PAGES}
    readings = [grid({page: points[page][engine] for page in PAGES}) for engine in ("pdfium", "pypdf")]
    first, second = readings
    require(first == second and first["opposite"] and digest(entry[0]) == SOURCE
            and row["common"] == [[62, "statement", first["year"][0]]]
            and len(row["quarters"]) == 1 and row["quarters"][0][:5] == [6, *first["quarters"]]
            and row["quarters"][0][-1] == first["sum_digest"], "Different physical or signed comparison")
    return dict(source=SOURCE, evidence=READINGS, grid_sha256=pin(points), pages=list(PAGES),
                measurements=first, observations=0, holdout_locked=True, strategy_input_approved=False,
                outcomes_examined=False)


def report(base, *, save=False):
    packet = measure(base)
    require(pin(packet) == PROOF, "Different quarterly grid evidence")
    if save:
        persist(base / FOLDER / "quarter-grid", packet)
    return dict(proof=pin(packet), pages=packet["pages"], annual_matches=True,
                opposite=packet["measurements"]["opposite"], header_note=packet["measurements"]["note"],
                holdout_locked=True, outcomes_examined=False, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
