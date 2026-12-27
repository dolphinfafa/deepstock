"""Account for the two paired extensions and previously archived copies before any PDF request."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_paired_share_titles import classify, missing, observation, resolve, selected, stores
from scripts.cn_preceding_share_inventory import SCOPE, scan
from scripts.cn_preceding_share_windows import (
    ALL, DEFAULT, QUEUE, ROOT, SAFETY, SEEN, collect, load, persist, pin, require,
)

PUBLICATIONS = "60dcb6e2a7b7e589bf427e9bd3aa7ce0e569ae8c253bffe80e4cae8de40069a0"
PLAN = "824b3eb9d886ba4246330ced25c1c2a8f78174c122be0159c730178231e45fb3"
REQUESTS = "63e4dc30e1c9132731426ceec8dbefa8e441a207cf953d921254ea14a2b7c34d"


def screen(publications):
    entries, other = {}, {}
    for p, item in sorted(publications.items()):
        c, path, day = item[0], item[1], item[6]
        lo, stop, cut = SCOPE[c]
        require(path == p and lo <= day < stop < cut, "Different preceding dates")
        row = selected(item, cut)
        if row:
            require(not row["same_day"], "Unverified preceding date")
            entries[p] = row
        else:
            other[p] = dict(issuer=c, day=day, status=item[-1], title=pin(item[2]), tags=classify(item[2]))
    require(len({Path(k).name.lower() for k in entries}) == len(entries), "Duplicate public filename")
    return entries, other


def held(base, docs):
    roots = [r for r in stores(base) if r != base / ROOT / "additional"]
    return {p: observation(*v) for p in sorted(docs) if (v := resolve(p, roots))}


def manifest(base):
    retained = load(base / ROOT / "directories", ALL)
    require(retained == collect(base) and retained["inputs"][1] == QUEUE, "Earlier windows changed")
    chosen, omitted = screen(retained["records"])
    return dict(host="quantitative", source=ALL, count=len(retained["records"]), documents=chosen,
                retained=held(base, chosen), excluded=pin(omitted),
                statuses=Counter(v["status"] for v in omitted.values()), **SAFETY)


def dispatch(base):
    verified = load(base / ROOT / "inventory", SEEN["server"])
    require(verified == scan(base, "server"), "Changed original directory")
    title = load(base / ROOT / "titles", PUBLICATIONS)
    queue = load(base / ROOT / "requests", QUEUE)
    keys = {code: org for code, org, _, _ in queue["assignments"]}
    selected = title["documents"]
    require(title["source"] == ALL and title["host"] == "quantitative"
            and all(v["organization"] == keys[v["code"]] for v in selected.values()), "Different public issuer")
    original = held(base, selected)
    requests = missing(selected, title["retained"], original)
    return dict(host="server", source=PUBLICATIONS, retained=original, schedule=pin(requests),
                total=len(requests), kb=sum(v["kb"] for v in requests.values()), **SAFETY)


def support(docs):
    return dict(count=len(docs), periods=Counter(r["form"] or "other" for r in docs.values()),
                by_issuer=Counter(r["code"] for r in docs.values()),
                categories=Counter(k for r in docs.values() for k in r["kind"]),
                kb=sum(r["kb"] for r in docs.values()), maximum=max((r["kb"] for r in docs.values()), default=0))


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
    require(pin(packet) == proof, "Changed preceding directory or holdings")
    if save:
        persist(base / ROOT / folder, packet)
    return dict(host=host, proof=proof, retained=len(packet["retained"]), counts=stats, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["quantitative", "server"])
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
