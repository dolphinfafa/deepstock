"""Test exact cumulative quantities against both reported rates. No price or execution inference."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_monthly_closing_intervals import BOUNDS, LABELS, PROOF as CHECKS
from scripts.report_cn_monthly_verified_auction import (
    AUCTION, BASE, DATES, ENTRIES, PREVIOUS, PROOF as VERIFIED, PROOFS, ROOT, SAFETY, ledger, load, persist, pin,
    require, units,
)
from scripts.report_cn_turnover_auction import collect, common, shares, volume_test


def limits(row, info, peer, call, earlier):
    day, _, symbol, side, _, qty, floating, _, _, rate, *_ = row
    require((day, symbol) == (info["trade_date"], info["ts_code"]) == (call["trade_date"], call["ts_code"])
            == (earlier["day"], earlier["code"]) and side == earlier["side"], "Wrong security, date or side")
    one = shares(rate, floating)
    two = shares(units(info["turnover_rate_f"], 10000), units(info["free_share"], 10000))
    amount = units(call["vol"], 1)
    for label, value in (("primary", qty), ("secondary", units(peer[1], 1))):
        require(volume_test(value, amount, one, two) == earlier[label], "Earlier daily endpoints changed")
    return dict(day=day, symbol=symbol, bounds=[list(one), list(two)])


def prepare(base):
    history, _, closing, _, raw, second = ledger(base)
    info, _ = collect(base)
    records = [limits(raw[k], info[k], second[k], closing[k], history[k]) for k in ENTRIES]
    return dict(host="server", inputs=[DATES, PREVIOUS, AUCTION], records=records, **SAFETY)


PROOF = "abf6428a0529a91a690bd177922cf87b8e877c6782c481bcdad4a3eabe81a7cc"


def evaluate(row, previous, limits):
    require((row["day"], row["symbol"]) == (previous["day"], previous["symbol"]) == (limits["day"], limits["symbol"])
            and row["limits"] == pin(limits) and row["source"] == previous["source"] and previous["all_five"]
            and previous["final"] and previous["by_secondary"], "Changed minute evidence")
    pairs = row["comparisons"]
    require(len(pairs) == len(LABELS) and all(len(r) == 2 and all(type(x) is int and x in (-1, 0, 1) for x in r)
            for r in pairs) and all(list(seq) == sorted(seq) for seq in zip(*pairs, strict=True)),
            "Impossible increasing-volume comparisons")
    require(common(*limits["bounds"]) is not None, "Disjoint rate intervals")
    joint, split, skipped = [], [], []
    for i, (label, r) in enumerate(zip(LABELS, pairs, strict=True)):
        inside = r == [0, 0]
        for field in ("primary", "secondary"):
            old = previous[field][i]
            require(old["time"] == label and (old["match"] is None or old["both"] == inside),
                    "Contradictory daily endpoint")
        if inside:
            joint.append(label)
        if (r[0] == 0) != (r[1] == 0):
            split.append(label)
        if i:
            require(r == pairs[i-1] or label in previous["tail"], "Changed volume on inactive label")
            if -1 in pairs[i-1] and 1 in r:
                skipped.append([label-1, label])
    require(not (skipped and joint) and len(skipped) <= 1, "Re-entered a crossed range")
    return dict(symbol=row["symbol"], day=row["day"], side=previous["side"], uses=previous["uses"],
                source=pin(row), comparison=pin(previous), active_1458=898 in previous["tail"],
                same_daily=previous["same_daily"], joint=joint, split=split, skipped=skipped,
                first=joint[0] if joint else None, last=joint[-1] if joint else None)


def inspect(base):
    folder = base / ROOT.name
    previous = load(folder / "comparison", VERIFIED)
    checks = load(folder / "intervals", CHECKS)
    bounds = load(folder / "bounds", BOUNDS)
    require(prepare(base) == bounds and checks["host"] == "quantitative" and checks["inputs"] == [PROOFS[2], BOUNDS],
            "Missing registration or changed comparison")
    rows = [evaluate(r, p, b) for r, p, b in zip(checks["records"], previous["records"], bounds["records"], strict=True)]
    require([(r["day"], r["symbol"]) for r in rows] == list(ENTRIES), "Different closing selection")
    return dict(host="server", inputs=[BOUNDS, CHECKS, VERIFIED], records=rows, **SAFETY)


def profile(rows):
    return dict(records=len(rows), first=Counter(str(r["first"] or "none") for r in rows),
                last=Counter(str(r["last"] or "none") for r in rows), joint=Counter(k for r in rows for k in r["joint"]),
                split=Counter(k for r in rows for k in r["split"]),
                skipped=Counter(str(k) for r in rows for k in r["skipped"]))


def counts(doc):
    rows = doc["records"]
    singles = [r for r in rows if r["uses"]]
    groups = dict(cases=[r for r in rows if r["side"] == "case"], peers=[r for r in rows if r["side"] == "peer"],
                  singles=singles, uses=[r for r in singles for _ in range(r["uses"])],
                  unusual=[r for r in rows if r["active_1458"]], different=[r for r in rows if not r["same_daily"]])
    return {k: profile(v) for k, v in groups.items()}


def report(base=BASE, *, save=False, bounds=False):
    doc = prepare(base) if bounds else inspect(base)
    require(pin(doc) == (BOUNDS if bounds else PROOF), "Changed closing comparison")
    if save:
        persist(base / ROOT.name / ("bounds" if bounds else "tested"), doc)
    return dict(proof=pin(doc), counts={"records": len(doc["records"])} if bounds else counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--bounds", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
