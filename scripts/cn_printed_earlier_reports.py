"""Inventory complete earlier periods for the four contextual identity cases using held reports only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_primary_intervals import collect, covered, options, permitted
from scripts.report_cn_interval_covers import (
    DEFAULT, SAFETY, digest, extract, load, observation, persist, pin, reading, require, resolve, stores, validate,
)
from scripts.report_cn_printed_evidence import LOCATION, PRINTED, REVIEW


NEW = "cn-printed-earlier-20261228"
REMAINDER = "50b53e509528cb8ab6da608d0033f73e01c06c265f0ea914dae8dd84823b637a"
KNOWN = "7eb3caab94ef9dc725c7eb08dc93ad8d7d033fffe397152f3b12396d7d5f005b"
PAGES = "819cdc21af7efe12f05dc1aaa6c51393b862e257ef552987e880a3778c127ffd"
CHECKS = {"quantitative": "b28660430fc3381024363195b4fad7fc3bfab828bdf284d5e6fc3526c5c8d96a",
          "server": "b1e21281132ee1aac0f61eb428d4255965b0848e6e5830834695bf494f7f32ce"}
PATHS = {
    "20120830/61505330": ("000536", "gssz0000536", "20120630", "summary", 833),
    "20120830/61505333": ("000536", "gssz0000536", "20120630", "full", 2570),
    "20130315/62214990": ("000536", "gssz0000536", "20121231", "summary", 211),
    "20130315/62214991": ("000536", "gssz0000536", "20121231", "full", 2500),
    "20130731/62885478": ("000536", "gssz0000536", "20130630", "summary", 186),
    "20160429/1202264240": ("000066", "gssz0000066", "20151231", "summary", 253),
    "20160429/1202264246": ("000066", "gssz0000066", "20151231", "full", 3351),
    "20160430/1202280163": ("000066", "gssz0000066", "20160331", "body", 375),
    "20160430/1202280165": ("000066", "gssz0000066", "20160331", "full", 627),
    "20160831/1202655775": ("000066", "gssz0000066", "20160630", "summary", 205),
    "20160831/1202655779": ("000066", "gssz0000066", "20160630", "full", 825),
    "20161029/1202801299": ("000511", "gssz0000511", "20160930", "body", 282),
    "20161029/1202801301": ("000511", "gssz0000511", "20160930", "full", 268),
    "20161031/1202801454": ("000066", "gssz0000066", "20160930", "body", 393),
    "20161031/1202801456": ("000066", "gssz0000066", "20160930", "full", 325),
    "20170429/1203424287": ("000066", "gssz0000066", "20161231", "full", 1068),
    "20170429/1203424291": ("000066", "gssz0000066", "20170331", "body", 397),
    "20170624/1203644508": ("000511", "gssz0000511", "20161231", "full", 1064),
    "20170624/1203644534": ("000511", "gssz0000511", "20170331", "body", 264),
    "20171031/1204097909": ("000511", "gssz0000511", "20170930", "full", 268),
    "20171031/1204097912": ("000511", "gssz0000511", "20170930", "body", 287),
    "20180420/1204669444": ("002450", "9900013433", "20180331", "body", 291),
    "20180420/1204669462": ("002450", "9900013433", "20171231", "summary", 318),
    "20180817/1205298767": ("002450", "9900013433", "20180630", "summary", 207),
    "20181023/1205522220": ("002450", "9900013433", "20180930", "body", 322),
}


def counterparts():
    missing = {}
    for key, (code, org, period, role, kb) in PATHS.items():
        day, stem = key.split("/")
        path = f"finalpage/{day[:4]}-{day[4:6]}-{day[6:]}/{stem}.PDF"
        missing[path] = dict(code=code, organization=org, day=day, period=period, path=path, kb=kb, role=role)
    require(pin(missing) == REMAINDER and len(missing) == 25, "Different earlier documents")
    return missing


def history(base):
    before = load(base / LOCATION / "printed", PRINTED)
    after = load(base / LOCATION / "review", REVIEW)
    active = {p: before["selected"][p] for p, d in before["decisions"].items() if d["verdict"] == "needs_earlier"}
    pending = [r for r in after["pending"] if set(r["pending"]) <= active.keys()]
    require(len(active) == 4 and len(pending) == 20 and all(x["status"] == "unmarked" for x in active.values()),
            "Wrong prior comparison group")
    original = collect(base, active)
    records, receipts, spans, gaps, partial = original
    files, groups = {}, {}
    for p, item in active.items():
        periods = options(item, records[item["code"]].values(), covered(item, gaps), covered(item, partial))
        for group in periods.values():
            if permitted(group):
                for v in group["items"]:
                    require(files.setdefault(v["path"], v) == v, "Ambiguous earlier document")
        groups[p] = periods
    roots = stores(base)
    held = {p: r[1] for p in sorted(files) if (r := resolve(p, roots))}
    require({p: v for p, v in files.items() if p not in held} == counterparts(), "Changed server files")
    return dict(source=REVIEW, printed=PRINTED, inventory=pin(list(original)), pages=len(receipts), spans=len(spans),
                gaps=gaps, partial=partial, subjects=active, cases=pending, groups=groups, files=files, held=held,
                **SAFETY)


def available(base):
    queue = counterparts()
    roots = [d for d in stores(base) if d.name != NEW]
    held = {p: pair[1] for p in sorted(queue) if (pair := resolve(p, roots))}
    require(pin(held) == KNOWN and len(held) == 10, "Changed quantitative originals")
    return held


def inspect(base, host):
    if host == "quantitative":
        held = available(base)
        files = counterparts()
    else:
        require(host == "server", "Unexpected archive")
        result = history(base)
        require(pin(result) == PAGES, "Different prior directory coverage")
        files, held = result["files"], result["held"]
    roots = [d for d in stores(base) if d.name != NEW]
    covers, ledger = {}, {}
    for p, proof in sorted(held.items()):
        file, sha = resolve(p, roots)
        require(sha == proof, "Different earlier original")
        ledger[p] = observation(file, sha)
        covers[p] = reading(extract(file, limit=10), files[p])
        require(digest(file) == sha and covers[p]["valid"] == validate(covers[p], files[p]), "Changed report")
    return dict(host=host, source=PRINTED, residual=REMAINDER, ledger=ledger, covers=covers,
                files={p: files[p] for p in held}, **SAFETY)


def report(host, base=DEFAULT, *, save=False):
    data = inspect(base, host)
    require(pin(data) == CHECKS[host], "Changed prior originals or coverage")
    if save:
        persist(base / LOCATION / "earlier-reads", data)
        if host == "server":
            persist(base / LOCATION / "earlier-plan", history(base))
    return dict(proof=pin(data), host=host, checked=len(data["ledger"]),
                direct=sum(d["valid"] for d in data["covers"].values()),
                statuses=Counter(d["status"] for d in data["covers"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=["server", "quantitative"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
