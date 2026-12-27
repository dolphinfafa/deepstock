"""Check printed changes in locally held paired event notices without treating plans as execution."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.cn_paired_table_readings import (
    DEFAULT, ENGINES, EVIDENCE, HOST, LOCATION, PUBLICATIONS, ROOT, SAFETY, assignments, integer, load,
    local, norm, persist, pin, ratio, require, resolve, stores, tables,
)

TARGETS = {
    "1207969625": ("603421", "20200630", 3, "capitalization"),
    "1207991735": ("601127", "20200702", 2, "second"),
    "1207995730": ("601127", "20200703", 2, "planned"),
    "1208194767": ("600933", "20200819", 4, "cancellation"),
    "1208435877": ("600933", "20200915", 6, "unlock"),
    "1208473323": ("600933", "20200923", 5, "unlock"),
    "1208538971": ("601127", "20201013", 2, "third"),
}
QUARTERS = {
    "second": ("20200331", "20200630", "\u53d1\u884c\u80a1\u4efd"),
    "third": ("20200630", "20200930", "\u80a1\u6743\u6fc0\u52b1\u56de\u8d2d\u6ce8\u9500"),
}
COLUMNS = {
    "capitalization": (1, 3, [2]), "planned": (1, 3, [2]), "unlock": (1, 3, [2]),
    "second": (1, 4, [2, 3]), "third": (1, 4, [2, 3]), "cancellation": (1, 4, [3]),
}
RESULT = "546919f5b0278757e598551a1ad01157e02b73c15dd8bd39e50ed3e65272501e"


def date_term(stamp):
    return stamp[:4] + "\u5e74" + str(int(stamp[4:6])) + "\u6708" + str(int(stamp[6:])) + "\u65e5"


def layout(rows, kind):
    require(rows and all(len(line) == len(rows[0]) for line in rows), "Inconsistent notice structure")
    cols = len(rows[0])
    labels = [r[0] for r in rows[1:]]
    h = rows[0]
    if kind in QUARTERS:
        left, right, middle = QUARTERS[kind]
        require(h == ["\u80a1\u4efd\u7c7b\u522b", "\u53d8\u52a8\u524d(" + date_term(left) + ")", middle, "\u672c\u6b21\u53ef\u8f6c\u503a\u8f6c\u80a1",
                      "\u53d8\u52a8\u540e(" + date_term(right) + ")"] and
                labels == ["\u6709\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1", "\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1", "\u603b\u80a1\u672c"], "Unverified dated notice")
    elif kind == "planned":
        require(h == ["", "\u53d8\u52a8\u524d(\u80a1)", "\u53d8\u52a8\u6570(\u80a1)", "\u53d8\u52a8\u540e(\u80a1)"]
                and labels == ["\u6709\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1", "\u65e0\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1", "\u80a1\u4efd\u5408\u8ba1"], "Unknown cancellation schedule")
    elif kind == "capitalization":
        require(h == ["", "", "\u53d8\u52a8\u6570", ""] and rows[1] == ["", "\u672c\u6b21\u53d8\u52a8\u524d", "\u8f6c\u589e", "\u672c\u6b21\u53d8\u52a8\u540e"]
                and labels[1:] == ["\u4e00\u3001\u6709\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u4efd(\u975e\u6d41\u901a\u80a1)", "\u4e8c\u3001\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u4efd(\u6d41\u901a\u80a1)",
                                   "1\u3001A\u80a1", "\u4e09\u3001\u80a1\u4efd\u603b\u6570"] and rows[4][1:] == rows[3][1:],
                "Different distribution table")
        return {"limited": 2, "open": 3, "issued": 5}
    elif kind == "unlock":
        require(h == ["\u7c7b\u522b", "\u672c\u6b21\u53d8\u52a8\u524d", "\u672c\u6b21\u53d8\u52a8\u6570", "\u672c\u6b21\u53d8\u52a8\u540e"]
                and len(labels) == 3 and labels[:2] == ["\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4efd", "\u6709\u9650\u552e\u6761\u4ef6\u80a1\u4efd"]
                and labels[2] in ("\u80a1\u4efd\u5408\u8ba1", "\u603b\u8ba1"), "Unknown restriction schedule")
        return {"open": 1, "limited": 2, "issued": 3}
    else:
        require(kind == "cancellation" and cols == 6 and h[1] == "\u672c\u6b21\u53d8\u52a8\u524d" and h[4] == "\u672c\u6b21\u53d8\u52a8\u540e"
                and h[3] == "\u672c\u6b21\u589e\u51cf\u53d8\u52a8(+\u3001-)" and all("\u6bd4\u4f8b" in h[n] for n in (2, 5))
                and labels == ["\u6709\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1", "\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1", "\u80a1\u4efd\u603b\u989d"], "Unverified change schedule")
    return {"limited": 1, "open": 2, "issued": 3}


def delta(s):
    amount = integer(s[1:] if s.startswith(("+", "-")) else s)
    require(amount is not None, "Invalid signed number")
    return -amount if s.startswith("-") else amount


def parse(views, kind):
    table, other = views
    require(other == table and kind in COLUMNS, "Different public share notice")
    role = layout(table, kind)
    before, after, columns = COLUMNS[kind]
    ends = [{k: integer(table[n][i]) for k, n in role.items()} for i in (before, after)]
    for d in ends:
        require(None not in d.values() and d["issued"] and d["limited"] + d["open"] == d["issued"],
                "Incomplete or inconsistent event endpoints")
    changes = {}
    for k, n in role.items():
        vals = [table[n][i] for i in columns]
        if kind == "second" and k == "issued" and vals == ["\u2014", "\u2014"]:
            continue
        changes[k] = [delta(v) for v in vals]
    totals = [sum(pair) for pair in zip(changes["open"], changes["limited"], strict=True)]
    by_group = {k: sum(v) == ends[1][k]-ends[0][k] for k, v in changes.items()}
    ratios = []
    if kind == "cancellation":
        for i, d in zip((2, 5), ends, strict=True):
            ratios.extend(ratio(table[n][i], d[k], d["issued"]) for k, n in role.items())
    evidence = dict(dates=list(QUARTERS[kind][:2]) if kind in QUARTERS else None,
                    legs=by_group, total_given="issued" in changes,
                    total_checked=totals == changes.get("issued", totals) and sum(totals) == ends[1]["issued"]-ends[0]["issued"],
                    ratios=ratios)
    evidence["consistent"] = bool(all(by_group.values()) and evidence["total_checked"]
                                  and all(r == "agrees" for r in ratios))
    return evidence, ends, changes


def read(base, p, doc, target, loc, roots, source):
    data, receipt = local(base, p, source, roots)
    number = Path(p).stem
    entry = resolve(p, roots)
    require(target["form"] != "full" and loc["events"]["movement"] and loc["clean"] and loc["title"] == pin(target)
            and receipt == loc["text"] and pin(loc) == doc["observations"] and entry
            and entry[1] == doc["source"] == loc["file"] == source[0], "Changed date, position or publication")
    pp = sorted({n for a, b in loc["events"]["movement"] for n in range(a, b+1)})
    grids = {n: tables(base, entry[0], doc, n) for n in pp}
    record = dict(code=target["code"], day=target["day"], index=pin(loc),
                  pages={str(i): [len(a), len(a[0]) if a else 0, a == b] for i, (a, b) in grids.items()})
    if number not in TARGETS:
        return record, None
    code, day, n, kind = TARGETS[number]
    require((target["code"], target["day"]) == (code, day) and n in pp and not target["same_day"], "Wrong event key")
    for engine in ENGINES:
        pages = data["pages"][engine]
        page = norm(pages[n-1])
        require(re.search(r"(?<![0-9])" + code + r"(?![0-9])", norm(pages[0]))
                and ("\u5355\u4f4d:\u80a1" in page or kind == "planned"), "Missing issuer or share units")
        all_text = norm("".join(pages))
        if kind in QUARTERS:
            require("\u8f6c\u80a1\u7ed3\u679c" in all_text and "\u7ed3\u679c\u66a8\u80a1\u4efd\u53d8\u52a8" in all_text and "\u622a\u81f3" in page
                    and QUARTERS[kind][1] < day, "Missing retrospective event context")
        if kind in ("third", "planned"):
            require("2020\u5e747\u67087\u65e5" in page and "\u6ce8\u9500" in page, "Unmatched cancellation date")
        if kind == "planned":
            require("\u9884\u8ba1" in all_text and "\u5c1a\u9700" in all_text, "Missing contingent terms")
    checks, ends, changes = parse(grids[n], kind)
    record.update(page=n, kind=kind, printed=checks, observations=pin(grids[n]), quantities=pin([number, ends, changes]))
    return record, (ends, changes)


def review(base):
    ledgers = assignments(base, HOST)
    locs = load(base / ROOT / "locations", LOCATION[HOST])["records"]
    docs = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    rules = load(base / ROOT / "borders", EVIDENCE)["records"]
    roots, records, values = stores(base), {}, {}
    for p, pos in sorted(locs.items()):
        target = docs[p]
        if not pos["events"]["movement"] or target["form"] == "full":
            continue
        number = Path(p).stem
        require(number not in records, "Repeated event")
        records[number], raw = read(base, p, rules[p], target, pos, roots, ledgers[p])
        if raw:
            values[number] = raw
    require(len(records) == 25 and values.keys() == TARGETS.keys(), "Different movement inventory")
    return dict(host=HOST, positions=EVIDENCE, publications=PUBLICATIONS, records=records, **SAFETY), values


def stats(packet):
    found = [r["printed"] for r in packet["records"].values() if "printed" in r]
    return dict(inventory=len(packet["records"]), identified=len(found), dated=sum(bool(r["dates"]) for r in found),
                consistent=sum(r["consistent"] for r in found), ratios=Counter(t for r in found for t in r["ratios"]))


def report(base=DEFAULT.parent, *, save=False):
    data, _ = review(base)
    require(pin(data) == RESULT, "Different action checks")
    if save:
        persist(base / ROOT / "actions", data)
    return dict(proof=RESULT, counts=stats(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
