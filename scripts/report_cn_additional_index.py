"""Catalogue complete independent demonstrations from the caption and printed issuer experiments."""
from __future__ import annotations

import argparse
from collections import Counter
from itertools import combinations
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_comparative_index import (
    CURRENT, INDEX, JOINED, LOCKS, POSITIVE, ROOT, diagnostics, load, pin, require,
)
from scripts.cn_individual_replay import AREA, detail
from scripts.report_cn_comparative_index import DEFAULT, REGISTER, find, verify


ADDITIONAL = {
    "caption_direct": "f9d9e2891cc12bd3d18434a350555c651b534f05919dd8afcd36a0e92a99d112",
    "caption_earlier": "c285b6fea4d6fe35f26bbd734b1506064aca183bc05ab5df8bf02ec8ac79128a",
    "stable_issuer": "f18044a28ea7ca38cd19429ec4aba36a6d2b3dfb19beadd262b71038e44d8878",
    "printed_issuer": "7438e2462a978f8af1b53252ca65bfd6933e89c58e2664e5973d87528518db69",
}
SECTION = "additional-declarations"
EXPECTED = "3de0820a6a08eeba8fa9501a794a59bf1992e110bba8748740db31583cd4e291"
LIMITED = {"caption_direct", "stable_issuer"}


def entries(base, scope, source, originals):
    study = load(base / ROOT / AREA, ADDITIONAL[scope])
    joined = load(base / ROOT / "supplement-joined", study["comparison"])
    dated = load(base / ROOT / "supplement-dated", study["dated"])
    require(study["register"] == REGISTER and study["dated"] == joined["dates"] and dated["original"] == CURRENT
            and joined["original"] == JOINED and not dated["arithmetic_joined"] and not joined["repeats"]
            and study["scope"] == dated["scope"] == joined["scope"] == scope
            and study["source"] == joined["source"] == dated["source"] and not study["combined_supplements"]
            and not joined["combined_supplements"] and all(d[k] == v for d in (study, joined, dated)
                                                        for k, v in LOCKS.items()), "Unexpected comparison input")
    evidence, seen, checks = [], set(), {}
    for change in dated["records"]:
        key = change["symbol"], change["cutoff"]
        require(key not in seen and key in source, "Missing or repeated original")
        seen.add(key)
        if gain := detail(originals[key], source[key], change):
            evidence.append(gain)
            checks[key] = dict(registered=pin(gain), proof=pin(change), earlier=gain["earlier"],
                               status=change["status"], group=change["group"], roles=change["affected"])
    require(evidence == study["records"] and len(checks) == joined["comparisons"]["all"]["changes"].get("gained", 0)
            and sum(source[k]["result"] == "opposite" for k in checks)
            == joined["comparisons"]["opposite"]["changes"].get("gained", 0), "Different gains")
    return checks


def relationships(results):
    require(set(results) == set(ADDITIONAL), "Missing source variant")
    strict, broad = results["stable_issuer"], results["printed_issuer"]
    require(strict.keys() <= broad.keys() and all(strict[k] == broad[k] for k in strict),
            "A restricted name demonstration was lost")
    return {a + "/" + b: len(results[a].keys() & results[b].keys())
            for a, b in combinations(ADDITIONAL, 2)}


def extend(row, hits):
    """Record all complete demonstrations but count one state and never assemble an observation."""
    prior = row["state"]
    require(prior in {"open", "individual", "original"} and (not hits or prior != "original")
            and all(k in ADDITIONAL and v["status"] in POSITIVE and v["earlier"] == sorted(row["gained"])
                    and v["group"] == row["group"] for k, v in hits.items()),
            "Different history, unregistered evidence or incomplete gain")
    if prior == "open":
        if set(hits) & LIMITED:
            state = "new_restricted"
        elif hits:
            state = "new_conditional"
        else:
            state = "open"
    else:
        state = prior
    before = row["with_before"] or any(v["status"] == "with_before" for v in hits.values())
    return dict(symbol=row["symbol"], cutoff=row["cutoff"], pair=row["pair"], previous=pin(row), state=state,
                result=row["result"], with_before=before, gains=hits)


def counts(rows):
    proven = [r for r in rows if r["state"] != "open"]
    return dict(total=len(rows), states=Counter(r["state"] for r in rows),
                hits=len(proven), with_before=sum(r["with_before"] for r in proven),
                issuers=len({r["symbol"] for r in proven}), pairs=len({r["pair"] for r in proven}),
                prior_overlap=Counter(k for r in rows if r["state"] == "individual" for k in r["gains"]),
                new=Counter("+".join(sorted(r["gains"])) for r in rows if r["state"].startswith("new_")))


def assemble(base, index):
    original = load(base / ROOT / "dated-fields", CURRENT)
    verify(index)
    source = {(r["symbol"], r["cutoff"]): r for r in index["records"]}
    raw = {(r["symbol"], r["cutoff"]): r for r in original["records"]}
    require(len(raw) == len(source) == 17432 and raw.keys() == source.keys()
            and all(pin(raw[k]) == v["history"] for k, v in source.items()), "Dated input changed")
    results = {k: entries(base, k, source, raw) for k in ADDITIONAL}
    overlaps = relationships(results)
    data, unresolved = [], []
    for key, row in source.items():
        item = extend(row, {k: records[key] for k, records in results.items() if key in records})
        data.append(item)
        if item["state"] == "open":
            unresolved.append(row)
    return dict(register=REGISTER, additions=ADDITIONAL, overlaps=overlaps, records=data, all=counts(data),
                opposite=counts([r for r in data if r["result"] == "opposite"]),
                remaining=diagnostics(unresolved, index["documents"]),
                remaining_opposite=diagnostics([r for r in unresolved if r["result"] == "opposite"], index["documents"]),
                combined_supplements=False, **LOCKS)


def report(base, *, save=False, symbol=None, cutoff=None):
    original = load(base / ROOT / INDEX, REGISTER)
    single = None
    if symbol is not None or cutoff is not None:
        require(symbol and cutoff and not save, "Provide the exact development key without saving")
        single = find(original, symbol, cutoff)
    packet = assemble(base, original)
    proof = pin(packet)
    require(proof == EXPECTED, "Different independent case inventory")
    if save:
        require(persist(base / ROOT / SECTION, packet) == proof and load(base / ROOT / SECTION, proof) == packet,
                "Incorrect evidence archive")
    if single:
        found = [r for r in packet["records"] if (r["symbol"], r["cutoff"]) == (symbol, cutoff)]
        require(len(found) == 1 and found[0]["previous"] == pin(single["record"]), "Unrelated demonstration")
        return dict(proof=proof, additional=found[0], **single)
    return dict(proof=proof, **{k: v for k, v in packet.items() if k != "records"})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
