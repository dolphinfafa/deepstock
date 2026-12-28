"""Check archived daily turnover and quantity evidence for the Shanghai sample. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_EVEN, ROUND_HALF_UP
import json
from pathlib import Path

from scripts.cn_monthly_gap_turnover import (
    KEYS, PERCENT, PROOF as CASH, PUBLIC, REQUESTS, ROOT, SAFETY, load, persist, pin, require, token,
)
from scripts.report_cn_listing_gaps import pinned_sessions
from scripts.report_cn_monthly_gap_comparison import BASE, PROOF as GAPS, inspect as quantities, read_quantities


PROOF = "6c93b7a5bbf266d926880dc529aae5934b1772cda913b25096fdd872add5f9d4"


def compare(item, old, row, first, second):
    s, d = old["symbol"], old["day"]
    require(item["symbol"] == row["ts_code"] == s and item["day"] == row["trade_date"] == d and
            item["main"] is old["main"] and old["label"] == "confirmed", "Changed Shanghai quantity question")
    lots, amount = [Decimal(str(row[k])) for k in ("vol", "amount")]
    require(all(v.is_finite() and v > 0 for v in (lots, amount)) and lots*100 == first == second and
            first == int(first), "Disputed daily shares or amount")
    yuan = amount*1000
    hundred = yuan/100
    def matches(mode):
        return token(s, d, "hundreds", hundred.to_integral_value(rounding=mode)) == item["printed"]
    half_up = matches(ROUND_HALF_UP)
    even = matches(ROUND_HALF_EVEN)
    floor = matches(ROUND_FLOOR)
    tie = hundred % 1 == Decimal("0.5")
    require(tie or half_up == even, "Unexpected rounding conflict")
    closest = half_up or even
    slots = item["time_conflicts"]
    require(slots == sorted(set(slots)) and len(slots) == item["zero_shares"]+item["zero_amount"] and
            item["minutes"] == (240 if old["main"] else 241), "Changed minute grid or conflicting labels")
    share = old["test"]
    measurements = {}
    for k, valid in (("nearest", closest), ("floor", floor)):
        if not valid:
            continue
        test = item["ranges"][k]
        label = test["direction"]
        require(label in ("below", "overlap", "above"), "Unverified amount direction")
        if label == "below":
            require(set(test["certain"]) <= set(test["possible"]) <= set(PERCENT) and
                    test["largest"] in ("within", "above", "straddles"), "Conflicting amount interval")
        measurements[k] = dict(test, agrees=label == share["direction"])
    return dict(symbol=s, day=d, main=old["main"], question=old["question"], slot=old["slot"], normal=old["normal"],
                first=old["first"], evidence=[pin(item), pin(old), pin([s, d, str(lots), str(amount)])],
                ties=tie, half_up=half_up, even=even, floor=floor, closest=closest,
                exact=token(s, d, "yuan", yuan) == item["measured"], quantities=share,
                time_conflicts=slots, results=measurements)


def inspect(base):
    windows = load(base / ROOT.name / "turnover", CASH)
    public = load(base / ROOT.name / "checks", PUBLIC)
    prior = quantities(base)
    require(pin(prior) == GAPS and windows["host"] == "quantitative" and
            windows["inputs"] == [KEYS, REQUESTS, PUBLIC] and len(windows["records"]) == 116,
            "Changed source or quantities")
    daily = read_quantities(base)
    selected = {(r["symbol"], r["day"]) for r in prior["records"]}
    _, days, _, read = pinned_sessions(base / "cn-monthly-inputs-v1")
    indexed = {}
    for d in sorted({d for _, d in selected}):
        require(d in days, "Outside verified daily archive")
        for row in read(d, "daily"):
            key = row["ts_code"], d
            if key in selected:
                require(key not in indexed, "Repeated daily amount")
                indexed[key] = {k: row[k] for k in ("ts_code", "trade_date", "vol", "amount")}
    require(indexed.keys() == selected and len(selected) == 116, "Different historical daily coverage")
    records = []
    for item, old, ref in zip(windows["records"], prior["records"], public["records"], strict=True):
        k = item["symbol"], item["day"]
        require(item["original"] == old["input"] == pin(ref), "Wrong lot display or original source")
        records.append(compare(item, old, indexed.pop(k), *daily[k]))
    require(not indexed, "Missing original quantity record")
    return dict(host="server", inputs=[CASH, GAPS, PUBLIC], records=records, **SAFETY)


def distribution(rows, kind):
    cases = [r["results"][kind] for r in rows if kind in r["results"]]
    positive = [v for v in cases if v["direction"] == "below"]
    return dict(checked=len(cases), agrees=sum(v["agrees"] for v in cases),
                directions=Counter(v["direction"] for v in cases), largest=Counter(v["largest"] for v in positive),
                thresholds={p: [sum(p in r[k] for r in positive) for k in ("certain", "possible")] for p in PERCENT})


def profile(rows):
    return dict(days=len(rows), **{k: sum(r[k] for r in rows) for k in
                ("exact", "half_up", "even", "ties", "floor", "closest")},
                conflicts=sum(bool(r["time_conflicts"]) for r in rows),
                neither=sum(not r["results"] for r in rows),
                nearest=distribution(rows, "nearest"), truncated=distribution(rows, "floor"))


def counts(rows):
    gaps = [r for r in rows if r["main"]]
    groups = dict(gaps=gaps, controls=[r for r in rows if not r["main"]],
                  normal=[r for r in gaps if r["normal"]], first=[r for r in gaps if r["slot"] == 1],
                  late=[r for r in gaps if r["first"] == 633], earlier=[r for r in gaps if r["first"] == 632],
                  large=[r for r in gaps if r["quantities"].get("largest") == "above"],
                  conflicting=[r for r in gaps if r["time_conflicts"]], clean=[r for r in gaps if not r["time_conflicts"]])
    return {k: profile(group) for k, group in groups.items()}


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed daily monetary evidence")
    if save:
        persist(base / ROOT.name / "amounts", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
