"""Verify only the three remaining headings and eleven public half-year responses."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import time

import httpx

from scripts.cn_monthly_third_feed import (
    DEFAULT, LIMIT, PROOFS as INITIAL, SAFETY, _command_lock, inspect as original, jobs as first, parse,
    persist, pin, read, require, single,
)


ROOT = "cn-monthly-series-20261228"
YEARS = {"002357": (2013,), "002358": (2013,), "002563": (2014, 2015), "002564": (2014, 2015)}
LIMITS = {1: 2, 2: 6, 3: 14}
QUEUES = {
    1: "408e29949c0562cce5b23deff6ab187c3945fc93e39dbdae7980511e935c8dfe",
    2: "d0a48d38612f91b25cc79c10cb786024cd8451bc206d476f1d76e17a242e463f",
    3: "58ce11ba157e90395b1a86b4dc69598985184d4f3587ada8192f1a290ea3fc70",
}
PROOFS = {
    1: "82c9c0d61cb0810c9f48a744e0a92a89b60528649fdb70cbc8e9dd4a0a1b1ac0",
    2: "a85aef72f1d809df2a3f5e74f915c1421ac90babb566211214dbdf97eb28180c",
    3: "6a68dea5e8f83ebe9f5427d0d5a5fa35ea3b597adbbfb3f17c105690bfbcc67d",
}


def jobs(stage):
    require(type(stage) is int and stage in LIMITS, "Invalid historical stage")
    entries = []
    for code, years in YEARS.items():
        if code != "002564":
            entries.append([code, str(years[0])+"0101", str(years[0])+"0630", "label",
                            f"https://q.stock.sohu.com/cn/{code}/lshq.shtml"])
        for year in years:
            for a, b in (("0101", "0630"), ("0701", "1231")):
                start, end = str(year)+a, str(year)+b
                if (code, start) == ("002564", "20140101"):
                    continue
                url = f"https://q.stock.sohu.com/hisHq?code=cn_{code}&start={start}&end={end}&stat=0&order=A&period=d&rt=json"
                entries.append([code, start, end, "daily", url])
    urls = {row[-1] for row in entries}
    require(len(entries) == len(urls) == LIMITS[3] and urls.isdisjoint(row[-1] for row in first(3)),
            "Duplicate or overlapping history request")
    return entries[:LIMITS[stage]]


def folder(root, job):
    require(job in jobs(3), "Unregistered public series")
    return root / "source" / "-".join(job[:4])


def verify_first(base):
    packet = original(base, 3)
    require(pin(packet) == INITIAL[3] and len(packet["records"]["002564"]) == 94, "Different first half-year")
    return packet


def archive(base, stage, *, authorization):
    root = base / ROOT
    tasks = jobs(stage)
    require(QUEUES[stage] == pin(tasks) and authorization == (stage, pin(tasks), LIMIT), "Wrong public queue")
    previous = LIMITS.get(stage-1, 0)
    with _command_lock(root, "capture") as owned:
        require(owned, "Series already running")
        verify_first(base)
        if previous:
            require(pin(inspect(base, stage-1)) == PROOFS[stage-1], "Different earlier series")
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=25) as client:
            for job in tasks[previous:]:
                time.sleep(1.25)
                raw, _ = single(root, job, client, resolve=folder)
                parse(raw, job)
    return inspect(base, stage)


def chunk(job, receipt, heading, records):
    code, start, end, kind, _ = job
    require(kind == "daily" and heading and receipt and records and all(start <= d <= end for d in records),
            "Missing header, wrong response or bad date range")
    return dict(host="quantitative", source=receipt, heading=heading, code=code, start=start, end=end,
                records=records, **SAFETY)


def inspect(base, stage, *, save=False):
    earlier = verify_first(base)
    tasks = jobs(stage)
    require(pin(tasks) == QUEUES[stage], "Unexpected history scope")
    pages, refs, data = {"002564": earlier["sources"]["002564/label"]}, [], []
    for job in tasks:
        code, start, end, kind, _ = job
        raw, ref = read(base / ROOT, job, resolve=folder)
        rows = parse(raw, job)
        refs.append(ref)
        if kind == "label":
            require(code not in pages, "Repeated heading")
            pages[code] = ref
            continue
        record = chunk(job, ref, pages[code], rows)
        proof = pin(record)
        if save:
            require(persist(base / ROOT / "halves", record) == proof, "Altered date check")
        data.append(dict(code=code, start=start, end=end, proof=proof, positive=len(rows),
                         measured=sum(r["rate"] is not None for r in rows.values()),
                         zero=sum(r["printed_zero"] for r in rows.values())))
    require(len(set(refs)) == len(tasks) and len(data) == {1: 1, 2: 4, 3: 11}[stage], "Wrong series count")
    return dict(host="quantitative", stage=stage, original=INITIAL[3], queue=QUEUES[stage], records=data,
                sources=refs, **SAFETY)


def counts(packet):
    groups = Counter()
    for r in packet["records"]:
        groups[r["code"]] += r["positive"]
    return dict(fresh=len(packet["sources"]), groups=groups, **{key: sum(r[key] for r in packet["records"])
                for key in ("positive", "measured", "zero")})


def report(base=DEFAULT.parent, *, stage, save=False):
    data = inspect(base, stage)
    require(pin(data) == PROOFS[stage], "Changed third series")
    if save:
        require(inspect(base, stage, save=True) == data and persist(base / ROOT / "checks", data) == PROOFS[stage],
                "Changed half-year receipts")
    return dict(proof=PROOFS[stage], counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stage", type=int, choices=(1, 2, 3), required=True)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
