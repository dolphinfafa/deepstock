"""Check absent minute labels and single-stamp quantity hypotheses on frozen files offline."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_monthly_minute_source import (
    CLOCK, DATES, INDEX, PROOFS, SAFETY, STORE, extract, listed, parts, pin, require, selection, split, summary, verify,
)
from scripts.report_cn_dated_repairs import load


SOURCE = "c34500c98e714a978b6c6b6cffacd85a25fa695f71d31950a7b83ef201937b74"
PROOF = "c3ee6c8b1c987f702834ef9cc65db5315a4e4c0b37f5e757e6e5a5eef81ecf4c"
TRANSFER = "67f26075b1d430607539501955c1df518dbb6e926bc7f4fe2aae13964f7ac4b2"


def detail(symbol, day, values):
    record = summary(symbol, day, values)
    require(record["grid"] in ("complete", "partial") and record["activity"], "Unexpected source clock or volume")
    table = dict(values)
    gaps = sorted(set(CLOCK)-table.keys())
    require(len(gaps) == record["missing"] and len(table) == record["rows"] and not record["outside"],
            "Incorrect minute set")
    stamps = {"first": record["first"], "last": record["last"], "auction": 570}
    total = sum(table.values())
    variants = {}
    for k, t in stamps.items():
        if t not in table:
            variants[k] = None
        elif not table[t]:
            variants[k] = []
        else:
            variants[k] = [pin([symbol, day, total + sign*table[t]]) for sign in (-1, 1)]
    return dict(day=day, source=pin(record), omitted=gaps, variants=variants)


def original(root):
    folder = root / "profiles"
    index = load(folder, SOURCE)
    packet = {k: v for k, v in index.items() if k not in ("ordered", "proof")}
    packet["records"] = [r for key in index["ordered"] for r in load(folder, key)["records"]]
    require(index == split(packet) and pin(packet) == PROOFS[4], "Unexpected source comparison")
    return {r["symbol"]: r for r in packet["records"]}


def inspect(root):
    dates, files, _, _ = selection(root)
    previous = original(root)
    require(set(dates) == set(previous), "Incorrect file coverage")
    result = []
    for symbol in listed(files, 4) + ["000043.SZ"]:
        old = previous[symbol]
        if files[symbol]:
            raw, version = verify(root, files[symbol])
            require(version == old["source"] and pin(files[symbol]) == old["record"], "Different file")
            checks = extract(raw, symbol, dates[symbol], compute=detail)
        else:
            require(all(r["grid"] == "absent_symbol" for r in old["observations"]), "Different missing identifier")
            checks = [dict(day=r["day"], source=pin(r)) for r in old["observations"]]
        require([r["source"] for r in checks] == [pin(r) for r in old["observations"]], "Changed original minutes")
        result.append(dict(symbol=symbol, observations=checks))
    return dict(host="quantitative", inputs=[DATES, INDEX, SOURCE, PROOFS[4]], records=result, **SAFETY)


def publish(root, packet):
    require(pin(packet) == PROOF and pin(split(packet)) == TRANSFER, "Changed diagnostic observations")
    folder = root / "diagnostics"
    for part in parts(packet):
        require(persist(folder, part) == pin(part), "Changed chunk")
    require(persist(folder, split(packet)) == TRANSFER, "Changed diagnostic receipt")


def counts(packet):
    obs = [r for v in packet["records"] for r in v["observations"] if "omitted" in r]
    return dict(observed=len(obs), gaps=Counter(len(r["omitted"]) for r in obs),
                labels=Counter(t for r in obs for t in r["omitted"]),
                missing_auction=sum(r["variants"]["auction"] is None for r in obs))


def report(root=STORE, *, save=False):
    packet = inspect(root)
    require(pin(packet) == PROOF and pin(split(packet)) == TRANSFER, "Unverified diagnostics")
    if save:
        publish(root, packet)
    return dict(proof=PROOF, index=TRANSFER, counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=STORE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
