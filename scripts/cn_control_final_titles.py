"""Apply the original announcement classification to the one remaining 002563 interval."""
from __future__ import annotations

import argparse
from pathlib import Path
import json

from scripts.cn_control_final_period import (
    CODE, DEFAULT, END, IDENTITIES, PRIOR, PROOF as ALL, PROOFS, ROOT, SAFETY, START, collect, load, persist, pin,
    require, scan,
)
from scripts.cn_control_next_titles import detail, missing, observation, resolve, stores, support


TITLES = "8ce928689381ead4e48ce79d63c9e7d405ae4bc4ada714c365b2cba07c135324"
PLAN = "96dfd1d5523a4091a3f4d1404da7ba027255e6f39304dbdebcf7bf67fcedc867"
REQUESTS = "a3298c89282e0c0a2e80406ebe0c54859232c756e0810f969e668f5b3ccb61d8"


def existing(base, names):
    roots = [s for s in stores(base) if s != base / ROOT / "additional"]
    return {p: observation(*entry) for p in sorted(names) if (entry := resolve(p, roots))}


def manifest(base):
    data = load(base / ROOT / "directories", ALL)
    require(data == collect(base) and len(data["records"]) == 95, "Different original publications")
    chosen, excluded = {}, []
    for p, doc in sorted(data["records"].items()):
        require(p == doc[1] and doc[0] == CODE and doc[-1] == "dated", "Different date or historical identity")
        row = detail(doc, scope=[(CODE, START, END)])
        if row:
            chosen[p] = row
        else:
            excluded.append(pin(doc))
    require(len({Path(p).name.lower() for p in chosen}) == len(chosen), "Duplicate filename")
    return dict(host="quantitative", source=ALL, documents=chosen, excluded=excluded,
                retained=existing(base, chosen), **SAFETY)


def dispatch(base):
    source = load(base / PRIOR / "inventory", PROOFS["server"])
    require(source == scan(base, "server"), "Different original server archives")
    titles = load(base / ROOT / "titles", TITLES)
    docs = titles["documents"]
    require(titles["source"] == ALL and titles["host"] == "quantitative" and len(docs)+len(titles["excluded"]) == 95
            and all(v["code"] == CODE and pin(v["organization"]) == IDENTITIES[CODE]
                    and START <= v["day"] <= END for v in docs.values()), "Earlier selection or issuer changed")
    retained = existing(base, docs)
    todo = missing(docs, titles["retained"], retained)
    return dict(host="server", source=TITLES, retained=retained, schedule=pin(todo), total=len(todo),
                kb=sum(v["kb"] for v in todo.values()), **SAFETY)


def report(host, *, base=DEFAULT.parent, save=False):
    if host == "quantitative":
        data = manifest(base)
        expected, folder, stats = TITLES, "titles", support(data["documents"])
    else:
        data = dispatch(base)
        require(host == "server" and data["schedule"] == REQUESTS, "Different missing list")
        expected, folder, stats = PLAN, "assignment", dict(files=data["total"], kb=data["kb"])
    require(pin(data) == expected, "Changed historical selection")
    if save:
        persist(base / ROOT / folder, data)
    return dict(proof=expected, retained=len(data["retained"]), counts=stats, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["quantitative", "server"])
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
