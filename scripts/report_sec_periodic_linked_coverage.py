"""Inventory eligible additional periodics of already linked issuers. This command has no network path."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from scripts.capture_sec_periodic_other_issuers import (
    DIRECTORY, GUARDS, INVENTORY, MEMBERSHIP, PROOFS, QUEUE as PREVIOUS, ROOT, all_receipts, files,
    inventories, order, pin, previous, require, source_list as earlier_queue, write_json,
)
from scripts.report_sec_periodic_quarterly_pairs import PROOF as PAIRS


PROOF = "77ea5a8db72a27fe47208e95d7722a4af29932d0daa6f6ff07b8696e148d57db"
SOURCES = [INVENTORY, MEMBERSHIP, PREVIOUS, PROOFS[4], PAIRS]


def disposition(event):
    mapping = event["mapping"]
    require(event["group"] == "same_issuer" and not event["outside_linked"]
            and event["review_needed"] == (mapping["state"] != "unique") and
            bool(mapping["identity"]) == (mapping["state"] == "unique"), "Different member gate")
    if event["status"] == "both_verified":
        return "held"
    if event["status"] == "no_prior":
        return "no_prior"
    require(event["status"] == "missing_both", "Asymmetric comparison")
    if event["review_needed"]:
        return mapping["state"]
    return "collect"


def select(row, evidence, event, entries, held):
    keys = [row["report"], *row["older"]]
    require(not row["linked"] and row["linked_issuer"] and event["keys"] == keys
            and event["source"] == evidence["history"] == pin(row) and event["earlier"] == pin(evidence)
            and all(row[k] == event[k] == evidence[k] for k in ("first", "cik", "form"))
            and event["receipts"] == [held.get(k) for k in keys]
            and event["missing"] == [k for k in keys if k not in held], "Changed membership or receipt")
    result = disposition(event)
    if result == "collect":
        require(len(keys) == 2 and event["missing"] == keys and row["status"] == "one" and
                evidence["status"] == "neither" and len(set(keys)) == 2 and not held.keys() & set(keys),
                "Prior copy or unmatched earlier filing")
        a, b = (entries[k] for k in keys)
        require(a["cik"] == b["cik"] == event["cik"] and a["form"] == b["form"] == event["form"]
                and a["form"] in ("10-K", "10-Q") and pin(a) == keys[0] and pin(b) == keys[1]
                and 350 <= (date.fromisoformat(a["period"])-date.fromisoformat(b["period"])).days <= 380
                and datetime.fromisoformat(b["accepted"]) < datetime.fromisoformat(a["accepted"])
                and b["filed"] < a["filed"] and a["filed"].startswith("2024-"), "Changed eligibility")
    return dict(keys=keys, cik=row["cik"], first=row["first"], form=row["form"], source=pin(event),
                mapping=event["mapping"]["state"], result=result)


def source_list():
    checked = previous(DIRECTORY, MEMBERSHIP)
    docs, events = inventories()
    refs = all_receipts(docs)
    previous_set = earlier_queue()
    raw = previous(ROOT / "verified", PROOFS[4])
    require(pin(previous_set) == PREVIOUS and files(ROOT, previous_set) == set(previous_set["order"])
            and [r["key"] for r in raw["new"]] == previous_set["order"], "Previous collection changed")
    for record in raw["new"]:
        k, ref = record["key"], record["receipt"]
        require(k not in refs and docs[k]["url"] == ref["url"] and pin(docs[k]) == k, "Previous input overlap")
        refs[k] = pin(ref)
    others = {r["source"]: r for r in checked["records"] if r["group"] == "same_issuer"}
    selection, excluded, all_rows = {}, [], []
    for item, before in events:
        if not item["linked_issuer"]:
            continue
        record = select(item, before, others.pop(pin(item)), docs, refs)
        all_rows.append(record)
        if record["result"] == "collect":
            selection[record["keys"][0]] = record
        else:
            excluded.append(record)
    require(len(refs) == len(set(refs.values())) == 604 and not others and len(all_rows) == 441 and
            len(selection) == 372 and len(excluded) == 69 and len({(v["cik"], v["first"]) for v in all_rows}) == 441,
            "Changed linked-issuer inventory")
    ordered, prefix = order(selection)
    keys = [k for key in ordered for k in selection[key]["keys"]]
    require(len(keys) == len(set(keys)) == len({docs[k]["url"] for k in keys}) == 744
            and not set(keys) & refs.keys(), "Repeated original filing")
    return dict(inputs=SOURCES, prior=pin(refs), pairs=[selection[k] for k in ordered], excluded=excluded,
                docs={k: docs[k] for k in keys}, order=keys, prefix=prefix, outcomes_examined=False, **GUARDS)


def align(data, quarters):
    earlier = {r["keys"][0]: r for r in quarters["records"]}
    require(pin(quarters) == PAIRS and len(earlier) == 514, "Missing earlier quarterly controls")
    for record in data["pairs"] + data["excluded"]:
        if record["form"] == "10-Q":
            matched = earlier[record["keys"][0]]
            require(matched["keys"] == record["keys"] and matched["first"] == record["first"] and
                    (matched["comparison"] is not None) == (record["result"] == "held") and
                    matched["group"] in ("earlier", "missing"), "Different quarterly issuer or date")


def counts(data):
    chosen = data["pairs"]
    return dict(pairs=len(chosen), filings=len(data["order"]), issuers=len({r["cik"] for r in chosen}),
                by_form=Counter(r["form"] for r in chosen), months=Counter(r["first"] for r in chosen),
                prefix=data["prefix"], repeated=Counter(Counter(r["cik"] for r in chosen).values()),
                excluded=Counter(r["result"] for r in data["excluded"]),
                exclusions=Counter(r["form"]+"/"+r["result"] for r in data["excluded"]))


def report(*, save=False):
    data = source_list()
    align(data, previous(ROOT / "quarterly-pairs", PAIRS))
    require(pin(data) == PROOF, "Different selected original keys")
    if save:
        path = ROOT / "linked-coverage" / (PROOF+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, PROOF) == data, "Changed saved selection")
    return dict(proof=PROOF, counts=counts(data), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
