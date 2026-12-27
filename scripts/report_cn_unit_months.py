"""Compare only the exact unit readings to dated C1 roles and count coarser displays without imputing a field."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_variant import ROLES, comparison, original
from scripts.report_cn_income_months import insert
from scripts.report_cn_unit_controls import AUDIT, DEFAULT, LOCKS, ROOT, inspect, load, pin, require


REVIEW = "afa990074ff4f014607e17aabea251469eff5a593d394a70b5884502cfbfe523"


def displayed(dataset, decisions):
    """An exact display equality at a larger unit is descriptive and cannot enter the signed-field replay."""
    entries, cases, papers, _, _ = dataset
    out = []
    for data, case in zip(entries, cases, strict=True):
        require(data["source"] == pin(case) and data["symbol"] == case[0] and data["cutoff"] == case[1],
                "Different monthly clock")
        for role in ROLES:
            choice = data["roles"][role]["exact"]["paths"]
            if len(choice) != 1:
                continue
            p, = choice
            res = decisions.get(p)
            if not res or res["result"] != "coarse":
                continue
            period, stamp, expected, state, paths = case[4][role]
            require(res["status"] == "coarse" and not res["pair"] and res["step_fen"] > 1
                    and res["original"] == papers[p]["source_record"] and res["period"] == period
                    and period < stamp == papers[p]["stamp"] < case[1] and p in paths
                    and not (role == "comparison" and period.endswith("1231")), "Changed original or coarse use")
            face = res["printed"][1 if role == "comparison" else 0]
            out.append(dict(symbol=case[0], cutoff=case[1], role=role, source=p, step=res["step_fen"],
                            clear=not res["reasons"], equal=face == expected))
    return out


def aggregate(records):
    return dict(histories=len({(r["symbol"], r["cutoff"]) for r in records}), uses=len(records),
                reports=len({r["source"] for r in records}), equal=sum(r["equal"] for r in records),
                other=sum(not r["equal"] for r in records), roles=Counter(r["role"] for r in records),
                steps=Counter(r["step"] for r in records))


def apply(dataset, decisions):
    papers, shared = dict(dataset[2]), dict(dataset[4])
    targets = set()
    for p, item in decisions.items():
        if item["pair"]:
            require(item["result"] == "exact" and item["step_fen"] == item["scale"] == 1 and not item["reasons"]
                    and item["status"] == "clear" and item["earlier"] == "currency"
                    and item["pair"][0] == item["printed"][0]
                    and (item["pair"][1] == item["printed"][1] or item["period"].endswith("1231")),
                    "Rounded or contested reading")
            papers[p], shared[p] = insert(papers[p], shared[p], item)
            targets.add(p)
    return papers, shared, targets


def report(base, *, save=False):
    registered = load(base / ROOT / AUDIT, REVIEW)
    require(registered == inspect(base), "Different statement controls")
    decisions = registered["records"]
    dataset = original(base)
    coarse = displayed(dataset, decisions)
    papers, positions, targets = apply(dataset, decisions)
    require(len(targets) == 7 and not targets.intersection(r["source"] for r in coarse), "Unexpected intervention")
    result = comparison(base, dataset, REVIEW, "unit_positions", papers, positions, targets, save=save)
    payload = dict(controls=REVIEW, monthly=result["proof"], exact_amendments=sorted(targets),
                   coarse=coarse, combined_supplements=False, **LOCKS)
    proof = pin(payload)
    if save:
        require(persist(base / ROOT / "unit-months", payload) == proof
                and load(base / ROOT / "unit-months", proof) == payload, "Different display controls")
    return dict(proof=proof, dates=result["dates"], exact_result=result["proof"], affected=result["affected"],
                opposite_affected=result["opposite_affected"], comparisons=result["comparisons"],
                all_coarse=aggregate(coarse), no_other_objection=aggregate([r for r in coarse if r["clear"]]),
                combined_supplements=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
