"""Reconcile every annual reporting period in the 2024 issuer inventory, independently of quarters."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from scripts.report_sec_periodic_linked_coverage import DIRECTORY, MEMBERSHIP
from scripts.report_sec_periodic_linked_pairs import (
    ARCHIVE, GUARDS, PROOF as LATEST, ROOT, DataStore, annual, clocks, inventory, pin, previous, receipt,
    require, write_json,
)
from scripts.report_sec_periodic_other_coverage import explain, review
from scripts.report_sec_periodic_quarterly_pairs import (
    COVERAGE, ISSUERS, PARTIAL, PROOFS, all_receipts, assess, facts, find, measure, projection,
)


PROOF = "4b23ec031594cf2c5d977ba1a47aa57203a28ffbc887c35f80902e6bb8af7b5f"
SOURCES = [ISSUERS, MEMBERSHIP, PROOFS[4], COVERAGE, LATEST]
FORM = "10-K"


def check_date(event, member, entries):
    keys = [event["report"], *event["older"]]
    current = entries[keys[0]]
    mapping = member["mapping"]
    require(member["source"] == pin(event) and member["keys"] == keys and len(keys) in (1, 2)
            and all(pin(entries[k]) == k and entries[k]["form"] == FORM for k in keys)
            and event["form"] == member["form"] == FORM and current["accession"] == event["accession"]
            and current["filed"].startswith("2024-") and current["cik"] == event["cik"] == member["cik"]
            and member["first"] == event["first"] and mapping["day"].startswith(f"2024-{event['first']:02d}-")
            and mapping["state"] in ("unique", "multi_class", "not_member")
            and bool(mapping["identity"]) == (mapping["state"] == "unique"), "Inconsistent annual report clock")
    if len(keys) == 1:
        require(member["status"] == "no_prior", "Unrecorded annual comparator")
        return None
    older = entries[keys[1]]
    gap = (date.fromisoformat(current["period"])-date.fromisoformat(older["period"])).days
    require(350 <= gap <= 380 and current["cik"] == older["cik"] and older["url"] != current["url"]
            and older["accession"] != current["accession"] and older["filed"] < current["filed"]
            and datetime.fromisoformat(older["accepted"]) < datetime.fromisoformat(current["accepted"]),
            "Different prior year or order")
    return gap


def document(stores, folder, row, proof):
    if folder not in stores:
        stores[folder] = DataStore(folder)
    raw, ref = receipt(folder, stores[folder], row)
    require(row["form"] == FORM and pin(ref) == proof and ref["url"] == row["url"], "Changed original receipt")
    native = projection(raw, ref)
    section = measure(row, native)
    nav = assess(raw, native["text"], section)
    old = facts(raw, row)
    fiscal = facts(raw, row, include_dei_2021=True)
    require(old == fiscal, "Changed fiscal reading in a previously held annual")
    record = dict(input=pin(row), receipt=proof, identity=section["identity"], terms=pin([section, nav, old]),
                  accepted=row["accepted"], **explain(native, section, nav))
    return record, section, nav, fiscal


def retained(entries, events, *, progress=False):
    old, different = find(entries)
    receipts = all_receipts(entries)
    require(not different and len(old) == 461 and len(receipts) == 482, "Unverified original inventory")
    stores, examined = {}, {}
    for event in events:
        for k in [event["report"], *event["older"]]:
            if k not in receipts:
                continue
            require(k not in examined, "Reused annual original")
            folder = old[k][0] if k in old else PARTIAL
            examined[k] = document(stores, folder, entries[k], receipts[k])
            if progress and (len(examined) <= 2 or len(examined) % 25 == 0):
                print("Annual documents", len(examined), flush=True)
    require(len(examined) == 211, "Incomplete historical annuals")
    return examined


def supplements(entries):
    previous_set = previous(ARCHIVE / "verified", PROOFS[4])
    coverage = previous(ARCHIVE / "coverage", COVERAGE)
    extra = {}
    for event, record in zip(previous_set["records"], coverage["records"], strict=True):
        if event["form"] != FORM:
            continue
        keys = event["keys"]
        require(record["source"] == pin(event) and record["form"] == FORM
                and record["before"] == event["pair"] and [r["key"] for r in record["samples"]] == keys
                and record["cik"] == event["cik"] and record["first"] == event["first"],
                "Changed earlier annual comparison")
        docs = []
        for k, side, reading in zip(keys, ("current", "earlier"), record["samples"], strict=True):
            ref = event[side]
            require(ref["input"] == k and entries[k]["form"] == FORM, "Wrong additional receipt")
            docs.append(dict(input=k, identity=ref["identity"], receipt=ref["receipt"], terms=ref["terms"],
                             accepted=entries[k]["accepted"], risk=reading["risk"], mdna=reading["mdna"]))
        extra[keys[0]] = (keys, docs, record["after"], record["first"])
    require(len(extra) == 17, "Wrong additional annual reports")
    return extra


def select(keys, member, held, extra, latest, entries):
    original = [k for k in keys if k in held]
    update = extra.pop(keys[0], None)
    last = latest.pop(keys[0], None)
    require(bool(original) + bool(update) + bool(last) <= 1, "Duplicate source for annual document")
    if original:
        require(original == keys and member["status"] == ("both_verified" if len(keys) == 2 else "no_prior"),
                "Missing earlier annual receipt")
        group = "linked" if member["group"] == "linked" else "earlier"
        bodies = [held.pop(k) for k in keys]
        reports = [v[0] for v in bodies]
        if len(keys) == 1:
            return "no_prior", reports, None
        return group, reports, review(entries[keys[0]], entries[keys[1]], *bodies)
    require(member["status"] == "missing_both" and member["missing"] == keys and len(keys) == 2,
            "Unmatched additional annual report")
    if not last and not update:
        require(member["mapping"]["state"] == "not_member", "Missing annual pair with eligible membership")
        return "not_member", [], None
    require(member["mapping"]["state"] == "unique", "No unique member link")
    if update:
        aligned, papers, result, first = update
        require(aligned == keys and member["first"] == first and member["group"] == "other_issuer",
                "Changed additional annual pair")
        return "additional", papers, result
    require(last["keys"] == keys and last["form"] == FORM and last["first"] == member["first"]
            and member["group"] == "same_issuer" and last["cik"] == member["cik"]
            and last["comparison"]["old"] == last["comparison"]["new"]
            and all(not d["reading"]["gain"] and d["reading"]["original"] == d["reading"]["revised"]
                    for d in last["documents"]), "Annual navigation or membership changed")
    return "new", last["documents"], last["comparison"]["before"]


def confirm(row, result, papers, gap, ordered):
    require([r["input"] for r in papers] == [pin(d) for d in ordered] and
            all(r["accepted"] == d["accepted"] for r, d in zip(papers, ordered, strict=True)),
            "Original annual key, order or acceptance changed")
    a, b = ordered
    detail = result["details"]
    require(detail["form"] == FORM and detail["gap"] == gap and detail["source"] == pin(dict(current=a, candidates=[b]))
            and (not row["linked"] or row["linked_text"] == detail["flags"]["both_linked"]),
            "Different older comparison or annual timing")
    flags = detail["flags"]
    common = detail["status"] == "matched" and bool(flags["sole_registrant"])
    require(common == result["same"] and all(result[k] == (common and bool(flags[k+"_linked"]))
            for k in ("mdna", "risk", "both")) and result["both"] == (result["risk"] and result["mdna"]),
            "Different annual section requirements")


def inspect(*, progress=False):
    data, entries, _ = inventory()
    events = [v for v in data["records"] if v["form"] == FORM]
    ledger = previous(DIRECTORY, MEMBERSHIP)
    members = {r["source"]: r for r in ledger["records"] if r["form"] == FORM}
    addon = previous(ROOT / "linked-pairs", LATEST)
    notes = annual(data["issuers"], entries)
    latest = {r["keys"][0]: r for r in addon["records"] if r["form"] == FORM}
    require(notes == addon["amendments"][FORM] and pin(data) == ISSUERS and len(events) == len(members) == 173
            and len(latest) == 49 and len(notes) == 15, "Changed annual inventory or corrections")
    extra = supplements(entries)
    held = retained(entries, events, progress=progress)
    seen, receipts, records = set(), set(), []
    for event in events:
        member = members.pop(pin(event))
        keys = member["keys"]
        gap = check_date(event, member, entries)
        current = entries[keys[0]]
        amendments = clocks(keys, notes, current["accepted"])
        require(not seen.intersection(keys) and
                (keys[0] not in latest or latest[keys[0]]["amendments"] == amendments),
                "Changed amendment or repeated annual")
        seen.update(keys)
        group, papers, report = select(keys, member, held, extra, latest, entries)
        if report is not None:
            confirm(event, report, papers, gap, [entries[k] for k in keys])
        else:
            require(group in ("no_prior", "not_member") and all(d["input"] == k for d, k in zip(
                papers, keys[:len(papers)], strict=True)), "Missing annual without explanation")
        receipts.update(r["receipt"] for r in papers)
        records.append(dict(keys=keys, cik=member["cik"], group=group, mapping=member["mapping"]["state"],
                            member=pin(member), first=event["first"], gap=gap, original=pin(event),
                            comparison=report, documents=papers, amendments=amendments))
    require(not members and not held and not extra and not latest and len(seen) == 345
            and len(receipts) == 343 and len({entries[k]["url"] for k in seen}) == 345
            and sum(bool(r["comparison"]) for r in records) == 171, "Missing or repeated annual documents")
    return dict(inputs=SOURCES, host="quantitative", records=records, outcomes_examined=False, **GUARDS)


def describe(rows):
    pairs = [v for v in rows if v["comparison"]]
    results = [r["comparison"] for r in pairs]
    return dict(total=len(rows), originals=sum(len(r["documents"]) for r in rows), pairs=len(pairs),
                issuers=len({v["cik"] for v in pairs}), fiscal=Counter(r["details"]["status"] for r in results),
                same=sum(r["same"] for r in results), risk=sum(r["risk"] for r in results),
                mdna=sum(r["mdna"] for r in results), both=sum(r["both"] for r in results),
                both_issuers=len({v["cik"] for v in pairs if v["comparison"]["both"]}),
                amendments=sum(len(r["amendments"]) for r in rows),
                earlier_amendments=sum(n["before_current"] for r in rows for n in r["amendments"]))


def counts(data):
    rows = data["records"]
    return dict(all=describe(rows), unique=describe([v for v in rows if v["mapping"] == "unique"]),
                groups=Counter(v["group"] for v in rows), membership=Counter(v["mapping"] for v in rows))


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Changed year comparison")
    if save:
        path = ROOT / "complete-years" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Unverified retained years")
    return dict(proof=PROOF, counts=counts(doc), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
