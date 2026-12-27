"""Position-only diagnostics for each annual warning. Keep source precision and all conflicting numbers."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import SERVER, observation
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_missing_earnings import MISSING, pin, require
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_late_versions import FOLLOWING


GRIDS = "5c12e5c7bd10ffc549387e3b5b9741d076862b1d4968bfcaa75af2ab066e4775"
# Summary, quarter heading, consolidated heading and parent row. Final entries are continuations.
PAGES = {
    "000667-20200606": [7, 8, 97, 98],
    "000923-20200624": [6, 7, 71, 73],
    "000939-20200930": [7, 9, 177, 179, 178],
    "000980-20200623": [8, 9, 81, 82],
    "002355-20200615": [6, 7, 75, 77],
    "002359-20200624": [8, 9, 112, 113],
    "600086-20200623": [6, 7, 61, 62],
    "600545-20200630": [8, 8, 65, 66, 9],
    "600545-20200806": [8, 8, 65, 66, 9],
    "600568-20200530": [7, 8, 108, 109],
    "600634-20201125": [8, 9, 95, 96],
    "600671-20200612": [7, 8, 102, 103],
    "600671-20200613": [7, 8, 102, 103],
    "600807-20200624": [6, 7, 77, 79, 5],
    "601258-20200623": [6, 7, 74, 75],
    "603157-20200630": [7, 9, 95, 96],
}
# Heading line, inclusive label span, and X boundaries in PDF points. Rows are zero-based.
# The three groups refer to the year, consolidated statement and four quarterly cells respectively.
LINES = {
    "000667": ((6, 11, 13, 94, 186), (4, 7, 9, 318, 448), (20, 23, 25, 191, 281, 370, 456)),
    "000923": ((21, 23, 25, 192, 286), (26, 14, 14, 267, 425), (10, 12, 12, 202, 292, 382, 472)),
    "000939": ((29, 34, 36, 178, 241), (1, 25, 25, 260, 424), (6, 8, 8, 201, 291, 379, 458)),
    "000980": ((35, 37, 39, 190, 288), (16, 41, 41, 260, 424), (24, 26, 26, 201, 291, 379, 458)),
    "002355": ((28, 31, 31, 288, 359), (26, 1, 1, 330, 451), (15, 17, 17, 201, 291, 379, 458)),
    "002359": ((18, 20, 22, 191, 289), (11, 37, 37, 260, 424), (10, 12, 12, 201, 291, 379, 458)),
    "600086": ((6, 10, 11, 193, 289), (7, 14, 15, 331, 437), (12, 15, 17, 198, 292, 385, 484)),
    "600545": ((5, 8, 8, 240, 328), (27, 12, 14, 415, 477), (42, 2, 2, 225, 315, 385, 459)),
    "600568": ((33, 36, 37, 157, 250), (30, 29, 30, 342, 437), (26, 30, 32, 164, 249, 334, 419)),
    "600634": ((18, 21, 23, 152, 238), (26, 33, 35, 304, 405), (19, 22, 24, 161, 249, 333, 413)),
    "600671": ((8, 13, 15, 104, 189), (4, 9, 10, 333, 437), (17, 20, 22, 181, 267, 352, 437)),
    "600807": ((3, 7, 8, 169, 264), (39, 1, 2, 333, 434), (3, 6, 8, 173, 264, 354, 438)),
    "601258": ((5, 8, 8, 317, 444), (27, 36, 37, 330, 437), (10, 13, 15, 201, 300, 401, 491)),
    "603157": ((23, 26, 26, 225, 301), (4, 17, 19, 372, 448), (5, 8, 8, 227, 303, 373, 450)),
}
THOUSANDS = {"600545", "603157"}
SUMMARY = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
PARENT = re.compile(r"1[.\u3001]\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8(?:\u6240\u6709\u8005|\u80a1\u4e1c)\u7684\u51c0\u5229\u6da6(?:\(\u51c0\u4e8f\u635f\u4ee5\u201c[-\uff0d]\u201d\u53f7\u586b\u5217\))?")
QUARTERS = "\u7b2c\u4e00\u5b63\u5ea6\u7b2c\u4e8c\u5b63\u5ea6\u7b2c\u4e09\u5b63\u5ea6\u7b2c\u56db\u5b63\u5ea6"
DECIMAL = re.compile(r"(-?)(0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)(?:\.([0-9]{2}))?")


def signed(value, code):
    matched = DECIMAL.fullmatch(value)
    integral = code in THOUSANDS or code == "601258"
    require(matched and integral == (matched[3] is None), "Ambiguous physical cell or precision")
    units = int(matched[2].replace(",", "")) * (100000 if code in THOUSANDS else 100)
    return (-1 if matched[1] else 1) * (units + int(matched[3] or 0))


def field(rows, first, last, low=0, high=1200):
    require(0 <= first <= last < len(rows) and 0 <= low < high, "Missing reported line or column")
    return "".join(v for n in range(first, last + 1) for x, v in rows[n][1] if low <= x < high)


def annual(code, lines, config, *, statement=False, header=None):
    h, start, last, lo, hi = config
    heads = header if header is not None else lines
    part = field(heads, h, h, lo, hi)
    label = field(lines, start, last, 0, lo)
    if statement:
        require(PARENT.fullmatch(label), "Wrong parent result")
        if code == "000667":
            require(part == "\u672c\u5e74\u91d1\u989d" and field(heads, h, h, hi) == "\u4e0a\u5e74\u91d1\u989d", "Wrong current heading")
        else:
            require(part == "2019\u5e74\u5ea6" and field(heads, h, h, hi) == "2018\u5e74\u5ea6", "Wrong statement heading")
        previous = signed(field(lines, start, last, hi), code)
    else:
        require(label == SUMMARY + ("(\u5143)" if code.startswith("0") else "")
                and part == "2019\u5e74" and "2018\u5e74" in field(heads, max(h - 4, 0), h + 1, hi),
                "Wrong year, summary units or label")
        previous = None
    return signed(field(lines, start, last, lo, hi), code), previous


def quarter(code, heading, lines, config):
    h, start, last, *boundaries = config
    require(field(heading, h, h).removeprefix("\u9879\u76ee") == QUARTERS
            and field(lines, start, last, 0, boundaries[0]) == SUMMARY, "Wrong quarterly heading or concept")
    out = []
    for early, later in zip(boundaries, boundaries[1:] + [1200], strict=True):
        require("\u5b63\u5ea6" in field(heading, h, h, early, later), "Shifted quarterly column")
        out.append(signed(field(lines, start, last, early, later), code))
    return out


def interpreted(code, tables):
    summary, q_head, s_head, profit, *extra = tables
    head = extra[0] if code == "000939" else s_head
    quarter_body = extra[0] if code == "600545" else q_head
    sal, acc, qtr = LINES[code]
    reported, _ = annual(code, summary, sal)
    net, previous = annual(code, profit, acc, header=head, statement=True)
    quarters = quarter(code, q_head, quarter_body, qtr)
    text = field(s_head, 0, len(s_head) - 1)
    unit = "\u5343\u5143" if code in THOUSANDS else "\u5143"
    tag = "\u5355\u4f4d:" + unit + "\u5e01\u79cd:\u4eba\u6c11\u5e01"
    if code.startswith("0"):
        require(("\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143" if code == "000667" else "\u5355\u4f4d:\u5143") in text
                and "\u5355\u4f4d:\u5143" in field(q_head, 0, qtr[0]), "Missing yuan unit")
    else:
        require(tag in text, "Wrong consolidated unit")
        before = extra[0] if code == "600807" else summary
        require(tag in field(before, 0, len(before) - 1) and tag in field(q_head, 0, qtr[0]),
                "Unverified quarter or summary units")
    require("\u5408\u5e76\u5229\u6da6\u8868" in text and "\u6bcd\u516c\u53f8\u5229\u6da6\u8868" not in text.split("\u5408\u5e76\u5229\u6da6\u8868")[-1]
            and ("2019\u5e74" in text or code == "000939"), "Wrong statement")
    return reported, net, previous, quarters


def physical(points, code):
    observed = []
    for reader in ("pdfium", "pypdf"):
        s, net, old, quarters = interpreted(code, [axes(page[reader]) for page in points])
        observed.append(dict(annual=amount(s), statement=amount(net), previous=amount(old),
                             quarters=[amount(q) for q in quarters], quarterly=amount(sum(quarters)),
                             annual_difference=s - net, quarter_difference=net - sum(quarters),
                             opposite=s * net < 0 or sum(quarters) * net < 0, zero=0 in (s, net, sum(quarters))))
    require(observed[0] == observed[1], "Different physical readings")
    return observed[0]


def measure(base):
    import pypdf
    import pypdfium2

    require([str(pypdfium2.PYPDFIUM_INFO), pypdf.__version__] == VERSIONS, "Different PDF engines")
    original = load(base / MISSING / "following", FOLLOWING)["papers"]
    sources = {v["code"] + "-" + v["stamp"]: p for p, v in original.items()
               if v["warnings"] or v["status"] == "conflict"}
    require(sources.keys() == PAGES.keys() and {name[:6] for name in sources} == LINES.keys(),
            "Unexpected annual warning cohort")
    checks = {}
    for key, path in sorted(sources.items()):
        file = resolve(path, [base / n for n in SERVER])
        entry = original[path]
        require(file and observation(*file)[0] == entry["digest"] and entry["period"] == "20191231",
                "Changed annual warning document")
        numbers = PAGES[key]
        readings = {n: page_chars(file[0], n) for n in dict.fromkeys(numbers)}
        record = physical([readings[n] for n in numbers], key[:6])
        require(entry["value"] in (None, record["statement"])
                and ("quarter_warning" not in entry["warnings"] or record["quarter_difference"])
                and ("competing_values" not in entry["warnings"] or record["annual_difference"]),
                "Earlier confirmed positions or warning changed")
        checks[path] = dict(numbers=numbers, source=entry["digest"], proof=pin(readings), code=key[:6], **record)
    require(len(checks) == 16, "Different annual scope")
    return dict(checks=checks, original=FOLLOWING, versions=VERSIONS, **LOCKS)


def report(base, *, save=False):
    packet = measure(base)
    key = pin(packet)
    require(key == GRIDS, "Changed source, location or annual checks")
    if save:
        require(persist(base / MISSING / "grids", packet) == key, "Different annual grids")
    checked = list(packet["checks"].values())
    return dict(proof=key, readings=len(checked), issuers=len({v["code"] for v in checked}),
                physical_pages=sum(len(set(v["numbers"])) for v in checked),
                precision=Counter("thousands" if v["code"] in THOUSANDS else "yuan" if v["code"] == "601258"
                                  else "fen" for v in checked),
                opposite=sum(v["opposite"] for v in checked), zero=sum(v["zero"] for v in checked),
                annual_differences=sorted(v["annual_difference"] for v in checked if v["annual_difference"]),
                quarterly_differences=sorted(v["quarter_difference"] for v in checked if v["quarter_difference"]),
                **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
