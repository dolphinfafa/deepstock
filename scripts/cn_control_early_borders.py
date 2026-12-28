"""Read WinAnsi share digits from original PDF advancement commands on 002357 page 8."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from math import isfinite
from pathlib import Path
import re

from scripts.cn_control_fixed_balances import intervals, locate
from scripts.cn_control_next_balances import CLASSES, balanced
from scripts.cn_control_next_inventory import IDENTITIES
from scripts.cn_paired_fiscal_borders import (
    DEFAULT, ENGINES, INDEX, POSITION, PUBLICATIONS, ROOT as PRIOR, SAFETY, cells, load, local, outlines, persist,
    pin, require, resolve, review, stores, targets,
)
from scripts.cn_paired_fiscal_counts import FISCAL, identity, interpret, norm, verify
from scripts.cn_preceding_share_readings import assignments


CODE = "002357"
NUMBER = "61364443"
ROOT = "cn-control-tail-20261228"
PROOF = "01e889109c15aeeb293e4768d79051f111558e3b963ecd3a8ccd0f09ba9d5ea4"
COVER = re.compile(r"\u80a1\s*\u7968\s*\u4ee3\s*\u7801\s*[:\uff1a]\s*0\s*0\s*2\s*3\s*5\s*7(?!\d)")


def confirm(entry, pages):
    doc = entry[1]
    require(doc["code"] == CODE and pin(doc["organization"]) == IDENTITIES[CODE]
            and doc["standard"] and doc["day"] == "20120803" and doc["period"] == "20120630",
            "Different 2012 interim issuer or version")
    old = identity(NUMBER, entry, pages)
    require(old == dict(code=False, unit=True, period=True), "Changed original heading checks")
    for engine in ENGINES:
        page = pages["pages"][engine][3]
        require(len(COVER.findall(page)) == 1 and "\u56db\u5ddd\u5bcc\u4e34\u8fd0\u4e1a\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f8" in norm(page),
                "Missing labelled code or issuer on page 4")
    return old


def placement(parts, font, matrix, spacing, word):
    """The recorded font size is 1. The 10.5 point scale resides in the text matrix."""
    x, scale = float(matrix[4]), float(matrix[0])
    widths, first = font["/Widths"], int(font["/FirstChar"])
    require(font["/Subtype"] == "/TrueType" and font["/Encoding"] == "/WinAnsiEncoding"
            and "/ToUnicode" not in font and scale > 0, "Unsupported font or scale")
    result = []
    for value in parts:
        if not isinstance(value, (bytes, str)):
            shift = float(value)
            require(isfinite(shift), "Invalid positioning adjustment")
            x -= scale * shift / 1000
            continue
        text = value.original_bytes if isinstance(value, str) else bytes(value)
        for byte in text:
            at = byte-first
            require(0 <= at < len(widths) and 0 < float(widths[at]) <= 2000, "Unsupported glyph or width")
            if byte != 32:
                result.append((x, chr(byte)))
            x += scale * (float(widths[at])/1000 + spacing + (word if byte == 32 else 0))
    return result


def coordinates(page, grid):
    state = {b"Tc": 0, b"Tw": 0, b"Ts": 0, b"Tz": 100}
    stack, spots = [], []
    fonts = page["/Resources"]["/Font"]

    def before(op, args, cm, tm):
        nonlocal state
        if op == b"q":
            stack.append(state.copy())
        elif op == b"Q":
            require(stack, "Unbalanced graphics stack")
            state = stack.pop()
        elif op == b"Tf":
            state["font"] = str(args[0]), float(args[1])
        elif op in (b"Tc", b"Tw", b"Tz", b"Ts"):
            state[op] = float(args[0])
        if op not in (b"Tj", b"TJ") or not grid[1][-1] < tm[5] < grid[1][2]:
            return
        name, size = state["font"]
        if name not in ("/TT0", "/TT1"):
            return
        require(list(cm) == [1, 0, 0, 1, 0, 0] and tm[1] == tm[2] == state[b"Ts"] == 0
                and size == 1 and tm[0] == tm[3] and state[b"Tz"] == 100, "Different text scaling")
        values = args if op == b"Tj" else args[0]
        printed = placement(values, fonts[name], tm, state[b"Tc"], state[b"Tw"])
        for x, ch in printed:
            if x < grid[0][1]:
                continue
            require(ch in "0123456789.,%-+" and x < grid[0][-1], "Unexpected numeric block")
            spots.append((x, tm[5], ch))

    page.extract_text(visitor_operand_before=before)
    require(not stack and len(spots) == 325, "Unexpected table run count")
    return spots


def separate(legacy, digits):
    """Recover the label only after the entire independently positioned numeric suffix agrees."""
    require(len(legacy) == len(digits) == 18, "Unexpected 2012 grid")
    table = legacy[:2]
    for row, columns in zip(legacy[2:], digits[2:], strict=True):
        label = "".join(row)
        quantities = "".join(columns[1:])
        require(len(row) == len(columns) == 10 and not columns[0] and label.endswith(quantities),
                "Independent text fragments disagree with numeric coordinates")
        if quantities:
            label = label[:-len(quantities)]
        table.append([label, *columns[1:]])
    return table


def restore(base):
    import pypdf

    entry = targets(base)[NUMBER]
    roots = stores(base)
    measured, pair, data = outlines(base, NUMBER, entry, roots)
    grid = measured["pages"][0]["grid"]
    original = load(base / PRIOR / "fiscal-grid", POSITION)["records"][NUMBER]
    require(str(pypdf.__version__) == "7.4.2" and original == measured and tuple(ENGINES) == ("pdfium", "pypdf")
            and interpret(pair)[0] == "row", "Different original page or result")
    old = confirm(entry, data)
    path, stamp = resolve(entry[0], roots)
    require(entry[2]["source"] == stamp, "Wrong PDF")
    with pypdf.PdfReader(str(path), strict=False) as pdf:
        positions = coordinates(pdf.pages[7], grid)
    restored = separate(pair[1], cells(positions, grid))
    require(pair[0][2:] == restored[2:], "Disagreement across original rows")
    status, analysis = interpret([pair[0], restored])
    require(status == "read" and analysis and analysis[0]["both_endpoints"]
            and all(analysis[0][k]["full"] for k in ("opening", "closing")), "Incomplete balance check")
    record = dict(input=pin(entry), original=old, source=stamp, issuer=True, code_page=4, amount_page=8,
                  grid=pin(grid), digits=len(positions), matches=len(restored)-2,
                  points=pin([[round(x, 4), round(y, 4), z] for x, y, z in positions]),
                  result=pin(restored), movement=analysis[0]["movement"])
    return record, [balanced(v) for v in analysis[1:]]


def candidates(base, targets):
    docs = assignments(base, False)
    titles = load(base / PRIOR / "titles", PUBLICATIONS)["documents"]
    index = load(base / PRIOR / "readings-index", INDEX["complete"])["records"]
    results, roots = {}, stores(base)
    require(docs.keys() == titles.keys() == index.keys(), "Earlier archive selection changed")
    for p, entry in sorted(docs.items()):
        if titles[p]["code"] != CODE:
            continue
        item, sha = local(base, p, entry, roots)
        require(index[p] == dict(text=sha, source=entry[0], **review(item)), "Different public input")
        results[Path(p).stem] = dict(day=titles[p]["day"], source=pin(index[p]), hits=locate(item, targets))
    return results


def inspect(base):
    record, balances = restore(base)
    packet, old = verify(base)
    require(pin(packet) == FISCAL and NUMBER not in old, "Changed original failed reading")
    ledger = {"interim_open": balances[0], "interim_close": balances[1], "previous": old["60872720"][1],
              "annual_open": old["62196740"][0], "annual_close": old["62196740"][1]}
    links = {key: [[k for k in CLASSES if v[k] == other[k]] for other in balances] for key, v in ledger.items()}
    dates = {"previous": "20120423", "annual_open": "20130309", "annual_close": "20130309",
             "interim_open": "20120803", "interim_close": "20120803"}
    require(packet["records"]["60872720"]["day"] == dates["previous"]
            and packet["records"]["62196740"]["day"] == dates["annual_close"], "Different annual dates")
    fixed = {k: dict(day=dates[k], markers=intervals(v["open"], code=CODE)) for k, v in ledger.items()}
    search = {label+"/"+k: str(ledger[label][k]) for label in ("interim_close", "annual_close")
              for k in ("open", "limited")}
    leads = candidates(base, search)
    return dict(host="quantitative", inputs=[POSITION, FISCAL, PUBLICATIONS, INDEX["complete"]],
                record=record, links=links, fixed=fixed, leads=leads, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Unverified early balances or disclosure search")
    if save:
        persist(base / ROOT / "interim", data)
    return dict(proof=PROOF, rows=data["record"]["matches"], digits=data["record"]["digits"],
                documents=len(data["leads"]), hits=Counter(k for r in data["leads"].values() for k in r["hits"]),
                **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
