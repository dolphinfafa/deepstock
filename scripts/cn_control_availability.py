"""Check original 002564 release amounts, including the distinct actually tradable column."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_control_fixed_balances import (
    DEFAULT, ENGINES, INDEX, PROOF as FIXED, PUBLICATIONS, ROOT, SAFETY, TABLES, assignments, intervals, load, local,
    norm, persist, pin, require, review, stores, verify,
)
from scripts.cn_control_issuer_balances import VERSIONS, borders, cells, coordinate, integer, observation, resolve
from scripts.cn_paired_table_rules import mesh


EVENTS = {
    "march": ["20140307", "20140311", "63645938", "63645939"],
    "september": ["20140910", "20140912", "1200219616", "1200219617"],
}
TABLE = {
    "63645938": [[2, 1, 10]], "63645939": [[2, 0, 3], [3, 0, 6]],
    "1200219616": [[2, 1, 12]], "1200219617": [[2, 0, 3], [3, 0, 8]],
}
BASES = {"march": ["62972804", "63868852"], "september": ["64026443", "1200141451"]}
LISTED = re.compile(r"\u672c\u6b21\u9650\u552e\u80a1\u4efd\u53ef\u4e0a\u5e02\u6d41\u901a(?:\u65e5|\u65f6\u95f4)(?:\u4e3a|:)(20\d\d)\u5e74(\d+)\u6708(\d+)\u65e5")
PROOF = "c3d331e1ceacea84231a919eebca8193d82c43440e4e625009e0fb209c9a734f"


def total(table, index):
    amounts = [integer(row[index]) for row in table[1:]]
    require(all(type(x) is int and x >= 0 for x in amounts)
            and sum(amounts[:-1]) == amounts[-1] > 0, "Release amount or total mismatch")
    return amounts[-1]


def columns(table, number):
    size = 9 if number in EVENTS["march"] else 11
    actual = number == "63645939"
    require(len(table) == size and all(len(r) == (6 if actual else 5) for r in table)
            and table[0][3] == "\u672c\u6b21\u89e3\u9664\u9650\u552e\u6570\u91cf(\u80a1)" and "".join(table[-1][:2]) == "\u5408\u8ba1"
            and all(r[2] == r[3] for r in table[1:]), "Invalid release class or table")
    released = total(table, 3)
    available = None
    if actual:
        require(table[0][4] == "\u672c\u6b21\u5b9e\u9645\u53ef\u4e0a\u5e02\u6d41\u901a\u6570\u91cf(\u80a1)", "Missing actual release header")
        available = total(table, 4)
        require(available < released and all(integer(r[4]) <= integer(r[3]) for r in table[1:]),
                "Actual amount would exceed release")
    return released, available


def body(text, number, target, released):
    normalized = norm(text).replace(",", "")
    days = [y+m.zfill(2)+d.zfill(2) for y, m, d in LISTED.findall(normalized)]
    require(days and set(days) == {target}, "Missing or conflicting release date")
    if number == "1200219617":
        require("\u5b9e\u9645\u53ef\u4e0a\u5e02\u6d41\u901a\u6570\u91cf\u4e3a"+str(released)+"\u80a1" in normalized, "Missing actual narrative amount")
    else:
        require(any(t+str(released)+"\u80a1" in normalized for t in
                    ("\u672c\u6b21\u89e3\u9664\u9650\u552e\u80a1\u4efd\u7684\u6570\u91cf\u4e3a", "\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u6570\u91cf\u4e3a", "\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u603b\u6570\u4e3a")),
                "Release total conflicts with narrative")
    return {"days": len(days), "code": bool(re.search(r"(?<![0-9])002564(?![0-9])", normalized))}


def detailed_document(base, roots, path, receipt, index, target):
    import pypdfium2 as pdfium

    number = Path(path).stem
    value = resolve(path, roots)
    require(value and observation(*value) == receipt and str(pdfium.PYPDFIUM_INFO) == VERSIONS[0],
            "Original PDF or renderer changed")
    data, stamp = local(base, path, receipt, roots)
    require(dict(text=stamp, source=value[1], **review(data)) == index, "Changed announcement")
    parts, blocks = [], []
    with pdfium.PdfDocument(str(value[0])) as doc:
        for page, start, stop in TABLE[number]:
            bounds = borders(doc, page)
            layout = mesh(bounds)
            pos = coordinate(*value, page, base / ROOT / "grid")
            a, b = [cells(pos[k], layout)[start:stop] for k in ENGINES]
            require(a == b and len(a) == stop-start, "Different physical release cells")
            parts.extend(a)
            blocks.append(dict(page=page, positions=pin(pos), bounds=pin(bounds), cells=pin(a)))
    quantity, actual = columns(parts, number)
    findings = [body("".join(data["pages"][k]), number, target, quantity) for k in ENGINES]
    require(findings[0] == findings[1], "Inconsistent printed announcement date")
    return dict(source=pin(index), panels=blocks, rows=len(parts)-2, **findings[0]), quantity, actual, parts


def document(base, roots, path, receipt, index, target):
    return detailed_document(base, roots, path, receipt, index, target)[:3]


def apply(row, n):
    require(type(n) is int and 0 < n <= row["limited"] and row["limited"] + row["open"] == row["issued"],
            "Unbalanced or impossible release")
    return dict(open=row["open"]+n, limited=row["limited"]-n, issued=row["issued"])


def inspect(base):
    statements, original = verify(base)
    earlier = load(base / ROOT / "fixed-amounts", FIXED)
    require(pin(statements) == TABLES and earlier["inputs"] == [TABLES, INDEX["complete"]], "Different opening facts")
    roots = stores(base)
    selected = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    record = load(base / ROOT / "readings-index", INDEX["complete"])["records"]
    archived = assignments(base, False)
    paths = {Path(p).stem: p for p, r in selected.items() if "release" in r["kind"] and r["day"][:4] == "2014"}
    require(paths.keys() == TABLE.keys(), "Changed release population")
    events = {}
    for key, (posted, target, main, adviser) in EVENTS.items():
        docs, release = {}, []
        for n in (main, adviser):
            path = paths[n]
            item = selected[path]
            require(item["code"] == "002564" and item["day"] == posted < target, "Invalid issuer or listing date")
            facts, amount, actual = document(base, roots, path, archived[path], record[path], target)
            docs[n] = facts
            release.append((amount, actual))
        require(docs[main]["code"] and docs[main]["rows"] == docs[adviser]["rows"]
                and release[0][0] == release[1][0] and release[0][1] is None, "Unconfirmed adviser amount")
        nominal, tradable = release[1]
        require((tradable is None) == (key == "september"), "Expected numeric column or narrative")
        if key == "september":
            tradable = nominal
        proposals = {}
        for n in BASES[key]:
            for kind, quantity in (("nominal", nominal), ("actual", tradable)):
                after = apply(original[n][1], quantity)
                compared = {}
                for candidate, (a, b) in sorted(original.items()):
                    for label, values in (("opening", a), ("closing", b)):
                        if same := [k for k in after if after[k] == values[k]]:
                            compared[candidate+"/"+label] = same
                proposals[n+"/"+kind] = dict(intervals=intervals(after["open"]), equal=compared,
                    date=statements["records"][n]["day"])
        events[key] = dict(documents=docs, published=posted, effective=target, reduced=tradable < nominal, bases=proposals)
    return dict(host="quantitative", inputs=[FIXED, TABLES, INDEX["complete"]], events=events, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed tradable quantity comparison")
    if save:
        persist(base / ROOT / "listing-amounts", data)
    return dict(proof=PROOF, reduced=sum(v["reduced"] for v in data["events"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
