"""Reopen the registered Shanghai gaps against public daily lot displays. Offline CLI."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import time

import httpx

from scripts.cn_monthly_minute_source import CLOCK, RESERVE, _command_lock
from scripts.cn_monthly_priority_lots import digest, parse, read, single
from scripts.cn_monthly_third_feed import LIMIT
from scripts.cn_monthly_volume_resolution import (
    BASE, PROOF as RESOLUTION, ROOT as VOLUME, SAFETY, STORE, extract, load, persist, pin, project,
    require, selection, verify,
)


ROOT = BASE / "cn-monthly-gap-reference-20261228"
KEYS = "bbc8235d47937cbd96bc33032bef5ea57c109573ea93ece326d7991ad326ea61"
LIMITS = (0, 3, 11, 61)
PERCENT = (1, 5, 10, 25, 50)


def selected(root):
    rows = json.loads((root / "development-keys.json").read_bytes())
    require(pin(rows) == KEYS and len(rows) == 61 and len({s for s, d, c in rows}) == 60,
            "Different missing labels or controls")
    return rows


def jobs(rows):
    require(pin(rows) == KEYS, "Changed public sources")
    result, headings = [], set()
    for symbol, day, control in rows:
        code, start = symbol[:6], control or day
        page = f"https://q.stock.sohu.com/cn/{code}/lshq.shtml"
        url = f"https://q.stock.sohu.com/hisHq?code=cn_{code}&start={start}&end={day}&stat=0&order=A&period=d&rt=json"
        pair = []
        if code not in headings:
            pair.append([code, start, day, "label", page])
            headings.add(code)
        pair.append([code, start, day, "daily", url])
        result.append(pair)
    require(sum(map(len, result)) == 121 and len({v[-1] for p in result for v in p}) == 121,
            "Repeated public request")
    return result


def locate(root, job):
    return root / "public" / pin(job)


def capture(root, stage, authorization):
    require(root == ROOT and os.name == "nt" and type(stage) is int and stage in (1, 2, 3),
            "Unexpected historical request")
    data = selected(root)
    work = jobs(data)
    require(authorization == (stage, KEYS, pin(work)) and shutil.disk_usage(root).free >= RESERVE+121*LIMIT,
            "Wrong sample or insufficient reserve")
    dates, _, _, _ = selection(root.parent / STORE.name)
    require(all(d in dates[s] and (c is None or c in dates[s]) for s, d, c in data), "Unregistered control")
    with _command_lock(root, "lot") as active:
        require(active, "Source busy")
        before = {locate(root, v) for group in work[:LIMITS[stage-1]] for v in group}
        require(set((root / "public").glob("*")) == before, "Unexpected previous observation")
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=40) as client:
            for j, group in enumerate(work[:LIMITS[stage]]):
                for v in group:
                    if j < LIMITS[stage-1]:
                        raw, _ = read(root, v, resolve=locate)
                    else:
                        time.sleep(2.2)
                        raw, _ = single(root, v, client, resolve=locate)
                    values = parse(v, raw)
                if j >= LIMITS[stage-1] and (j < 11 or (j+1)%10 == 0 or j == 60):
                    print(j+1, v[0], len(values), flush=True)


REQUESTS = "e43bf35e3bb020bcb43b4a27502fabc208214f944547846cf51b7352478e18f9"
PROOF = "9a7aec472b5198fc7bb24dc0351dd2662ce2ae94b2971c37ea79fb0c750b30dd"


def interval(observed, largest, printed, width):
    require(all(type(x) is int for x in (observed, largest, printed, width)) and printed >= 1
            and 0 < largest <= observed and width in (49, 50), "Invalid public display range")
    low, high = 100*printed-width, 100*printed+width
    direction = "below" if observed < low else "above" if observed > high else "overlap"
    if direction != "below":
        return dict(direction=direction)
    relative = ("above" if low-observed > largest else "within" if high-observed <= largest else "straddles")
    return dict(direction=direction, largest=relative,
                certain=[p for p in PERCENT if 100*(low-observed) > p*low],
                possible=[p for p in PERCENT if 100*(high-observed) > p*high])


def observe(symbol, day, entries, *, printed):
    established = project(symbol, day, entries)
    amount = printed.get(day)
    missing = sorted(set(CLOCK)-{t for t, q in entries})
    values = [v for _, v in entries]
    require(not missing or (missing in ([631], [632]) and
            min(t for t, v in entries if v) == missing[0]+1), "Changed missing-minute location")
    return dict(symbol=symbol, day=day, source=pin(established), missing=missing,
                printed=digest(symbol, day, amount) if amount else None,
                ranges=[interval(sum(values), max(values), amount, width) for width in (49, 50)] if amount else [])


def inspect(root, *, stages=3):
    rows = selected(root)
    tasks = jobs(rows)
    require(pin(tasks) == REQUESTS and type(stages) is int and stages in (1, 2, 3), "Different public history query")
    original = load(root.parent / VOLUME.name / "checks", RESOLUTION)
    expected = {(r["symbol"], v["day"]): v for r in original["records"] for v in r["dates"]}
    source = root.parent / STORE.name
    _, files, _, _ = selection(source)
    labels, seen, result = {}, set(), []
    through = LIMITS[stages]
    for (s, d, c), jobs_for_day in zip(rows[:through], tasks[:through], strict=True):
        for job in jobs_for_day:
            raw, receipt = read(root, job, resolve=locate)
            printed = parse(job, raw)
            if job[3] == "label":
                require(s not in labels, "Repeated heading")
                labels[s] = receipt
        dates = [c, d] if c else [d]
        body, version = verify(source, files[s])
        def selected_day(name, day, entries):
            return observe(name, day, entries, printed=printed)
        values = extract(body, s, dates, compute=selected_day)
        for day, row in zip(dates, values, strict=True):
            item = expected[s, day]
            require(row["source"] == pin(item["primary"]) and bool(row["missing"]) == (day == d) == item["main"]
                    and (s, day) not in seen, "Unpaired date or changed original minute record")
            seen.add((s, day))
            result.append(dict(row, main=day == d, question=d, versions=[labels[s], receipt, version]))
    require(len(result) == {1: 5, 2: 21, 3: 116}[stages] and (stages != 3 or
            {k for k, v in expected.items() if v["primary"] and v["primary"]["grid"] == "partial"} ==
            {(s, d) for s, d, c in rows}), "Different number of days")
    return dict(host="quantitative", inputs=[KEYS, REQUESTS, RESOLUTION], stages=stages, records=result, **SAFETY)


def counts(doc):
    return {name: Counter(v["ranges"][1]["direction"] if v["ranges"] else "unavailable"
                         for v in doc["records"] if v["main"] == main)
            for name, main in (("incomplete", True), ("prior", False))}


def report(root=ROOT, *, save=False):
    doc = inspect(root)
    require(pin(doc) == PROOF, "Changed public comparisons")
    if save:
        persist(root / "checks", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
