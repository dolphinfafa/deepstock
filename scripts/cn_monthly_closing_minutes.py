"""Reopen minute volume on the 46 frozen Shanghai auction dates. Offline CLI only."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import time

import httpx

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_activity import STAMPS
from scripts.cn_monthly_minute_source import (
    BASE, CLOCK, INDEX, REVISION, SAFETY, STORE, _command_lock, catalog, extract, pin, record_path, require,
    retrieve, selection, summary, verify,
)


ROOT = BASE / "cn-monthly-closing-minutes-20261228"
DATES = "117f1594623a1acff185ec732c4dd3e9e00124ceb0ac31c287032917a3404d24"
FILES = "2d5a74968dda51bef662d754cb53676f96fbe18b8fab084b78075cda67a1589d"
PREVIOUS = "8a8ef21cbe8d3c069e529bf594e7ec6656b0e7cd184e7d387a8a0d8334a2a238"
ENTRIES = (
    ("20200221", "600608.SH"), ("20200221", "600609.SH"), ("20200318", "600301.SH"),
    ("20200318", "600302.SH"), ("20201023", "600079.SH"), ("20201023", "600080.SH"),
    ("20200318", "603005.SH"), ("20200318", "603006.SH"), ("20201023", "600238.SH"),
    ("20201023", "600239.SH"), ("20201023", "600377.SH"), ("20201023", "600378.SH"),
    ("20201023", "600592.SH"), ("20201023", "600593.SH"), ("20201023", "600653.SH"),
    ("20201023", "600654.SH"), ("20201023", "600713.SH"), ("20201023", "600714.SH"),
    ("20201023", "600874.SH"), ("20201023", "600876.SH"), ("20201023", "600898.SH"),
    ("20201023", "600900.SH"), ("20201023", "600929.SH"), ("20201023", "600933.SH"),
    ("20201023", "601002.SH"), ("20201023", "601003.SH"), ("20201023", "601126.SH"),
    ("20201023", "601127.SH"), ("20201023", "601518.SH"), ("20201023", "601519.SH"),
    ("20201023", "601801.SH"), ("20201023", "601808.SH"), ("20201023", "603188.SH"),
    ("20201023", "603189.SH"), ("20201023", "603268.SH"), ("20201023", "603269.SH"),
    ("20201023", "603365.SH"), ("20201023", "603366.SH"), ("20201023", "603416.SH"),
    ("20201023", "603421.SH"), ("20201023", "603602.SH"), ("20201023", "603603.SH"),
    ("20201023", "603813.SH"), ("20201023", "603815.SH"), ("20201023", "603838.SH"),
    ("20201023", "603839.SH"),
)
REUSED = {"600608.SH", "600609.SH", "600301.SH"}
PROOFS = {1: "0656e3ac2d83b83a694746f0dbdc40ad0d204662fd91df120ebbdfe079d108cc", 2: "e2d1e0b702b27d024a283d1003867b40eed3d12cdbed59dff20e2a26f7b2e5a1"}


def inventory(root, stage):
    require(type(stage) is int and stage in (1, 2) and pin(ENTRIES) == DATES, "Changed closing selection")
    source = root.parent / STORE.name
    index, _ = catalog(source)
    prior = selection(source)[1]
    rows = {s: index[record_path(s)] for _, s in ENTRIES}
    require(pin(rows) == FILES and len(rows) == 46 and rows.keys() & prior.keys() == REUSED
            and sum(v["size"] for v in rows.values()) == 428133925 and max(v["size"] for v in rows.values()) == 13095048
            and all(rows[s] == prior[s] for s in REUSED), "Unexpected Shanghai archive selection")
    picked = ENTRIES[:6] if stage == 1 else ENTRIES
    jobs = [(d, s, rows[s]) for d, s in picked]
    require(sum(r["size"] for _, s, r in jobs if s not in REUSED) == (34453481 if stage == 1 else 398637571),
            "Changed file size budget")
    return jobs


def quantity(s, d, v):
    require(type(v) is int and v >= 0, "Missing or negative activity")
    return pin([s, d, v])


def closing(symbol, day, values):
    result = summary(symbol, day, values)
    evidence = dict(day=day, source=pin(result), rows=result["rows"], grid=result["grid"])
    if result["grid"] != "complete":
        return evidence
    table = dict(values)
    require(tuple(table) == CLOCK and len(values) == 241, "Different minute intervals")

    def mark(lo, hi):
        return quantity(symbol, day, sum(v for t, v in values if lo <= t <= hi))

    labels = [int(k[:2])*60+int(k[2:]) for k in STAMPS]
    intervals = {s: mark(t-4 if i else 570, t) for i, (s, t) in enumerate(zip(STAMPS, labels, strict=True))}
    require(len(intervals) == 48 and sum(sum(v for k, v in values if (t-4 if i else 570) <= k <= t)
            for i, t in enumerate(labels)) == sum(table.values()), "Five-minute group overlap")
    return dict(evidence, opening=table[570] > 0, open_only=mark(570, 570), five=intervals,
                without_auction=mark(571, 575), positive=[t for t in range(895, 901) if table[t] > 0],
                prefix=[mark(570, t) for t in range(895, 901)], suffix=[mark(t, 900) for t in range(896, 901)],
                single=[mark(t, t) for t in range(896, 901)], total=result["total"])


def inspect(root, stage):
    evidence = []
    for day, symbol, row in inventory(root, stage):
        source = root.parent / STORE.name if symbol in REUSED else root
        raw, ref = verify(source, row)
        result, = extract(raw, symbol, [day], compute=closing)
        evidence.append(dict(symbol=symbol, existing=symbol in REUSED, receipt=ref, file=pin(row), **result))
    return dict(host="quantitative", stage=stage, inputs=[PREVIOUS, DATES, FILES, INDEX, REVISION],
                records=evidence, **SAFETY)


def capture(root, stage, *, approval):
    require(os.name == "nt" and root == ROOT and approval == (stage, FILES, DATES), "Wrong archive destination")
    jobs = inventory(root, stage)
    with _command_lock(root, "closing") as active:
        require(active, "Closing check busy")
        expected = set()
        if stage == 2:
            require(pin(inspect(root, 1)) == PROOFS[1], "Changed closing pilot")
            expected = {pin(row) for d, s, row in jobs[:6] if s not in REUSED}
            jobs = jobs[6:]
        require({p.name for p in (root / "minutes").glob("*")} == expected, "Unexpected earlier request")
        budget = sum(row["size"] for d, s, row in jobs if s not in REUSED)
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=httpx.Timeout(150, connect=20)) as client:
            for i, (day, symbol, row) in enumerate(jobs, 1):
                if symbol in REUSED:
                    raw, _ = verify(root.parent / STORE.name, row)
                else:
                    time.sleep(2.2)
                    raw, _ = retrieve(root, row, budget, client)
                    budget -= row["size"]
                result, = extract(raw, symbol, [day], compute=closing)
                require(result["day"] == day, "Wrong trading date")
                if i <= 6 or i % 10 == 0:
                    print("verified", i, "of", len(jobs), "remaining", budget, flush=True)
        require(budget == 0, "Unexpected remaining bytes")
    return inspect(root, stage)


def counts(doc):
    rows = doc["records"]
    full = [r for r in rows if r["grid"] == "complete"]
    return dict(sessions=len(rows), rows=sum(r["rows"] for r in rows), reused=sum(r["existing"] for r in rows),
                grids=Counter(r["grid"] for r in rows), active=Counter(t for r in full for t in r["positive"]),
                at_open=sum(r["opening"] for r in full))


def report(root=ROOT, *, stage, save=False):
    doc = inspect(root, stage)
    require(pin(doc) == PROOFS[stage], "Different closing activity")
    if save:
        persist(root / "checks", doc)
    return dict(proof=PROOFS[stage], counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--stage", type=int, required=True, choices=(1, 2))
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
