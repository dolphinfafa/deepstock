"""Verify retained full reports for the remaining advanced additions, without referencing supplier amounts."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_covers import identify
from scripts.cn_prior_annual_fields import signed
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS, cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_layouts import CORRECTED
from scripts.report_cn_advanced_physical import DOCS, LOCKS
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_dated_repairs import load, persist, pin, require
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_native_exceptions import DOCUMENTS, PROOF as MANUAL, assemble
from scripts.report_cn_original_supplement import certify, summaries
from scripts.report_cn_sign_readings import inspect, stores

AREA = "cn-advance-remainder-20261228"
PINS = {
    "server": "4818997e2fb5e345ddeed29b147907f092df687b3e5f09cd6e4c6b183d77ae77",
    "quantitative": "9800a6f25f20f1c20b4338e5a78b607778f40d4a6b0cfe894bd535f10b16f1db",
}
ASSIGNMENT = {
    "server": ("60629011 61702112 62172257 63208865 63928132 1200342143 1202084069 1202613125 1202785297 "
               "1203091253 1203801365 1204494685 1204791975 1206105894 1206108680 1206166047 1206166064 "
               "1206166713 1206166716 1206659991 1207008687 1207039336 1207039422").split(),
    "quantitative": ("58569747 61669318 63165999 1202785752 1202791822 1202794028 1203358486 1204085937 "
                     "1205536977 1205555894 1205561936 1206121271 1206176482 1207020522 1207610020 "
                     "1207645071 1207693408 1208327155 1208625057").split(),
}
MISSING = {"60629011", "1206659991", "1207039422", "1202785752",
           "1205561936", "1206176482", "1207610020", "1207693408"}
VERIFIED = {
    "server": "3185fa392a123000e8b6273d28ba7b0eff3e87630f5277ee30c9de046c9a08ab",
    "quantitative": "24ea61fdf52174cbe5dca74fc08a415c2995ea636524a174ca32ec9bf5bfc71a",
}
VIEWS = ("pdfium", "pypdf")


def fixed(base, host):
    source = "server" if host == "server" else "additional"
    ref, ledger = CORRECTED[source]
    packet = open_register(base / DOCS / "readings", ref)
    require(packet["host"] == host and packet["versions"] == VERSIONS and pin(packet["ledger"]) == ledger,
            "Changed advance file host or receipt set")
    files = {k: [r["code"], r["period"], k[10:20].replace("-", ""), r["source"]]
             for k, r in packet["records"].items() if Path(k).stem in ASSIGNMENT[host]}
    require(pin(files) == PINS[host] and len(files) == len(ASSIGNMENT[host])
            and all(v[1] < v[2] < "20201130" and packet["ledger"][k][0] == v[3] for k, v in files.items()),
            "Wrong development publication set")
    return files, packet["records"]


def page_group(pages):
    """Check the printed cumulative column, then both ownership sums. Preserve duplicated headings."""
    cover = norm(pages[0])
    summary = pages[2].splitlines()
    head = norm(pages[23])
    lines = pages[24].splitlines()
    heading = "\u5408\u5e76\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868"
    require(len(pages) == 31 and "\u5c71\u4e1c\u9ad8\u901f\u8def\u6865\u96c6\u56e2\u80a1\u4efd\u6709\u9650\u516c\u53f82016\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a" in cover
            and "\u672c\u62a5\u544a\u671f\u672c\u62a5\u544a\u671f\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b\u6bd4\u4e0a\u5e74\u540c\u671f\u589e\u51cf" in norm("".join(summary[11:17]))
            and norm("".join(summary[18:20])) == "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6(\u5143)"
            and head.count(heading) in (2, 4) and head.count("\u5229\u6da6\u8868") == head.count(heading)
            and head.count("\u5355\u4f4d:\u5143\u9879\u76ee\u672c\u671f\u53d1\u751f\u989d\u4e0a\u671f\u53d1\u751f\u989d") == 1
            and head.rfind(heading) < head.index("\u5355\u4f4d:\u5143") and "\u6bcd\u516c\u53f8\u5e74\u521d\u5230\u62a5\u544a\u671f\u672b\u5229\u6da6\u8868" not in head,
            "Changed cover, interval, ownership caption or consolidated heading")
    data = summary[20].split()
    values = signed(summary[20])
    require(len(data) == 4 and len(values) == 2 and all(re.fullmatch(r"-?\d+\.\d{2}%", data[i]) for i in (1, 3))
            and all(signed(data[j]) == [values[j//2]] for j in (0, 2)), "Not a quarter and cumulative pair")
    labels = ("\u4e94\u3001\u51c0\u5229\u6da6", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6", "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca")
    rows = [[j for j, text in enumerate(lines) if norm(text).startswith(label)] for label in labels]
    require(all(len(ids) == 1 for ids in rows) and [idx[0] for idx in rows] == list(range(rows[0][0], rows[0][0]+3)),
            "Ambiguous or disconnected profit allocation")
    total, parent, minority = [signed(lines[index]) for index, in rows]
    require(len(total) == len(parent) == len(minority) == 2 and values[1] == parent[0]
            and all(t == a+b for t, a, b in zip(total, parent, minority, strict=True)),
            "Wrong cumulative column or unbalanced allocation")
    return dict(cells=[[amount(x) for x in r] for r in [values, total, parent, minority]],
                repeats=head.count(heading), lines=[r[0]+1 for r in rows], pages=[3, 24, 25])


def highway(data):
    require(data["source"] == "d15241c806762cbac5fd4eb60e431503c8b788b4b074292bd4c5788eaf03df8a",
            "Unapproved layout exception")
    views = [page_group(data["pages"][k]) for k in VIEWS]
    require(views[0]["cells"] == views[1]["cells"] and [v["repeats"] for v in views] == [2, 4],
            "Different allocation or heading counts")
    return dict(readers=views, amount=views[0]["cells"][2][0])


def additional(base, directory, roots, path, data, proof, name, end):
    """Never use a searched-for amount to decide among layouts or issuers."""
    with TemporaryDirectory(dir=directory) as tmp:
        report = inspect(data, proof, name, end, path, roots, Path(tmp))
    views = [summaries(data["pages"][engine], name, end) for engine in VIEWS]
    step, value, pages = certify(views, None)
    routes = {}
    if value:
        require(step == 1 and pages, "Coarse or unmatched summary")
        routes["summary"] = [value, pages]
    table = report["table"]
    require(table["status"] != "different", "Disputed printed allocation")
    for method, row in table["tables"].items():
        require(not row["issuer"] or row["issuer"] == report["name"], "Conflicting preparer")
        require(row["mode"] != "cover", "Unverified reporting interval")
        routes["table/" + method] = [row["printed"][0], [row["page"]]]
    extra = None
    if Path(path).stem == "1202785752":
        extra = highway(data)
        routes["cumulative"] = [extra["amount"], [3, 25]]
    if Path(path).stem == "60629011":
        raw = assemble(base)
        require(pin(raw) == MANUAL and raw == load(base / DOCUMENTS / "native-exceptions", MANUAL),
                "Manual exceptions did not reproduce")
        old = raw["items"][path]
        require([old[k] for k in ("code", "period", "source", "reason")] ==
                [name, end, data["source"], "single"], "Changed reviewed annual")
        routes["previous_manual"] = [old["digest"], [6, 111]]
        extra = dict(evidence=pin(old), source=MANUAL)
    values = {r[0] for r in routes.values()}
    require(len(values) == 1, "No unique supplemental reading")
    return dict(routes=routes, proof=pin(report), summaries=pin(views), value=next(iter(values)), special=extra)


def previous_file(cache, version):
    folders = ("advanced", "witnesses56", "leads55", "remaining60")
    return next((cache / n for n in folders if (cache / n / (version+".json.gz")).is_file()), cache/"remaining60")


def verify_readings(base, host):
    files, original = fixed(base, host)
    root = base.parent / "takeover-20261224" / "filing-readers30"
    roots = stores(base)
    records = {}
    for path, (name, fiscal, stamp, digest) in sorted(files.items()):
        source = original[path]
        file, check = resolve(path, roots)
        require(check == digest and source["complete"], "Wrong original or incomplete pages")
        data, proof = cached(file, check, previous_file(root, check))
        require(proof == source["proof"] and not any(data["issues"].values())
                and all(len(data["pages"][k]) == source["pages"] for k in VIEWS), "Different full report")
        covers = {k: identify(data["pages"][k], name, fiscal) for k in VIEWS}
        require(all(covers[k] == source[k]["identity"] for k in VIEWS), "Different original identity evidence")
        other = additional(base, root, roots, path, data, proof, name, fiscal) if Path(path).stem in MISSING else None
        records[path] = dict(source=digest, text=proof, code=name, period=fiscal, day=stamp,
                             covers=covers, pages=source["pages"], supplemental=other)
    return dict(host=host, assignment=PINS[host], versions=VERSIONS, records=records, **LOCKS)


def report(base, host, *, save=False):
    packet = verify_readings(base, host)
    require(pin(packet) == VERIFIED[host], "Changed fixed reading")
    if save:
        persist(base / AREA / "original", packet)
    rows = list(packet["records"].values())
    fields = [v["supplemental"] for v in rows if v["supplemental"]]
    return dict(proof=pin(packet), host=host, reports=len(rows), pages=sum(r["pages"] for r in rows),
                additional=len(fields), routes=Counter(k for r in fields for k in r["routes"]), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=list(PINS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
