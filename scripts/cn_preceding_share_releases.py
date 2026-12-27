"""Verify the earlier paired listing notices, printed balances and distinct classifications."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.cn_paired_action_tables import RESULT, delta, parse
from scripts.cn_paired_table_readings import view
from scripts.cn_paired_distributions import BUCKET, OBSERVED, QTY, one, reference
from scripts.cn_paired_share_grid import coordinate
from scripts.cn_paired_table_readings import (
    CONFIRMED, EVIDENCE, HOST, LOCATION, PUBLICATIONS as ORIGINAL, ROOT as PREVIOUS,
    assignments as prior_ledger, integer, ratio, tables,
)
from scripts.cn_paired_table_rules import borders, cells, centers, mesh
from scripts.cn_preceding_share_readings import (
    DEFAULT, ENGINES, INDEX, PUBLICATIONS, ROOT, SAFETY, assignments, load, local, norm, persist, pin,
    require, resolve, review, stores,
)


TARGETS = {
    "62115627": ("002357", "20130206", "release", "20130218", [1, 2, 3]),
    "62121114": ("002358", "20130207", "release", "20130218", [1, 3]),
    "1205730597": ("601126", "20190111", "holder_list", None, [1]),
    "1206347711": ("601127", "20190612", "release", "20190617", [1, 4]),
    "1206347713": ("601127", "20190612", "opinion", "20190617", [1, 4]),
    "1207543570": ("601127", "20200421", "issuance", None, [1, 11]),
}
WORDING = re.compile(r"\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u6570\u91cf\u4e3a" + QTY + r"\u80a1,\u5360\u516c\u53f8\u80a1\u4efd\u603b\u6570\u7684(\d+(?:\.\d+)?)%")
DETAIL = re.compile(r"\u672c\u6b21\u89e3\u9664\u9650\u552e\u80a1\u4efd\u7684\u6570\u91cf\u4e3a" + QTY + r"\u80a1,\u5360\u516c\u53f8\u80a1\u4efd\u603b\u6570\u7684(\d+(?:\.\d+)?)%")
BALANCE = re.compile(r"\u8f6c\u589e\u540e\u516c\u53f8\u603b\u80a1\u672c\u589e\u81f3" + QTY + r"\u80a1,\u6709\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u4e3a" + QTY + r"\u80a1")
ISSUERS = ("issued", "limited", "open")
PIN = "41f2e7e4b826442503b33b79a914eb5b11aa1c7df51d24b361e734914a362423"


def schedule(texts):
    a, b, c = texts
    require("\u9996\u6b21\u516c\u5f00\u53d1\u884c\u524d\u5df2\u53d1\u884c\u80a1\u4efd" in a and "\u672c\u6b21\u89e3\u9664\u9650\u552e\u7684\u80a1\u4efd\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a2013\u5e742\u670818\u65e5" in a
            and "\u672c\u6b21\u89e3\u9664\u9650\u552e\u80a1\u4efd\u7684\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a2013\u5e742\u670818\u65e5" in c, "Missing schedule or different dates")
    first, last = one(WORDING, a), one(DETAIL, c)
    require(first == last, "Conflicting listing summaries")
    released, proportion = integer(first[0]), first[1]
    total, restricted = [integer(v) for v in one(BALANCE, b)]
    require(0 < released <= restricted < total and ratio(proportion, released, total) == "agrees",
            "Unconfirmed release amount or percentage")
    # Historical quantities and a scenario only. The actual pre-release level must be checked separately.
    prior = dict(issued=total, limited=restricted, open=total-restricted)
    implied = dict(issued=total, limited=restricted-released, open=total-restricted+released)
    return [prior, implied], released


def last_block(bounds, rows):
    """Use only vertical paths whose centers intersect the last rows of the printed table."""
    ys = mesh(bounds)[1][-(rows+1):]
    require(len(ys) == rows+1, "Insufficient ruled rows")
    xs = centers([(x+r)/2 for x, y, r, h in bounds
                  if 0 <= r-x < 2.5 and h-y >= 7 and ys[-1] < (y+h)/2 < ys[0]])
    require(len(xs) in (5, 6, 7), "Unexpected change table width")
    return [xs, ys]


def physical(base, entry, n, rows):
    import pypdfium2 as pdfium

    file, version = entry
    with pdfium.PdfDocument(str(file)) as pdf:
        bounds = borders(pdf, n)
    grid = last_block(bounds, rows)
    pos = coordinate(file, version, n, base / ROOT / "grid")
    forms = [cells(pos[k], grid) for k in ENGINES]
    return forms, pin([version, n, bounds, grid, pos, forms])


def printed(number, forms):
    a, b = forms
    if number == "62121114":
        require(a == b and len(a) == 7 and a[0] == ["\u80a1\u4efd\u7c7b\u522b", "\u53d8\u52a8\u524d(\u80a1)", "\u672c\u6b21\u53d8\u52a8(\u80a1)", "\u53d8\u52a8\u540e(\u80a1)"]
                and [a[k][0] for k in (1, 5, 6)] == ["\u4e00\u3001\u6709\u9650\u552e\u6761\u4ef6A\u80a1\u5408\u8ba1", "\u4e8c\u3001\u65e0\u9650\u552e\u6761\u4ef6A\u80a1\u5408\u8ba1", "\u4e09\u3001\u603b\u80a1\u672c"],
                "Different paired share headings")
        rows, cols = {"limited": 1, "open": 5, "issued": 6}, (1, 2, 3)
    elif number in ("1206347711", "1206347713"):
        require(len(a) == len(b) == 7 and all(x[1:] == y[1:] for x, y in zip(a, b, strict=True))
                and a[0][1:] == ["\u5355\u4f4d:\u80a1", "\u672c\u6b21\u4e0a\u5e02\u524d", "\u53d8\u52a8\u6570", "\u672c\u6b21\u4e0a\u5e02\u540e"]
                and a[3][1] == "\u6709\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1\u4efd\u5408\u8ba1" and a[5][1] == "\u65e0\u9650\u552e\u6761\u4ef6\u7684\u6d41\u901a\u80a1\u4efd\u5408\u8ba1"
                and a[4][1] == "A\u80a1" and a[4][2:] == a[5][2:] and a[6][0] == b[6][0] == "\u80a1\u4efd\u603b\u989d",
                "Unknown or conflicting paired listing layout")
        rows, cols = {"limited": 3, "open": 5, "issued": 6}, (2, 3, 4)
    else:
        require(number == "1207543570" and len(a) == len(b) == 5 and a[1:] == b[1:]
                and all("".join(z[0][1:3]) == "\u672c\u6b21\u53d1\u884c\u524d" and "".join(z[0][4:]) == "\u672c\u6b21\u53d1\u884c\u540e"
                        and z[0][3] == "\u672c\u6b21\u53d8\u52a8" for z in forms)
                and a[1] == ["\u80a1\u4efd\u7c7b\u522b", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b", "\u80a1\u4efd\u603b\u6570(\u80a1)", "\u80a1\u4efd\u6570\u91cf(\u80a1)", "\u6bd4\u4f8b"]
                and [a[k][0] for k in (2, 3, 4)] == ["\u65e0\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u80a1\u4efd", "\u6709\u9650\u552e\u6761\u4ef6\u6d41\u901a\u80a1\u80a1\u4efd", "\u80a1\u4efd\u603b\u6570"],
                "Different issue headings")
        rows, cols = {"limited": 3, "open": 2, "issued": 4}, (1, 3, 4)
    start, middle, end = cols
    first, last = [{k: integer(a[n][q]) for k, n in rows.items()} for q in (start, end)]
    for row in (first, last):
        require(None not in row.values() and row["issued"] > 0 and row["issued"] == row["limited"] + row["open"],
                "Unconfirmed class roll-up")
    changes = {}
    for k, n in rows.items():
        cell = a[n][middle]
        if number == "1207543570" and k == "open" and cell in ("-", "\u2014"):
            require(first[k] == last[k], "Missing issue movement")
            continue
        changes[k] = delta(cell)
        require(changes[k] == last[k]-first[k], "Change differs from endpoints")
    if number == "1207543570":
        require(changes["issued"] == changes["limited"] > 0 and
                all(ratio(a[n][q], state[k], state["issued"]) == "agrees"
                    for state, q in ((first, 2), (last, 5)) for k, n in rows.items()), "Unverified issue share ratios")
        return [first, last], changes["issued"]
    require(changes["issued"] == 0 and changes["open"] == -changes["limited"] > 0,
            "Movement not solely a release")
    return [first, last], changes["open"]


def read(base, path, data, entry):
    number = Path(path).stem
    code, day, role, effective, selected = TARGETS[number]
    pages = [[norm(data["pages"][engine][i-1]) for i in selected] for engine in ENGINES]
    code_match = all(re.search(r"(?<!\d)" + code + r"(?!\d)", group[0]) for group in pages)
    record = dict(code=code, day=day, role=role, announced=effective, printed_code=code_match,
                  pages=selected, agreement=pages[0] == pages[1], stamp=pin(pages))
    if number == "62115627":
        require(code_match and record["agreement"], "Changed release announcement")
        return record, schedule(pages[0])
    if role == "holder_list":
        require(code_match and record["agreement"] and "\u524d\u5341\u540d\u65e0\u9650\u552e\u6761\u4ef6\u80a1\u4e1c" in pages[0][0]
                and "2019\u5e741\u67083\u65e5" in pages[0][0] and "\u4e0a\u5e02\u6d41\u901a" not in pages[0][0],
                "Unconfirmed shareholder list")
        return record, None
    if number == "62121114":
        require(code_match and all("\u672c\u6b21\u9650\u552e\u80a1\u4e0a\u5e02\u6d41\u901a\u65e5\u671f\u4e3a2013\u5e742\u670818\u65e5" in r[0]
                                   and "\u5c06\u4e8e2013\u5e742\u670818\u65e5\u4e0a\u5e02\u6d41\u901a" in r[1] for r in pages), "Unconfirmed control date")
    if number in ("1206347711", "1206347713"):
        require(all("2019\u5e746\u670817\u65e5" in r[0] and "\u9650\u552e\u80a1\u4e0a\u5e02" in r[0]
                    and ("\u6838\u67e5\u610f\u89c1" in r[0]) == (role == "opinion") for r in pages),
                "Wrong listing or opinion context")
    if role == "issuance":
        require(all("\u4e0a\u5e02\u516c\u544a\u4e66" in r[0] and "\u53d1\u884c\u80a1\u4efd" in r[0] for r in pages), "Unconfirmed issue context")
    forms, record["grid"] = physical(base, entry, selected[-1], 5 if role == "issuance" else 7)
    return record, printed(number, forms)


def gather(base):
    ledger = assignments(base, True)
    evidence = load(base / ROOT / "readings-index", INDEX["first"])["records"]
    titles = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    records, values, roots = {}, {}, stores(base)
    for p, source in sorted(ledger.items()):
        number = Path(p).stem
        data, key = local(base, p, source, roots)
        require((titles[p]["code"], titles[p]["day"]) == TARGETS[number][:2]
                and evidence[p] == dict(text=key, source=source[0], **review(data)), "Different earlier release file")
        record, raw = read(base, p, data, resolve(p, roots))
        records[number] = record
        if raw:
            values[number] = raw
    require(records.keys() == TARGETS.keys(), "Different listing candidates")
    return records, values


def sibling(base, key):
    docs = load(base / PREVIOUS / "titles", ORIGINAL)["documents"]
    path, = [p for p in docs if Path(p).stem == key]
    return path, docs[path]


def crosscheck(base, values):
    roots = stores(base)
    earlier = load(base / PREVIOUS / "distribution", OBSERVED)
    reports = load(base / PREVIOUS / "endpoints", CONFIRMED)["records"]
    rules = load(base / PREVIOUS / "borders", EVIDENCE)["records"]
    locations = load(base / PREVIOUS / "locations", LOCATION[HOST])["records"]
    first = prior_ledger(base, HOST)
    matches = {}
    for original, notice in (("62355706", "62115627"), ("62407428", "62121114")):
        path, target = sibling(base, original)
        observed, raw = view(base, path, rules[path], target, locations[path], roots, first[path])
        code = target["code"]
        require(observed == reports[path] and raw and observed["table"]["closing"]["consistent"]
                and target["period"] == "20121231" and code == TARGETS[notice][0], "Changed year-end evidence")
        before, after = values[notice][0]
        claim = reference(code, "20130715", "current_base", after["issued"])
        matches[code] = dict(closing=[k for k in ISSUERS if raw[1][k] == before[k]],
                             observed={k: stamp(notice, "previous_" + k, raw[1][k]) for k in ISSUERS},
                             cash=earlier["claims"][code]["current_base"] == claim,
                             flagged=not target["standard"], complete=observed["evidence"])
    path, target = sibling(base, "1207991735")
    details = load(base / PREVIOUS / "actions", RESULT)["records"]["1207991735"]
    doc = rules[path]
    file, sha = resolve(path, roots)
    require(target["code"] == "601127" and sha == doc["source"], "Unbound second-quarter control")
    forms = tables(base, file, doc, 2)
    facts, endpoints, movement = parse(forms, "second")
    require(facts == details["printed"] and pin(forms) == details["observations"], "Different quarterly data")
    issue, qty = values["1207543570"]
    matches["601127"] = dict(opinion=values["1206347711"] == values["1206347713"],
                              before=[k for k in ISSUERS if issue[0][k] == endpoints[0][k]],
                              changes=qty == movement["limited"][0] and movement["open"][0] == 0,
                              after=[k for k in ("limited", "open")
                                     if issue[1][k]+movement[k][1] == endpoints[1][k]])
    return matches


def stamp(number, field, quantity):
    require(number in TARGETS and type(quantity) is int and quantity >= 0 and
            field in ("transfer", *[v + "_" + k for v in ("before", "after", "previous") for k in ISSUERS]),
            "Unknown public class or number")
    domain = [PUBLICATIONS, number, TARGETS[number][0], field]
    return [pin([*domain, "exact", quantity]), pin([*domain, BUCKET, quantity//BUCKET])]


def claims(number, raw):
    amounts, transfer = raw
    result = {"transfer": stamp(number, "transfer", transfer)}
    for label, row in zip(("before", "after"), amounts, strict=True):
        require(row["limited"] + row["open"] == row["issued"], "Inconsistent class claim")
        for k in ISSUERS:
            field = label + "_" + k
            result[field] = stamp(number, field, row[k])
    return result


def summary(base):
    records, values = gather(base)
    require(all(r["printed_code"] or r["role"] == "opinion" for r in records.values()),
            "Incomplete earlier issuer code")
    matches = crosscheck(base, values)
    require(matches["601127"]["opinion"], "Conflicting independent listing opinion")
    amounts = {key: claims(key, value) for key, value in values.items()}
    return dict(host=HOST, sources=[PUBLICATIONS, INDEX["first"], CONFIRMED, OBSERVED, RESULT],
                records=records, claims=amounts, comparisons=matches, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    packet = summary(base)
    require(pin(packet) == PIN, "Changed release quantities or statement comparison")
    if save:
        persist(base / ROOT / "releases", packet)
    return dict(proof=PIN, notices=len(packet["records"]), quantities=len(packet["claims"]),
                checks={c: {k: v for k, v in fields.items() if k != "observed"}
                        for c, fields in packet["comparisons"].items()}, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
