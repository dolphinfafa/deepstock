"""Verify historical member identity and original receipts for reporting months. No market outcomes."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from deepstock.data.store import digest
from deepstock.research.pit import is_member
from deepstock.strategies.us.sec_events.crosswalk import read_crosswalk, symbol_for_event
from scripts.build_sec_event_history import load_membership
from scripts.capture_sec_periodic_one_sided import (
    GUARDS, HELD, PRIOR, PROOFS, QUEUE, ROOT as PARTIAL, DataStore, files, pin, previous, receipt, require,
    source_list, write_json,
)
from scripts.report_sec_periodic_issuer_inventory import (
    ALL, PROOF as INVENTORY, SOURCE, calendar, month_bound, submissions,
)
from scripts.report_sec_periodic_receipt_inventory import entries, find


ROOT = PRIOR / "issuer-membership"
TABLE = "2947918a001976f5b080c5f8a346f01e505a5256d57b6035cc283b8b52df4bed"
REPORT = "29bc9d3a8cf20cbfab1ba94e03d245e3a927d2de6dddb1216467a185d21adfce"
CAPTURE = "009dbb8ca1591269a0d03e628442a92e261ebe1a1ee1fe1be0f85256a7482557"
PROOF = "36f554c3bc4780eeedfc35ee5e8384696498223c85927c7b4055cd23f8cd63dc"


def security(cik, stamp, table, membership, meta):
    require(meta["source_start"] <= stamp <= meta["source_end"] and stamp[:4] == "2024",
            "Monthly bound outside observed membership")
    day = date.fromisoformat(stamp)
    selected = table[(table["status"] == "matched") & (table["cik"] == cik) &
                     (table["valid_from"] <= day) & (table["valid_to"] >= day)]
    mapped = sorted(set(selected["symbol"]))
    members = sorted(s for s in mapped if is_member(membership.get(s, []), day))
    symbol, rule = symbol_for_event(cik, day, table, membership)
    require((not members and symbol is None and rule == "not_member_or_unmapped") or
            (members == [symbol] and rule == "unique") or
            (len(members) > 1 and symbol in members and rule == "multi_class"), "Conflicting historical identity")
    if members:
        state = "unique" if len(members) == 1 else "multi_class"
    elif not mapped:
        state = "unmapped"
    elif not all(s in membership for s in mapped):
        state = "unknown"
    else:
        state = "not_member"
    return dict(day=stamp, state=state, mapped=len(mapped), members=len(members),
                references=pin([mapped, members]), identity=pin(symbol) if state == "unique" else None)


def membership_inputs():
    path = SOURCE / "crosswalk.csv"
    report = json.loads((SOURCE / "crosswalk-report.json").read_bytes())
    require(digest(path) == TABLE and pin(report) == REPORT and report["complete"] and
            report["coverage"]["share"] >= 0.98 and report["membership_capture_version"] == CAPTURE and
            report["coverage_through"] >= "2024-12-31", "Unverified crosswalk")
    members, meta = load_membership(SOURCE / "membership-effective-20261208-v1")
    require(meta["membership_capture_version"] == CAPTURE and all(meta[k] == report[k] for k in meta),
            "Wrong effective membership history")
    return read_crosswalk(path), members, meta


def all_receipts(rows):
    old, other = find(rows)
    queue = source_list()
    latest = previous(PARTIAL / "verified", PROOFS[3])
    require(pin(queue) == QUEUE and not other and len(old) == 461 and
            [e["key"] for e in latest["new"]] == queue["order"] and
            files(PARTIAL, queue) == set(queue["order"]) and not old.keys() & set(queue["order"]),
            "Different receipt inventory")
    refs = {k: v[1] for k, v in old.items()}
    store = DataStore(PARTIAL)
    for e in latest["new"]:
        k = e["key"]
        _, ref = receipt(PARTIAL, store, rows[k])
        require(ref == e["receipt"] and k not in refs, "Changed supplementary original")
        refs[k] = pin(ref)
    require(len(set(refs.values())) == len(refs) == 482, "Receipt overlap")
    return refs


def inventory(r, previous_record, docs, refs, slots, membership):
    key = r["report"]
    row = docs[key]
    bound = month_bound(slots, row)
    before = r["older"]
    require(len(before) <= 1 and all(r[k] == v for k, v in bound.items()) and
            r["month"] == int(row["filed"][5:7]) and previous_record["history"] == pin(r) and
            row["cik"] == r["cik"] and row["form"] == r["form"] and 1 <= bound["first"] <= 12,
            "Different month or filing")
    slot = slots[bound["first"]-1]
    require(datetime.fromisoformat(bound["limit"]) < datetime.fromisoformat(slot["cutoff"]),
            "Report not earlier than cutoff")
    securities = security(r["cik"], slot["day"], *membership)
    keys = [key, *before]
    missing = [k for k in keys if k not in refs]
    require(not before or len(missing) in (0, 2), "Unaccounted one-sided original")
    status = "no_prior" if not before else "missing_both" if missing else "both_verified"
    group = "linked" if r["linked"] else "same_issuer" if r["linked_issuer"] else "other_issuer"
    return dict(cik=r["cik"], form=r["form"], filing=r["month"], first=bound["first"], month=bound["relation"],
                group=group, status=status, source=pin(r), earlier=pin(previous_record), mapping=securities,
                keys=keys, receipts=[refs.get(k) for k in keys], missing=missing,
                outside_linked=group == "other_issuer", review_needed=securities["state"] != "unique")


def inspect():
    original = previous(PRIOR / "issuer-inventory", INVENTORY)
    saved = previous(PRIOR / "held-inventory", HELD)
    linked = {r["cik"] for r in original["records"] if r["linked"]}
    history = submissions(SOURCE, set(original["issuers"]))
    require(pin(history) == ALL and len(history) == 174 and len(linked) == 157, "Changed issuer roster")
    docs = entries(original, history)
    receipts = all_receipts(docs)
    mapping = membership_inputs()
    slots = calendar()
    result = []
    for r, old in zip(original["records"], saved["records"], strict=True):
        require(r["linked_issuer"] == (r["cik"] in linked), "Different issuer group")
        result.append(inventory(r, old, docs, receipts, slots, mapping))
    other = [v for v in result if v["outside_linked"]]
    require(len({(r["cik"], r["first"]) for r in result}) == len(result) == 687 and
            sum(r["status"] == "both_verified" for r in result) == 240 and
            len(other) == 63 and len({v["cik"] for v in other}) == 17 and
            all(not r["review_needed"] or not r["mapping"]["identity"] for r in result),
            "Wrong coverage or implicit multi-class resolution")
    missing, = [r for r in result if r["mapping"]["state"] == "unmapped"]
    entry = docs[missing["keys"][0]]
    table = mapping[0]
    prior = table[(table["status"] == "matched") & (table["cik"] == entry["cik"])]
    require(entry["cik"] == 1038357 and entry["accession"] == "0001038357-24-000043" and
            missing["mapping"]["day"] == "2024-05-31" and len(prior) == 1 and
            prior["valid_to"].iloc[0] == date(2024, 5, 2), "Different expired mapping")
    expired = dict(report=pin(entry), through="2024-05-02", outside=True,
                   publication="https://www.sec.gov/Archives/edgar/data/1038357/000119312524130052/d803313d8k.htm")
    return dict(host="quantitative", expired=expired, inputs=[INVENTORY, ALL, HELD, PROOFS[3], TABLE, REPORT, CAPTURE, pin(slots)],
                records=result, outcomes_examined=False, **GUARDS)


def profile(rows):
    candidates = [r for r in rows if r["status"] == "missing_both" and not r["review_needed"]]
    return dict(filings=len(rows), issuers=len({r["cik"] for r in rows}), forms=Counter(v["form"] for v in rows),
                timing=Counter(r["month"] for r in rows), months=len({r["first"] for r in rows}),
                status=Counter(v["status"] for v in rows), mapping=Counter(r["mapping"]["state"] for r in rows),
                missing_pairs_unique=len(candidates), missing_forms=Counter(v["form"] for v in candidates),
                documents=sum(len(r["missing"]) for r in candidates))


def counts(rows):
    return dict(all=profile(rows), **{k: profile([v for v in rows if v["group"] == k])
                                     for k in ("linked", "same_issuer", "other_issuer")})


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Changed member or availability review")
    if save:
        path = ROOT / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(ROOT, PROOF) == doc, "Changed issuer evidence")
    return dict(proof=PROOF, counts=counts(doc["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
