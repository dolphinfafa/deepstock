"""Compare the sole daily volume disagreement with whole-lot display and both archived clock digests."""
from __future__ import annotations

import argparse
from datetime import time as stamp
from decimal import Decimal
import json
import os
from pathlib import Path
import time

import httpx

from scripts.cn_monthly_minute_alternate import ROOT as SECOND, PROOFS as FILES, checked as alternate, extract as csv_data, reopen
from scripts.cn_monthly_minute_daily import PROOFS as DAILY, plan, read_one
from scripts.cn_monthly_minute_source import (
    BASE, SAFETY, STORE, _command_lock, extract, pin, require, selection, summary, verify,
)
from scripts.cn_monthly_third_feed import headings, read, single
from scripts.report_cn_daily_conflicts import volume_only
from scripts.report_cn_monthly_minute_paired import PROOF as PAIRED, load, persist, received, ticks, timing


CODE, DAY = "000751.SZ", "20140806"
ROOT = BASE / "cn-monthly-minute-000751-20261228"
JOBS = [
    ["000751", DAY, DAY, "label", "https://q.stock.sohu.com/cn/000751/lshq.shtml"],
    ["000751", DAY, DAY, "daily", "https://q.stock.sohu.com/hisHq?code=cn_000751&start=20140806&end=20140806&stat=0&order=A&period=d&rt=json"],
]
PROOF = "753b3efd0de7fe052c7f29995dcdec3431285c98b89d758e65a68fa8332caa20"
CHECK = "3a86256960ad9aa2b05dead7e8f96adfb2ed3927ed9b1fcf74f13ea427298271"


def path(root, job):
    require(job in JOBS, "Different volume date")
    return root / "raw" / job[-2]


def acquire(root, *, approval):
    require(os.name == "nt" and root == ROOT and approval == (CODE, DAY, 2), "Wrong volume acquisition")
    with _command_lock(root, "clock") as held:
        require(held and not (root/"raw").exists(), "Previous attempt or busy source")
        with httpx.Client(timeout=45, follow_redirects=False, trust_env=False) as client:
            raw, _ = single(root, JOBS[0], client, resolve=path)
            headings(raw, CODE[:6])
            time.sleep(2.2)
            single(root, JOBS[1], client, resolve=path)


def lot(q):
    require(type(q) is int and q > 0, "Expected positive whole shares")
    n, rem = divmod(q, 100)
    return dict(nearest=n+int(rem > 50 or (rem == 50 and n % 2)), floor=n)


def print_hash(v):
    return pin([CODE, DAY, "whole_lots", v])


def volume(values, printed):
    return dict(shares=pin([CODE, DAY, values]),
                **{k: print_hash(q) == printed for k, q in lot(values).items()})


def inspect(root):
    minute, csv = root.parent / STORE.name, root.parent / SECOND.name
    metadata, first = read(root, JOBS[0], resolve=path)
    headings(metadata, CODE[:6])
    series, second = read(root, JOBS[1], resolve=path)
    lots = volume_only(json.loads(series), CODE[:6], [DAY])
    printed = print_hash(lots[DAY]) if DAY in lots else None
    days, files, _, _ = selection(minute)
    require(DAY in days[CODE], "Different original sample")
    a, primary = verify(minute, files[CODE])

    def project(s, d, entries):
        saved = summary(s, d, entries)
        return saved, volume(sum(v for _, v in entries), printed)

    (first_clock, check), = extract(a, CODE, [DAY], compute=project)
    alt_days, other = alternate(csv)
    require(DAY in alt_days[CODE], "Different secondary sample")
    b, ref = reopen(csv, other[CODE])
    second_clock, = csv_data(b, CODE, [DAY])
    packet = load(csv/"checks", FILES[3])
    previous, = [v for r in packet["records"] if r["symbol"] == CODE for v in r["observations"] if v["day"] == DAY]
    require(previous == second_clock and second_clock["grid"] == first_clock["grid"] == "complete"
            and check["shares"] == first_clock["total"], "Different source or time grid")
    return dict(host="quantitative", inputs=[first, second, primary, ref, FILES[3]],
                symbol=CODE, day=DAY, printed=printed, first=pin(first_clock), second=pin(second_clock),
                prior_total=check, next_total=second_clock["total"], **SAFETY)


def interval(positive, periods):
    times = [stamp(t//60, t%60) for t in ticks(positive)]
    return dict(first=times[0].isoformat(), last=times[-1].isoformat(),
                before_1030=sum(t < stamp(10, 30) for t in times),
                inside=[sum(a < t < b for t in times) for a, b in periods])


def review(base):
    key = CODE, DAY
    source = load(base/ROOT.name/"display", PROOF)
    require((source["symbol"], source["day"]) == key and source["host"] == "quantitative", "Unexpected case")
    old = load(base/SECOND.name/"paired", PAIRED)
    before, = [r for r in old["records"] if (r["symbol"], r["day"]) == key]
    verified = load(base/STORE.name/"daily-audit", DAILY[False])
    difference, = [r for r in verified["records"] if not r["daily"]]
    require((difference["symbol"], difference["day"]) == key and before["daily"] == pin(difference)
            and before["alternative"] == source["second"] and not before["verified"],
            "Different secondary comparison")
    schedule, records, _, _ = plan(base)
    block, = [r for r in schedule["calls"] if r["symbol"] == CODE and DAY in r["dates"]]
    other, version = read_one(base/STORE.name/"daily", block)
    require(version in verified["receipts"] and other[DAY][0] == "observed", "Changed secondary daily units")
    amount = Decimal(records[key]["daily_shares"])
    require(amount.is_finite() and amount == int(amount) > 0, "Bad primary daily quantity")
    daily, alt = [volume(q, source["printed"]) for q in (int(amount), other[DAY][1])]
    first, second = [next(r for item in packet["records"] if item["symbol"] == CODE for r in item["observations"]
                          if r["day"] == DAY) for packet in
                     (received(base), load(base/SECOND.name/"checks", FILES[3]))]
    require(daily["shares"] == second["total"] == source["next_total"] and alt["shares"] == difference["evidence"]
            and first["total"] == source["prior_total"]["shares"] and (pin(first), pin(second)) ==
            (source["first"], source["second"]) and len({first["total"], second["total"], alt["shares"]}) == 3,
            "Changed quantity linkage")
    periods = timing(base)[key]
    return dict(host="server", inputs=[PROOF, PAIRED, DAILY[False], pin(version)], share_gap=int(amount)-other[DAY][1],
                printed=source["printed"] is not None, primary=daily, alternative=alt, first_minutes=source["prior_total"],
                second_minutes=daily, first=interval(first["positive"], periods), second=interval(second["positive"], periods),
                periods=[[a.isoformat(), b.isoformat()] for a, b in periods], **SAFETY)


def report(base=BASE, *, local=False, save=False):
    root = base/ROOT.name
    data = inspect(root) if local else review(base)
    require(pin(data) == (PROOF if local else CHECK), "Changed single volume observation")
    if save:
        persist(root/("display" if local else "audit"), data)
    details = {} if local else dict(share_gap=data["share_gap"], present=data["printed"], comparisons={
        k: [data[k]["nearest"], data[k]["floor"]] for k in ("primary", "alternative", "first_minutes", "second_minutes")})
    return dict(proof=pin(data), counts=details, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--local", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
