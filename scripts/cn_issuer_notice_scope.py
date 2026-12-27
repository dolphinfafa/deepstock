"""Bound earlier issuer evidence using publication titles and dates only."""
from __future__ import annotations

import argparse
from datetime import date, timedelta
import json
from pathlib import Path
import re

from scripts.cn_issuer_notice_windows import PLAN, QUERIES, ROOT
from scripts.report_cn_issuer_notice_directory import OUTPUT, scan
from scripts.report_cn_other_readings import DEFAULT, SAFETY, load, persist, pin, require, resolve, stores

NAMES = re.compile("\u540d\u79f0|\u7b80\u79f0|\u66f4\u540d|\u5de5\u5546|\u8425\u4e1a\u6267\u7167|\u6ce8\u518c\u767b\u8bb0|\u6ce8\u518c\u53d8\u66f4")
SELECTION = "3e07e0cbd18a947a96f9fcaf1cf250ec0b9955a4270a996c4036f2d5f22fb618"
REQUESTS = "bf28516e5d05add0e2700fe4a19c123e10914c0a107aa3885542f89660495d94"
PATHS = "787c06b91e80d728d05bcb39aa8d889a9e5ac6562a84afaada4cd0d4b74c8457"
SERVER = "4edcf5e51cba09bd6538a4dd53bbc03a8afc6da17c2066ab919fd1cb97518fdb"
QUANT = "f12fe97863c2c1e9cb54376860d075d6fadb8093b66f99bc8e618eda266e5539"
DATES = [
    ["002288", "20130416"],
    ["000059", "20140424"],
    ["000928", "20141031"],
    ["600175", "20141031"],
    ["000611", "20150429"],
    ["000687", "20160430"],
    ["002247", "20161029"],
    ["002670", "20170424"],
    ["000972", "20170429"],
    ["002670", "20171017"],
    ["002496", "20171023"],
    ["002670", "20180420"],
    ["002247", "20181030"],
    ["002335", "20190427"],
    ["002765", "20201031"],
]


def candidates(records, dates):
    marked = sorted(p for p, r in records.items() if NAMES.search(r[2]))
    targets = set(marked)
    daily = []
    for code, day in dates:
        first = (date.fromisoformat(day) - timedelta(days=31)).strftime("%Y%m%d")
        ordinary = {p: r[6] for p, r in records.items() if r[0] == code and first <= r[6] < day
                    and p not in marked and "\u516c\u544a" in r[2] and r[7] == "dated" and 0 < r[4] <= 1024}
        last = max(ordinary.values(), default=None)
        chosen = sorted(p for p in ordinary if ordinary[p] == last)
        targets.update(chosen)
        daily.append([code, day, last, chosen])
    return marked, daily, sorted(targets)


def held(base, paths):
    roots = [p for p in stores(base) if p.name != ROOT]
    return {p: r[1] for p in paths if (r := resolve(p, roots))}


def scope(base):
    root = base / ROOT
    prior = load(root / "inventory", OUTPUT)
    queries = json.loads((root / "queries.json").read_bytes())
    require(prior == scan(root, queries) and pin(queries) == QUERIES and prior["source"] == PLAN
            and len(prior["records"]) == 368 and all(r[7] == "dated" for r in prior["records"].values()),
            "Changed issuer windows")
    # Both hosts use the same lexicographic path order.
    paths = sorted(p for row in prior["groups"] for p in row[4])
    require(pin(paths) == PATHS, "Different notice register")
    local = held(base, paths)
    require(len(local) == 3 and pin(local) == QUANT, "Quantitative archive changed")
    names, latest, chosen = candidates(prior["records"], DATES)
    files = {}
    for p in chosen:
        code, path, title, _, kb, organization, day, state = prior["records"][p]
        require(path == p and state == "dated" and day == path[10:20].replace("-", "") and kb > 0,
                "Invalid public notice")
        files[p] = dict(code=code, organization=organization, day=day, kb=kb, title=pin(title),
                        name_change=p in names)
    return dict(host="quantitative", scope=OUTPUT, plan=PLAN, paths=paths, local=local, names=names,
                subjects=latest, files=files, **SAFETY)


def check(base, packet):
    require(packet["scope"] == OUTPUT and packet["plan"] == PLAN and pin(packet["paths"]) == PATHS
            and packet["host"] == "quantitative" and pin(packet["local"]) == QUANT,
            "Unverified quantitative inventory")
    plan = load(base / ROOT / "plan", PLAN)
    focus = plan["subjects"]
    expected = sorted([[r["code"], r["day"]] for r in focus.values()])
    require(expected == sorted(DATES) == sorted(row[:2] for row in packet["subjects"]), "Changed subjects")
    seen = held(base, packet["paths"])
    require(pin(seen) == SERVER and len(seen) == 8, "Development archive changed")
    for p, v in packet["files"].items():
        require(any([v["code"], v["organization"]] == item[:2] and item[2] <= v["day"] <= item[3]
                    for item in plan["queries"]), "Unregistered publication")
    available = seen.keys() | packet["local"].keys()
    return {p: v for p, v in packet["files"].items() if p not in available}


def report(host, base=DEFAULT, *, save=False):
    root = base / ROOT
    if host == "quantitative":
        packet = scope(base)
        require(pin(packet) == SELECTION, "Changed quantitative scope")
        files = packet["files"]
        if save:
            persist(root / "scope", packet)
    else:
        require(host == "server", "Wrong original archive")
        packet = load(root / "scope", SELECTION)
        files = check(base, packet)
    require(pin(files) == REQUESTS, "Changed original issuer selection")
    return dict(proof=pin(packet), host=host, selected=pin(files), size=sum(v["kb"] for v in files.values()),
                notices=len(files), changes=len(packet["names"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
