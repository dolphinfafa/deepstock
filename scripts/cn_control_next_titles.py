"""Repeat the frozen disclosure screen on six specific later windows."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

from scripts.cn_control_disclosure_titles import TERMS
from scripts.cn_control_next_inventory import IDENTITIES, SCOPE, scan
from scripts.cn_control_next_windows import (
    ALL, DEFAULT, LOCAL, ORIGINAL, ROOT, SAFETY, collect, load, persist, pin, require,
)
from scripts.cn_paired_share_titles import SECURITY, classify, missing, norm, observation, resolve, selected, stores
from scripts.cn_preceding_share_titles import support


PUBLICATIONS = "c214fa701dd9d40088fbab423486a59322ef59e37105dbdf60aa04bc547938cc"
PLAN = "bd1b9e20037dde013727aa9a49cc3a96f27c947089aae32e19fc7aa0ab90445b"
REQUESTS = "6cf613f13d0fab075a71bbd377f6e399d885c42bd5da75212107fa64d7398d61"


def files(base, previous):
    roots = [s for s in stores(base) if s != base / ROOT / "additional"]
    return {p: observation(*entry) for p in sorted(previous) if (entry := resolve(p, roots))}


def detail(item, *, scope=SCOPE):
    code, path, text, ms, size, org, day, state = item
    ends = [z for c, a, z in scope if code == c and a <= day <= z]
    require(len(ends) == 1 and state == "dated", "Unexpected issuer or announcement day")
    end, = ends
    extras = [k for k, regex in TERMS.items() if re.search(regex, norm(text))]
    row = selected(item, end)
    if not row and extras:
        require(SECURITY.fullmatch(path) and path[10:20].replace("-", "") == day and type(size) is int
                and 0 < size <= 60 * 1024, "Wrong path or size")
        row = dict(code=code, organization=org, kb=size, day=day, same_day=day == end,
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
            and len(chosen)+len(excluded) == 274, "Repeated filename or lost entry")
    require(len(chosen) == 58, "Different selected count")
    return dict(host="quantitative", source=ALL, count=len(retained["records"]), documents=chosen,
                retained=files(base, chosen), excluded=pin(excluded),
                statuses=Counter(v[0] for v in excluded.values()), **SAFETY)


def dispatch(base):
    previous = load(base / ROOT / "inventory", ORIGINAL)
    require(previous == scan(base, "server"), "Changed original directory")
    title = load(base / ROOT / "titles", PUBLICATIONS)
    docs = title["documents"]
    require(title["source"] == ALL and title["host"] == "quantitative" and previous["anchors"].keys() <= docs.keys()
            and all(pin(v["organization"]) == IDENTITIES.get(v["code"]) for v in docs.values()),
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
