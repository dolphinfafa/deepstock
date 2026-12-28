"""Select all annual and share notices for the fixed issuer, preserving the earlier dates."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.cn_control_disclosure_inventory import CODE, files, server
from scripts.cn_control_disclosure_windows import (
    ALL, DEFAULT, LOCAL, ORIGINAL, ROOT, SAFETY, collect, load, persist, pin, require,
)
from scripts.cn_paired_share_titles import SECURITY, classify, missing, norm, selected
from scripts.cn_preceding_share_titles import support


PUBLICATIONS = "24963450ff0b8564fe350c1e597d302dce91ee02e410f1820024a3b8f731e3c0"
PLAN = "1eabfbc7a575534bb9e340ebebd93c79accc23442f1693200230977fe293f292"
REQUESTS = "91a1d5f9d56e2e5012d15e4e390f4c2fba0f2b8d783be286282d83eba4e0cf0d"
TERMS = {"locked": "\u9501\u5b9a|\u53ef\u4ea4\u6613|\u975e\u4ea4\u6613\u8fc7\u6237|\u4e1a\u7ee9\u8865\u507f",
         "officer": "\u9ad8\u7ba1|\u8463\u76d1\u9ad8|\u8463\u4e8b.{0,6}\u6301\u80a1|\u6301\u80a1\u53d8\u52a8|\u8f9e\u804c|\u79bb\u4efb",
         "holder": "\u51cf\u6301|\u6743\u76ca\u53d8\u52a8|\u5927\u5b97\u4ea4\u6613",
         "trading": "\u590d\u724c\u516c\u544a|\u505c\u724c\u516c\u544a|\u5ef6\u671f\u590d\u724c"}


def detail(item):
    code, path, text, ms, size, org, day, state = item
    require(code == CODE and "20130101" <= day <= "20151231", "Unexpected issuer or announcement year")
    if state != "dated":
        require(state == "metadata" and path.lower().endswith(".js"), "Unverified announcement date")
        return None
    extras = [k for k, regex in TERMS.items() if re.search(regex, norm(text))]
    row = selected(item, "20151231")
    if not row and extras:
        require(SECURITY.fullmatch(path) and path[10:20].replace("-", "") == day and type(size) is int
                and 0 < size <= 60 * 1024, "Wrong path or size")
        row = dict(code=code, organization=org, kb=size, day=day, same_day=day == "20151231",
                   label=pin(text), **classify(text))
    if row:
        row["supplement"] = extras
        return row
    return None


def manifest(base):
    retained = load(base / ROOT / "directories", ALL)
    require(retained == collect(base) and retained["inputs"] == [ORIGINAL, LOCAL], "Earlier windows changed")
    chosen, excluded = {}, {}
    for path, value in sorted(retained["records"].items()):
        require(path == value[1], "Unexpected relative path")
        if row := detail(value):
            chosen[path] = row
        else:
            excluded[path] = [value[-1], pin(value)]
    require(len({Path(p).name.lower() for p in chosen}) == len(chosen)
            and len(chosen)+len(excluded) == 434, "Repeated filename or lost entry")
    return dict(host="quantitative", source=ALL, count=len(retained["records"]), documents=chosen,
                retained=files(base, chosen), excluded=pin(excluded),
                statuses=Counter(v[0] for v in excluded.values()), **SAFETY)


def dispatch(base):
    previous = load(base / ROOT / "inventory", ORIGINAL)
    require(previous == server(base), "Changed original directory")
    title = load(base / ROOT / "titles", PUBLICATIONS)
    docs = title["documents"]
    require(title["source"] == ALL and title["host"] == "quantitative" and previous["anchors"].keys() <= docs.keys()
            and all(v["organization"] == previous["queue"][0][1] and v["code"] == CODE for v in docs.values()),
            "Different issuer or missing earlier anchors")
    original = files(base, docs)
    requests = missing(docs, title["retained"], original)
    return dict(host="server", source=PUBLICATIONS, retained=original, schedule=pin(requests),
                total=len(requests), kb=sum(v["kb"] for v in requests.values()), **SAFETY)


def report(host, *, base=DEFAULT.parent, save=False):
    if host == "quantitative":
        packet = manifest(base)
        proof, folder = PUBLICATIONS, "titles"
        stats = support(packet["documents"])
    else:
        packet = dispatch(base)
        proof, folder = PLAN, "assignment"
        require(host == "server" and packet["schedule"] == REQUESTS, "Unverified assignment")
        stats = dict(files=packet["total"], kb=packet["kb"])
    require(pin(packet) == proof, "Changed control directory or holdings")
    if save:
        persist(base / ROOT / folder, packet)
    return dict(host=host, proof=proof, retained=len(packet["retained"]), counts=stats, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["quantitative", "server"])
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
