"""Reopen the original Windows minutes on 576 dated keys. Preserve the recorded precision."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.cn_monthly_minute_source import PROOFS as ORIGINAL
from scripts.cn_monthly_priority_lots import (
    BASE, SAFETY, STORE, alternate, display, extract, load, persist, pin, require, selection, summary, verify,
)
from scripts.report_cn_monthly_minute_volume import received


ROOT = BASE / "cn-monthly-volume-resolution-20261228"
KEYS = "6c5a93e88e13aa80b94c97b2d03169db2d593e444a2b66ae9a4744acb6a329a6"
PROOF = "ae4ddad63dc38ee37c87bb3916992fb6e793c516a808420b910e8ec2c880bef8"


def selected(root, dates):
    keys = json.loads((root / "development-keys.json").read_bytes())
    require(pin(keys) == KEYS and len(keys) == 576 and sum(k[2] for k in keys) == 307,
            "Different original observations or controls")
    days = defaultdict(dict)
    for s, d, f in keys:
        require(d in dates[s] and d not in days[s] and f in (0, 1), "Invalid original calendar")
        days[s][d] = bool(f)
    require(days.keys() == dates.keys(), "Omitted historical symbol")
    return days


def bucket(s, d, value):
    require(type(value) is int and value > 0, "Expected a whole positive share count")
    return pin([s, d, "10000_shares", value // 10000])


def project(symbol, day, entries, *, other=False):
    profile = (alternate.summary if other else summary)(symbol, day, entries)
    require(profile["grid"] in (("complete",) if other else ("complete", "partial")) and
            all(r[1] is not None and int(r[1]) == r[1] >= 0 for r in entries), "Irregular minutes or volumes")
    positive = [(r[0], int(r[1])) for r in entries if r[1]]
    total = sum(v for t, v in positive)
    quantities = display(symbol, day, total)
    require(quantities["shares"] == profile["total"] and len(positive) == profile["activity"],
            "Inconsistent native volume")
    residual = [t for t, v in positive if v % 100]
    afternoon = [(t, v) for t, v in positive if t >= 780]
    isolated = len(positive) > 1 and len(afternoon) == 1 and afternoon[0][0] == 900
    return dict(source=pin(profile), grid=profile["grid"], bucket=bucket(symbol, day, total),
                odd_labels=len(residual), odd_total=bool(total % 100), only_close=isolated,
                close_odd=bool(afternoon[0][1] % 100) if isolated else None, **quantities)


def paired(symbol, day, entries):
    return project(symbol, day, entries, other=True)


def verify_values(series, dates, original):
    by_day = {v["day"]: v for v in original["observations"]}
    for d, r in zip(dates, series, strict=True):
        require(r["source"] == pin(by_day[d]) and r["shares"] == by_day[d]["total"],
                "Wrong source date, field or amount")


def inspect(root):
    primary = root.parent / STORE.name
    second = root.parent / alternate.ROOT.name
    calendar, files, _, _ = selection(primary)
    windows = selected(root, calendar)
    names, extra, calendars = alternate.ordered(second)
    require(calendar == calendars, "Different source days")
    first = {r["symbol"]: r for r in received(root.parent)["records"]}
    previous = load(second / "checks", alternate.PROOFS[3])
    other = {r["symbol"]: r for r in previous["records"]}
    require(first.keys() == windows.keys() and other.keys() == set(names), "Unexpected observation scope")
    records = []
    for s, subset in windows.items():
        dates = list(subset)
        original, additional = [None]*len(dates), [None]*len(dates)
        if files[s]:
            raw, version = verify(primary, files[s])
            require(version == first[s]["source"] and pin(files[s]) == first[s]["record"], "Primary changed")
            original = extract(raw, s, dates, compute=project)
            verify_values(original, dates, first[s])
        else:
            require(s == "000043.SZ" and first[s]["source"] is None and len(dates) == 2, "Unexpected missing file")
        if s in other:
            raw, version = alternate.reopen(second, extra[s])
            require(version == other[s]["version"] and pin(extra[s]) == other[s]["record"], "Alternate changed")
            additional = alternate.extract(raw, s, dates, compute=paired)
            verify_values(additional, dates, other[s])
        series = [dict(day=d, main=subset[d], primary=a, alternate=b)
                  for d, a, b in zip(dates, original, additional, strict=True)]
        records.append(dict(symbol=s, dates=series))
    packet = dict(host="quantitative", inputs=[KEYS, ORIGINAL[4], alternate.PROOFS[3]], records=records, **SAFETY)
    totals = counts(packet)
    require(totals["primary"]["grids"] == {"complete": 513, "partial": 61} and
            totals["alternate"]["grids"] == {"complete": 110}, "Different minute coverage")
    return packet


def counts(doc):
    dates = [r for v in doc["records"] for r in v["dates"]]
    result = {}
    for kind in ("primary", "alternate"):
        rows = [r[kind] for r in dates if r[kind]]
        result[kind] = dict(grids=Counter(r["grid"] for r in rows), odd_days=sum(r["odd_total"] for r in rows),
                            ties=sum(r["tie"] for r in rows), isolated=sum(r["only_close"] for r in rows),
                            round_minutes=sum(not r["odd_labels"] for r in rows))
    return result


def report(root=ROOT, *, save=False):
    doc = inspect(root)
    require(pin(doc) == PROOF, "Different original source profiles")
    if save:
        persist(root / "checks", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
