"""Identify periodic and capital notices and compare available copies on the two archive hosts."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from scripts.capture_cn_advanced_documents import observation
from scripts.cn_paired_share_inventory import INVENTORY, inspect
from scripts.cn_paired_share_windows import (
    ALL, DEFAULT, ROOT, SAFETY, collect, load, persist, pin, require, title,
)
from scripts.cn_public_reports import resolve
from scripts.report_cn_interim_comparisons import SECURITY, norm
from scripts.report_cn_sign_readings import stores


PUBLICATIONS = "c3636487df70f686f1b4a2a77dc4a5c25f902fd8c84afd1126bdf21f3076d861"
PLAN = "077d0460b85102dbcfd87c426758589c0b4ed71d28a2468b042cabba0476e7de"
REQUESTS = "5ee621468f430e57338ca76164c69ccb0deddfbb7663b2de31613df353a09d7d"
TYPES = {
    "release": r"\u4e0a\u5e02\u6d41\u901a|\u6d41\u901a\u4e0a\u5e02|\u4e0a\u5e02\u65e5\u671f|\u4e0a\u5e02\u516c\u544a|\u80a1\u4efd\u4e0a\u5e02|\u9650\u552e|\u89e3\u9664.{0,4}\u9650\u5236|\u89e3\u9501|\u89e3\u7981|\u6d41\u901a\u80a1|\u975e\u6d41\u901a",
    "credit": r"\u8f6c\u80a1|\u8f6c\u503a|\u8f6c\u6362\u516c\u53f8\u503a|\u8f6c\u6210\u666e\u901a\u80a1",
    "allocation": r"\u6743\u76ca\u5206\u6d3e|\u5229\u6da6\u5206\u914d\u5b9e\u65bd|\u5206\u914d\u5b9e\u65bd|\u5206\u7ea2\u6d3e\u606f|\u6d3e\u606f\u5b9e\u65bd|\u80a1\u606f\u5206\u914d|\u7ea2\u80a1|\u9001\u80a1|\u8f6c\u589e|\u9664\u6743|\u914d\u552e|\u914d\u80a1|\u589e\u53d1|\u5206\u6d3e\u5b9e\u65bd|\u80a1\u6743\u767b\u8bb0",
    "option": r"\u9650\u5236\u6027\u80a1\u7968|\u6fc0\u52b1|\u884c\u6743|\u671f\u6743|\u80a1\u6743\u5206\u7f6e|\u80a1\u6539",
    "count": r"\u80a1\u672c|\u80a1\u6570|\u603b\u80a1|\u80a1\u4efd.{0,6}(\u53d8\u52a8|\u7ed3\u6784|\u767b\u8bb0|\u8f6c\u6362|\u6570\u91cf|\u62c6\u7ec6|\u62c6\u5206|\u5408\u5e76)|\u80a1\u6743\u5206\u5e03|\u767b\u8bb0\u5b8c\u6210|\u80a1\u6743\u7ed3\u6784|\u8d44\u672c\u53d8\u52a8|\u6ce8\u518c\u8d44\u672c|\u5de5\u5546\u53d8\u66f4|\u5b8c\u6210\u5de5\u5546|\u80a1\u4e1c\u540d\u518c|\u80a1\u6743\u53d8\u52a8",
    "purchase": r"\u56de\u8d2d|\u6ce8\u9500|\u7f29\u80a1|\u51cf\u8d44",
    "issue": r"\u53d1\u884c.{0,10}(\u80a1\u4efd|\u80a1\u7968|A\u80a1|H\u80a1|\u4f18\u5148\u80a1|\u666e\u901a\u80a1|\u65b0\u80a1|\u53ef\u8f6c)|\u5b9a\u5411\u589e|\u975e\u516c\u5f00\u53d1\u884c|\u6362\u80a1|\u80a1\u4efd\u53d1\u884c|\u65b0\u589e\u80a1\u4efd|\u62db\u80a1|\u4f18\u5148\u80a1|\u8f6c\u6362\u4e3a\u666e\u901a\u80a1",
    "cross": r"\u5883\u5916\u4e0a\u5e02|H\u80a1|B\u80a1|\u5883\u5916\u80a1\u4efd",
}
CAVEATS = {
    "proposed": r"\u8ba1\u5212|\u9884\u6848|\u8349\u6848|\u610f\u5411|\u62df|\u7b79\u5212|\u7533\u8bf7|\u8bae\u6848|\u52a8\u8bae|\u65b9\u6848",
    "changed": r"\u8865\u5145|\u4fee\u8ba2|\u66f4\u6b63|\u53d8\u66f4|\u4fee\u6b63|\u66f4\u65b0|\u8c03\u6574|\u6f84\u6e05|\u5dee\u9519",
    "stopped": r"\u7ec8\u6b62|\u64a4\u56de|\u64a4\u9500|\u53d6\u6d88|\u6682\u7f13|\u4e2d\u6b62|\u5ef6\u671f|\u5ef6\u8fdf|\u5931\u6548",
    "commentary": r"\u610f\u89c1|\u6838\u67e5|\u62a5\u544a\u4e66|\u627f\u8bfa|\u6cd5\u5f8b|\u5ba1\u8ba1|\u56de\u590d|\u8bf4\u660e|\u58f0\u660e",
    "other_scope": r"\u91cd\u7ec4|\u516c\u53f8\u503a|\u80a1\u4e1c\u5927\u4f1a|\u914d\u552e|\u5408\u5e76|\u53d1\u884c|\u589e\u6301|\u51cf\u6301|\u6743\u76ca\u53d8\u52a8|\u8f6c\u8ba9|\u8d28\u62bc|\u590d\u724c|\u505c\u724c|\u5b58\u6258\u51ed\u8bc1",
}


def classify(raw):
    clean = norm(raw)
    try:
        period, form, standard = title(clean)
    except ValueError:
        period, form, standard = None, None, False
    kind = [k for k, expression in TYPES.items() if re.search(expression, clean)]
    warnings = [k for k, expression in CAVEATS.items() if re.search(expression, clean)]
    return dict(period=period, form=form, standard=standard, kind=kind, cautions=warnings)


def selected(record, end):
    code, path, text, ms, size, org, day, state = record
    detail = classify(text)
    if state != "dated" or not (detail["form"] or detail["kind"]):
        return None
    require(SECURITY.fullmatch(path) and path[10:20].replace("-", "") == day <= end
            and type(size) is int and 0 < size <= 60 * 1024, "Invalid public directory record")
    require(not detail["period"] or detail["period"] < day, "Report not subsequent to stated period")
    return dict(code=code, organization=org, kb=size, day=day, same_day=day == end, label=pin(text), **detail)


def local_files(base, selected):
    roots = [r for r in stores(base) if r != base / ROOT / "additional"]
    result = {}
    for path in sorted(selected):
        if present := resolve(path, roots):
            result[path] = observation(*present)
    return result


def manifest(base):
    packet = load(base / ROOT / "directories", ALL)
    require(packet == collect(base), "Different dated directories")
    cuts = {r[0]: r[3] for r in packet["windows"]}
    records = packet["records"]
    files = {p: item for p, r in records.items() if (item := selected(r, cuts[r[0]]))}
    require(len(files) == len({p.split("/")[-1].lower() for p in files})
            and cuts.keys() == {i["code"] for i in files.values()
                               if i["form"] == "full" and i["standard"] and not i["same_day"]},
            "Filename collision or missing prior report")
    rest = {p: classify(v[2]) for p, v in records.items() if p not in files}
    return dict(host="quantitative", source=ALL, count=len(records), documents=files,
                retained=local_files(base, files), excluded=pin(rest),
                warnings=Counter(k for t in rest.values() for k in t["cautions"]), **SAFETY)


def earlier(info, files):
    latest = defaultdict(set)
    for doc in files.values():
        target = info[doc["code"]]
        require(target["begin"] <= doc["day"] <= target["end"]
                and doc["same_day"] == (doc["day"] == target["end"]), "Different issuer search window")
        if doc["form"] == "full" and doc["standard"] and not doc["same_day"]:
            latest[doc["code"]].add(doc["day"])
    require(set(latest) == set(info) and all(v["last"] in latest[c] for c, v in info.items()),
            "Missing earlier full periodic report")
    return {c: [v["last"], max(latest[c])] for c, v in info.items() if max(latest[c]) != v["last"]}


def missing(files, earlier, server):
    require(earlier.keys() <= files.keys() and server.keys() <= files.keys()
            and all(earlier[p][::2] == server[p][::2] for p in earlier.keys() & server.keys()),
            "Unrecognized file or competing copy")
    return {p: v for p, v in files.items() if p not in earlier and p not in server}


def dispatch(base):
    index = load(base / ROOT / "inventory", INVENTORY)
    require(index == inspect(base), "Different fixed issuer population")
    docs = load(base / ROOT / "titles", PUBLICATIONS)
    files = docs["documents"]
    require(docs["source"] == ALL and docs["host"] == "quantitative" and
            all(v["organization"] == index["known"].get(v["code"], v["organization"]) for v in files.values()),
            "Different public issuer key")
    conflicts = earlier(index["records"], files)
    # The standard H1 report was public, but the income snapshot carries a later revision date.
    # Preserve both clocks and keep company figures outside the selection proof.
    require(conflicts == {"600593": ["20200425", "20200828"]} and index["records"]["600593"]["side"] == "peer",
            "Unreviewed discrepancy between issuer and daily source dates")
    old = local_files(base, files)
    requests = missing(files, docs["retained"], old)
    return dict(host="server", source=PUBLICATIONS, retained=old, schedule=pin(requests),
                total=len(requests), kb=sum(v["kb"] for v in requests.values()), **SAFETY)


def report(host, base=DEFAULT.parent, *, save=False):
    local = host == "quantitative"
    require(local or host == "server", "Unexpected location")
    packet = manifest(base) if local else dispatch(base)
    require(pin(packet) == (PUBLICATIONS if local else PLAN)
            and (local or packet["schedule"] == REQUESTS), "Changed local holding list")
    if save:
        persist(base / ROOT / ("titles" if local else "dispatch"), packet)
    return dict(proof=pin(packet), existing=len(packet["retained"]),
                total=len(packet["documents"]) if local else packet["total"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["quantitative", "server"])
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
