"""Check public whole-lot display and existing minute records on the fixed priority dates. Offline CLI."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
from pathlib import Path
import time

import httpx

from scripts import cn_monthly_minute_alternate as alternate
from scripts.cn_monthly_minute_source import BASE, SAFETY, STORE, _command_lock, extract, pin, require, selection, summary, verify
from scripts.cn_monthly_volume_exception import lot
from scripts.cn_monthly_third_feed import headings, read, single
from scripts.report_cn_daily_conflicts import volume_only
from scripts.report_cn_dated_repairs import load, persist


ROOT = BASE / "cn-monthly-priority-lots-20261228"
KEYS = "8eb83a4fafd152f74433be8be88124284faaccf42cfbe079d36bbf3756abef92"
PRIOR = "a2c4deed8ce79e84f5876810333ba4e218cce878f14d4e63ed860a1898fc834e"
DATES = [
    ["000043.SZ", "20120131", "20120130"],
    ["600252.SH", "20120131", None],
    ["600345.SH", "20120301", "20120229"],
    ["000885.SZ", "20120531", "20120530"],
    ["600381.SH", "20120629", "20120628"],
    ["002266.SZ", "20130731", "20130730"],
]
ORDER = [2, 3, 1, 4, 5, 0]


def jobs():
    require(pin(DATES) == KEYS and ORDER == [2, 3, 1, 4, 5, 0], "Wrong dated priority selection")
    requests = []
    for i in ORDER:
        symbol, day, prior = DATES[i]
        code, first = symbol[:6], prior or day
        page = f"https://q.stock.sohu.com/cn/{code}/lshq.shtml"
        data = f"https://q.stock.sohu.com/hisHq?code=cn_{code}&start={first}&end={day}&stat=0&order=A&period=d&rt=json"
        requests.append([[code, first, day, "label", page], [code, first, day, "daily", data]])
    return requests


def locate(root, job):
    require(job in [r for pair in jobs() for r in pair], "Outside public history sample")
    return root / "raw" / pin(job)


def parse(job, raw):
    code, start, end, kind, _ = job
    if kind == "label":
        headings(raw.decode("gb18030"), code)
        return None
    data = json.loads(raw.decode("gb18030"))
    if data == []:
        return {}
    return volume_only(data, code, sorted({start, end}))


def capture(root, *, stage, authorization):
    require(type(stage) is int and stage in (1, 2, 3) and root == ROOT and os.name == "nt"
            and authorization == (KEYS, stage, pin(jobs())), "Unexpected public observation scope")
    under, through = {1: (0, 2), 2: (2, 5), 3: (5, 6)}[stage]
    with _command_lock(root, "print") as busy:
        require(busy, "Public lot source busy")
        before = {locate(root, job) for pair in jobs()[:under] for job in pair}
        require(set((root / "raw").glob("*")) == before, "Unexpected previous attempt")
        with httpx.Client(trust_env=False, follow_redirects=False, timeout=45) as client:
            for i, pair in enumerate(jobs()[:through]):
                for job in pair:
                    if i < under:
                        raw, _ = read(root, job, resolve=locate)
                    else:
                        time.sleep(2.2)
                        raw, _ = single(root, job, client, resolve=locate)
                    available = parse(job, raw)
                    if i >= under:
                        print(job[0], job[3], len(raw), sorted(available or {}), flush=True)


REQUESTS = "d7226ec7be95d0c1c402b87905aefbf563cfbca284e4f4d9177e4d9e922b82b0"
PROOF = "1f32ed48e87e363d80d6a0dc374f920af336e61866241fccb8d55c6c22676b32"


def digest(symbol, day, value):
    require(type(value) is int and value >= 0, "Invalid lot amount")
    return pin([symbol, day, "whole_lots", value])


def display(symbol, day, amount):
    result = lot(amount)
    return dict(shares=pin([symbol, day, amount]), tie=amount % 100 == 50,
                **{k: digest(symbol, day, v) for k, v in result.items()})


def project(symbol, day, entries, *, other=False):
    data = (alternate.summary if other else summary)(symbol, day, entries)
    require(data["grid"] == "complete" and data["rows"] == (240 if other else 241)
            and all(x[1] is not None and int(x[1]) == x[1] >= 0 for x in entries), "Different priority minute grid")
    checked = display(symbol, day, sum(int(x[1]) for x in entries))
    require(data["total"] == checked["shares"], "Different whole day volume")
    return dict(source=pin(data), first=data["first"], last=data["last"], pause=data.get("paused"), **checked)


def paired(symbol, day, entries):
    return project(symbol, day, entries, other=True)


def inspect(root):
    source = root.parent / STORE.name
    other = root.parent / alternate.ROOT.name
    require(pin(jobs()) == REQUESTS, "Different whole-lot display study")
    dates, files, _, _ = selection(source)
    d, extra = alternate.checked(other)
    confirmed = load(other / "checks", alternate.PROOFS[3])
    second = {(r["symbol"], q["day"]): q for r in confirmed["records"] for q in r["observations"]}
    require(d == dates and len(second) == 227, "Changed alternate scope")
    records = []
    for i, pair in zip(ORDER, jobs(), strict=True):
        symbol, day, prior = DATES[i]
        days = [prior, day] if prior else [day]
        require(set(days) <= set(dates[symbol]), "Unregistered historical day")
        receipts = []
        for job in pair:
            raw, key = read(root, job, resolve=locate)
            receipts.append(key)
            lots = parse(job, raw)
        first = [None]*len(days)
        if files[symbol] is not None:
            raw, ref = verify(source, files[symbol])
            receipts.append(ref)
            first = extract(raw, symbol, days, compute=project)
        additional = [None]*len(days)
        if symbol in extra:
            raw, ref = alternate.reopen(other, extra[symbol])
            receipts.append(ref)
            additional = alternate.extract(raw, symbol, days, compute=paired)
        for target, original, alt in zip(days, first, additional, strict=True):
            if alt:
                require(pin(second[symbol, target]) == alt["source"], "Changed secondary grid")
            require((original is None) == (symbol == "000043.SZ") and
                    bool(alt) == symbol.endswith(".SZ"), "Changed identifier availability")
            value = digest(symbol, target, lots[target]) if target in lots else None
            records.append(dict(symbol=symbol, day=target, disputed=day == target,
                                receipts=receipts, printed=value, primary=original, alternate=alt))
    require(len(records) == 11, "Wrong dated controls")
    return dict(host="quantitative", inputs=[REQUESTS, KEYS, PRIOR, alternate.PROOFS[3]], records=records, **SAFETY)


def matches(reading, printed):
    if reading is None or printed is None:
        return "absent"
    nearest, floor = (reading[k] == printed for k in ("nearest", "floor"))
    return "both" if nearest and floor else "nearest" if nearest else "floor" if floor else "neither"


def counts(packet):
    records = packet["records"]
    return {label: dict(days=len(part), printed=sum(bool(r["printed"]) for r in part),
                       **{key: Counter(matches(r[key], r["printed"]) for r in part) for key in ("primary", "alternate")})
            for label, flag in (("disputes", True), ("ordinary", False))
            if (part := [r for r in records if r["disputed"] is flag])}


def report(root=ROOT, *, save=False):
    doc = inspect(root)
    require(pin(doc) == PROOF, "Different dated quantity tests")
    if save:
        persist(root / "checks", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
