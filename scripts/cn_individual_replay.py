"""Identify individual complete gains against the six earlier checks. Never combine partial observations."""
from __future__ import annotations

from collections import Counter

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_index import CURRENT, FROZEN, INDEX, LOCKS, POSITIVE, ROOT, load, pin, require
from scripts.cn_comparative_variant import comparison
from scripts.report_cn_comparative_index import REGISTER, verify


AREA = "separate-replays"


def detail(row, before, change):
    require(row["symbol"] == before["symbol"] == change["symbol"]
            and row["cutoff"] == before["cutoff"] == change["cutoff"]
            and row["pair"] == before["pair"] == change["pair"]
            and before["original"] == row["joint"][-1] == change["original"]
            and before["history"] == change["earlier"] == pin(row), "Unrelated month or prior status")
    if change["original"] in POSITIVE or change["status"] not in POSITIVE:
        return
    require(change["affected"] and row["order"] == "same" and not row["reorganization"]
            and row["group"] == change["group"] and change["group"] in ("versions", "all_sole")
            and set(before["blocked"]) <= change["affected"].keys()
            and all(v["result"] == "same" and before["roles"][k]["exact"] == [v["path"]]
                    for k, v in change["affected"].items())
            and before["state"] == ("individual" if before["gained"] else "open"),
            "Incomplete individual demonstration")
    return dict(symbol=row["symbol"], cutoff=row["cutoff"], pair=row["pair"], result=before["result"],
                gain=change["status"], group=change["group"], roles=sorted(change["affected"]),
                earlier=sorted(before["gained"]), registered=pin(before), evidence=pin(change))


def describe(rows):
    fresh = [r for r in rows if not r["earlier"]]
    return dict(months=len(rows), overlapping=len(rows)-len(fresh),
                earlier=Counter(k for r in rows for k in r["earlier"]), previously_open=len(fresh),
                pairs=len({r["pair"] for r in fresh}), issuers=len({r["symbol"] for r in fresh}),
                groups=Counter(r["group"] for r in fresh), explicit=sum(r["gain"] == "with_before" for r in fresh),
                roles=Counter("+".join(r["roles"]) for r in fresh))


def assess(base, dataset, proof, scope, new, *, save=False):
    result, dated = comparison(base, dataset, proof, scope, *new, save=save, include_packet=True)
    require(result["dates"] == pin(dated) and scope not in FROZEN and dated["original"] == CURRENT,
            "Unknown or repeated source check")
    index = load(base / ROOT / INDEX, REGISTER)
    verify(index)
    records = []
    changes = {(r["symbol"], r["cutoff"]): r for r in dated["records"]}
    require(len(changes) == len(dated["records"]), "Duplicate replayed month")
    for row, original in zip(dataset[0], index["records"], strict=True):
        key = row["symbol"], row["cutoff"]
        require((original["symbol"], original["cutoff"]) == key, "Misaligned register")
        if key in changes:
            gain = detail(row, original, changes.pop(key))
            if gain:
                records.append(gain)
    opposite = [r for r in records if r["result"] == "opposite"]
    require(not changes and all(len(v) == result["comparisons"][k]["changes"]["gained"]
                                for k, v in (("all", records), ("opposite", opposite))), "Missing history")
    packet = dict(register=REGISTER, comparison=result["proof"], dated=result["dates"], source=proof,
                  scope=scope, records=records, combined_supplements=False, **LOCKS)
    key = pin(packet)
    if save:
        require(persist(base / ROOT / AREA, packet) == key and load(base / ROOT / AREA, key) == packet,
                "Different independent changes")
    return dict(proof=key, comparison=result["proof"], dated=result["dates"], scope=scope, files=result["targets"],
                all=describe(records), opposite=describe(opposite), changes=result["comparisons"],
                repeats=result["repeats"], combined_supplements=False, **LOCKS)
