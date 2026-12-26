"""Two complete reads of the 73 public documents. Preserve contradictory years and printed gross rates."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import unicodedata

from scripts.capture_cn_band_announcements import collect, DEFAULT, FOLDER, pin, require
from scripts.cn_prior_text import cached

REGISTER = DEFAULT.parents[2] / "docs/research/cn-band-cash-20261227.csv"
COLUMNS = ("symbol", "observation", "published", "record_date", "printed_ex", "printed_payment",
           "gross_yuan_per_ten", "gross_page", "record_page", "ex_pages", "payment_pages", "remarks", "url")
READINGS = "58ac7958622fd826005a6c38396e8e5ea6affa62c10ed5163d432aa44b41c12c"
TABLE = "197def54919eb22dd53e6107f6f8edd9c25aad822a2dbcc32d526a9bca467dff"
DETAILS = "1220161dde37f5b09c8380f65db23ba870980b473303b93214a7cba084c14f12"
EXTRA = {"62890854": "\u6536\u8d2d", "62953747": "\u5065\u9f0e\u751f\u7269", "63733168": "\u914d\u80a1"}
SPECIAL = {"000619": "ex_year_conflict", "002490": "payment_year_conflict", "000861": "ex_page_break",
           "000637": "payment_page_break", "002015": "revised_capital"}
URL = "https://static.cninfo.com.cn/"
D = r"(20[0-9]{2})\u5e74([0-9]{1,2})\u6708([0-9]{1,2})\u65e5"
EX = re.compile(r"\u9664(?:\u6743\u9664\u606f|\u6743|\u606f)\u65e5(?:\u671f)?[\u4e3a:]*" + D)
RECORD = re.compile(r"(?:\u80a1\u6743|\u6743\u76ca)\u767b\u8bb0\u65e5(?:\u671f)?[\u4e3a:]*" + D)
GROSS = re.compile(r"\u6bcf10\u80a1(?:\u5206?\u6d3e)(?:\u53d1|\u606f)?(?:\u73b0(?:\u91d1(?:\u7ea2\u5229|\u80a1\u5229)?)?)?(?:\u4eba\u6c11\u5e01)?"
                   r"([0-9]+(?:\.[0-9]+)?)\u5143(?:\u4eba\u6c11\u5e01)?(?:\u73b0\u91d1)?\(\u542b\u7a0e")
STOCK = re.compile(r"(?:\u9001(?:\u7ea2\u80a1)?|\u8f6c\u589e)(?:\u4eba\u6c11\u5e01\u666e\u901a\u80a1|\u80a1\u672c)?\d+(?:\.\d+)?\u80a1")
PAYMENT = re.compile(r"(?:\u7ea2\u5229\u53d1\u653e\u65e5|\u6d3e\u53d1\u65e5|\u5230\u8d26\u65e5|\u6d3e\u606f\u65e5|\u6d3e\u53d1\u65e5\u671f|\u5c06\u4e8e|A\u80a1\u80a1\u606f\u4e8e|A\u80a1\u7ea2\u5229\u4e8e|\u516c\u53f8\u6df1\u5733\u5206\u516c\u53f8\u4e8e)"
                     r"[\u4e3a:]*" + D)


def compact(s):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", s))


def dtext(hit):
    return date(*(int(v) for v in hit.groups())).strftime("%Y%m%d")


def parsed(pages, code):
    data = [compact(s) for s in pages]
    require(data and code in data[0], "Missing historical stock code")
    if code in ("000861", "000637"):
        # Only the two inspected breaks. A folio was inserted inside a date or immediately ahead of it.
        tail, head = (("\u9664\u6743\u9664\u606f\u65e5\u4e3a:2011", "2\u5e7407\u670801\u65e5") if code == "000861"
                      else ("\u80a1\u606f\u5c06\u4e8e", "22011\u5e7409\u670830\u65e5"))
        require(len(data) >= 2 and data[0].endswith(tail) and data[1].startswith(head), "Changed page break")
        data[1] = data[1][1:]
    text = "".join(data)
    require(not STOCK.search(text), "Check for stock distribution")

    def page(pos):
        for i, value in enumerate(data, 1):
            if pos < len(value):
                return i
            pos -= len(value)
        require(False, "Text outside the original pages")

    def dates(pattern):
        items = []
        for found in pattern.finditer(text):
            first, last = page(found.start()), page(found.end() - 1)
            key = str(first) if first == last else str(first) + "-" + str(last)
            items.append([dtext(found), key])
        return items

    gross = [[r[1], str(page(r.start()))] for r in GROSS.finditer(text)]
    record, ex, payment = dates(RECORD), dates(EX), dates(PAYMENT)
    require(gross and record and ex and payment, "Missing term on issuer pages")
    if len({Decimal(v[0]) for v in gross}) > 1:
        require(code == "002015" and [v[0] for v in gross] == ["0.2", "0.167613"]
                and "\u7531201,088,000\u80a1\u53d8\u66f4\u4e3a239,942,410\u80a1" in text and "\u4ee5\u516c\u53f8\u73b0\u6709\u603b\u80a1\u672c239,942,410\u80a1\u4e3a\u57fa\u6570" in text,
                "Competing gross terms")
        selected = gross[1]
    else:
        selected = gross[0]
    if len({v[0] for v in record}) > 1:
        require(code in {"000869", "000028", "000541"} and "A\u80a1" in text and "B\u80a1" in text
                and text.index("A\u80a1", max(0, RECORD.search(text).start() - 24)) < RECORD.search(text).start()
                and record[1][0] > record[0][0], "Separate the A and B record dates")
    require(len({v[0] for v in ex}) == len({v[0] for v in payment}) == 1, "Competing payment or ex dates")
    return dict(terms=gross, gross=selected, record=record, ex=ex, payment=payment)


def copies(base, *, refresh=False):
    root = base / FOLDER
    status = collect(base)
    info = json.loads((root / "verified.json").read_bytes())
    idx = json.loads((root / "subjects.json").read_bytes())
    outputs, proofs = {}, {}
    total = 0
    for name, (code, day, _) in sorted(idx.items()):
        file = root / "pdf" / (Path(name).stem + ".pdf")
        doc, proof = cached(file, info["records"][name][0], root / "readings", refresh=refresh)
        pages = doc["pages"]
        require(len(pages["pdfium"]) == len(pages["pypdf"]) > 0 and not any(doc["issues"].values()),
                "Incomplete action evidence")
        total += len(pages["pdfium"])
        outputs[name] = (code, day, pages)
        proofs[name] = proof
    require(pin(proofs) == READINGS and total == 164, "Changed distribution readings")
    return outputs, dict(archive=status["versions"], pages=total, documents=len(outputs), digest=pin(proofs))


def original_terms(outputs):
    verified, additional = {}, set()
    for name, (code, stamp, pages) in outputs.items():
        key = Path(name).stem
        if key in EXTRA:
            require(all(code in compact(x[0]) and EXTRA[key] in compact("".join(x)) for x in pages.values()),
                    "Changed supplemental title")
            additional.add(key)
            continue
        one, two = [parsed(pages[reader], code) for reader in ("pdfium", "pypdf")]
        require(one == two, "Document readings differ")
        verified[key] = one
    require(len(verified) == 70 and pin(verified) == DETAILS and additional == EXTRA.keys(), "Changed signed terms")
    return verified


def row(symbol, day, name, issued, terms):
    gross, record, ex, payment = (terms["gross"], terms["record"][0], terms["ex"][0], terms["payment"][0])
    code = symbol[:6]
    require(symbol == code + ".SZ" and issued < record[0] < day
            and (ex[0] == day or (code, ex[0], day) == ("000619", "20100623", "20110623"))
            and (payment[0] == day or (code, payment[0], day) == ("002490", "20100613", "20110613")),
            "Changed chronology")
    return [symbol, day, issued, record[0], ex[0], payment[0], gross[0], gross[1], record[1], ex[1], payment[1],
            SPECIAL.get(code, "standard"), URL + name]


def load_table(file=REGISTER):
    with file.open("r", encoding="ascii", newline="") as stream:
        reader = csv.reader(stream)
        require(tuple(next(reader)) == COLUMNS, "Wrong distribution columns")
        table = list(reader)
    require(len(table) == 70 and pin(table) == TABLE and len({v[-1] for v in table}) == 70
            and len({(v[0], v[1]) for v in table}) == 70 and all(len(r) == len(COLUMNS) for r in table),
            "Wrong dated distribution table")
    return table


def report(base, *, refresh=False):
    outputs, meta = copies(base, refresh=refresh)
    verified = original_terms(outputs)
    table = load_table()
    for expected in table:
        name = expected[-1].removeprefix(URL)
        code, stamp, _ = outputs[name]
        require(expected[0][:6] == code and
                row(expected[0], expected[1], name, stamp, verified[Path(name).stem]) == expected,
                "Changed public distribution evidence")
    return dict(meta, table=TABLE, covered=len(table), printed=DETAILS, ex_dates=sum(v[1] == v[4] for v in table),
                payment_dates=sum(v[1] == v[5] for v in table), remarks=Counter(v[-2] for v in table),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
