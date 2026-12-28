"""Read the six 002564 fiscal statements and distribution notice against physical table rules."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.cn_control_disclosure_readings import (
    DEFAULT, ENGINES, INDEX, PUBLICATIONS, ROOT, SAFETY, assignments, load, local, observation, persist, pin, require,
    resolve, review, stores,
)
from scripts.cn_paired_fiscal_borders import VERSIONS, borders, cells, coordinate, panel
from scripts.cn_paired_table_readings import ROLE, integer, interpret, norm, ratio


CODE = "002564"
PAYOUT = "64026443"
AREAS = {
    "62232823": [34, 1, 11], "62972804": [23, 1, 11], "63868852": [36, 1, 11],
    "1200141451": [30, 1, 18], "1200883399": [36, 1, 18], "1201493941": [30, 1, 18],
    PAYOUT: [2, 23, 28],
}
CLASSES = ("limited", "open", "issued")
PROOF = "e994e3412a2aa753084b3c5c44f01f0b8c3bf0fbf74fd13fc3876488e7d4a16d"


def selections(base):
    titles = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    earlier = load(base / ROOT / "readings-index", INDEX["complete"])
    docs = assignments(base, False)
    require(earlier["selection"] == PUBLICATIONS and earlier["ledger"] == pin(docs)
            and titles.keys() == earlier["records"].keys() == docs.keys(), "Changed public source")
    chosen = {}
    for path, doc in titles.items():
        number = Path(path).stem
        if number != PAYOUT and (doc["form"] != "full" or doc["period"][4:] not in ("0630", "1231")):
            continue
        observation = earlier["records"][path]
        require(number in AREAS and number not in chosen and doc["code"] == CODE and
                path[10:20].replace("-", "") == doc["day"] and docs[path][0] == observation["source"]
                and any(a <= AREAS[number][0] <= z for a, z in observation["events"]["movement"]),
                "Unexpected document, date or candidate page")
        if number == PAYOUT:
            require("allocation" in doc["kind"] and doc["day"] == "20140515", "Different distribution")
        else:
            require(doc["standard"] and doc["period"] < doc["day"], "Period or version mismatch")
        chosen[number] = path, doc, docs[path], observation
    require(chosen.keys() == AREAS.keys(), "Incomplete set of primary statements")
    return chosen


def view(base, number, entry, roots):
    import pypdfium2 as pdfium

    path, doc, saved, previous = entry
    require(str(pdfium.PYPDFIUM_INFO) == VERSIONS[0], "Changed PDF rules")
    value = resolve(path, roots)
    require(value and observation(*value) == saved, "Missing original PDF")
    file, version = value
    data, proof = local(base, path, saved, roots)
    require(dict(text=proof, source=version, **review(data)) == previous, "Changed original page text")
    page, begin, stop = AREAS[number]
    with pdfium.PdfDocument(str(file)) as pdf:
        bounds = borders(pdf, page)
    grid = panel(bounds, begin, stop)
    require(len(grid[0]) == (7 if number == PAYOUT else 11), "Unresolved printed columns")
    pts = coordinate(file, version, page, base / ROOT / "grid")
    tables = [cells(pts[e], grid) for e in ENGINES]
    body, units = [], []
    for engine in ENGINES:
        raw = data["pages"][engine]
        first = norm("".join(raw[:6]))
        table = norm(raw[page-1])
        require(re.search(r"(?<![0-9])002564(?![0-9])", first)
                and not re.search(r"\u5355\u4f4d:[\u767e\u5343\u4e07\u4ebf]\u80a1", table), "Changed issuer or scaled unit")
        year = doc["period"][:4] if number != PAYOUT else None
        if year:
            term = "\u534a\u5e74\u5ea6\u62a5\u544a" if doc["period"].endswith("0630") else "\u5ea6\u62a5\u544a"
            require(year+"\u5e74"+term in first or term == "\u5ea6\u62a5\u544a" and year+"\u5e74\u5e74\u5ea6\u62a5\u544a" in first, "Missing fiscal heading")
        body.append(norm("".join(raw)))
        units.append("\u5355\u4f4d:\u80a1" in table)
    details = dict(source=pin(entry), number=number, day=doc["day"], period=doc["period"],
                   page=page, grid=pin(grid), positions=pin(pts), rules=pin(bounds), readings=pin(tables),
                   identical=sum(a == b for a, b in zip(*tables, strict=True)), lines=len(tables[0]), unit=units)
    return tables, details, body


def distribution(tables):
    a, b = tables
    require(all(len(t) == 5 and all(len(row) == 6 for row in t)
                and "".join(t[0]) == "\u672c\u6b21\u53d8\u52a8\u524d\u672c\u6b21\u53d8\u52a8\u589e\u51cf(+,-)\u672c\u6b21\u53d8\u52a8\u540e"
                and t[1] == ["", "\u6570\u91cf", "\u6bd4\u4f8b%", "\u9001\u80a1", "\u6570\u91cf", "\u6bd4\u4f8b%"] for t in tables)
            and a[1:] == b[1:], "Different allocation table structure")
    balances = []
    for column in (1, 4):
        counts = {}
        total = integer(a[-1][column])
        for k, row in zip(CLASSES, a[2:], strict=True):
            n = integer(row[column])
            require(re.fullmatch(ROLE[k], row[0]) and total and n is not None
                    and ratio(row[column+1], n, total) == "agrees", "Unverified distribution row")
            counts[k] = n
        require(counts["open"] + counts["limited"] == total, "Distribution total discrepancy")
        balances.append(counts)
    require(all(integer(row[3]) == balances[1][k]-balances[0][k] for k, row in zip(CLASSES, a[2:], strict=True)),
            "Distribution subtotal discrepancy")
    return balances


def reference(number, side, key, amount):
    require(number in AREAS and side in ("opening", "closing") and key in CLASSES
            and type(amount) is int and amount >= 0, "Unknown comparison key or invalid share amount")
    return pin([PUBLICATIONS, CODE, number, side, key, amount])


def verify(base):
    roots, facts, original = stores(base), {}, {}
    for number, entry in sorted(selections(base).items()):
        tables, details, text = view(base, number, entry, roots)
        if number == PAYOUT:
            balances = distribution(tables)
            details["changes"] = dict.fromkeys(CLASSES, "agrees")
        else:
            kind, values = interpret(tables)
            require(kind == "read" and values and values[0]["both_endpoints"]
                    and all(values[0][s]["full"] for s in ("opening", "closing")), "Ambiguous class table")
            parsed, *balances = values
            details["changes"] = parsed["movement"]
        claims = {}
        for side, row in zip(("opening", "closing"), balances, strict=True):
            claims[side] = {k: reference(number, side, k, row[k]) for k in CLASSES}
        details["claims"] = claims
        details["totals_in_prose"] = [all(re.search(r"(?<![0-9])"+str(row["issued"])+r"\u80a1", t.replace(",", ""))
                                          for t in text) for row in balances]
        facts[number], original[number] = details, balances
    earlier = {"62972804": "62232823", "63868852": "62232823",
               "1200141451": "63868852", "1200883399": "63868852", "1201493941": "1200883399"}
    continuity = {n: [m, [k for k in CLASSES if original[n][0][k] == original[m][1][k]]]
                  for n, m in earlier.items()}
    data = dict(host="quantitative", inputs=[PUBLICATIONS, INDEX["complete"]], records=facts,
                carry=continuity, **SAFETY)
    return data, original


def counts(data):
    rows = list(data["records"].values())
    return dict(documents=len(rows), unit=sum(all(v["unit"]) for v in rows),
                identical=sum(v["identical"] for v in rows), rows=sum(v["lines"] for v in rows),
                carry=sum(len(k) == 3 for _, k in data["carry"].values()),
                changes=Counter(x for row in rows for x in row["changes"].values()))


def report(base=DEFAULT.parent, *, save=False):
    data, _ = verify(base)
    require(pin(data) == PROOF, "Changed physical observations")
    if save:
        persist(base / ROOT / "issuer-balances", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
