"""Reconcile 514 original quarterly reports with current and historical receipt checks, offline."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from scripts.report_sec_periodic_linked_coverage import DIRECTORY, MEMBERSHIP
from scripts.report_sec_periodic_linked_pairs import (
    ARCHIVE, EARLIER, GUARDS, PROOF as NEW, ROOT, clocks, inventory, pin, previous, require, write_json,
)
from scripts.report_sec_periodic_quarterly_pairs import ISSUERS


PROOF = "334e28e9d5e81d372212ec3f6912652e7488cf1d340b3c25ba22a8dcf00c92ea"
SOURCES = [ISSUERS, MEMBERSHIP, EARLIER, NEW]
FORM = "10-Q"


def reconcile_clock(event, bar, prior, entries):
    keys = [event["report"], *event["older"]]
    current = entries[keys[0]]
    require(bar["source"] == prior["source"] == pin(event) and prior["keys"] == keys == bar["keys"]
            and event["cik"] == bar["cik"] == prior["cik"] == current["cik"]
            and prior["first"] == bar["first"] == event["first"]
            and event["form"] == bar["form"] == current["form"] == FORM and current["filed"].startswith("2024-")
            and current["accession"] == event["accession"] and len(keys) in (1, 2)
            and all(pin(entries[k]) == k for k in keys), "Different original or comparison clock")
    mapping = bar["mapping"]
    require(mapping["state"] in ("unique", "multi_class", "not_member", "unmapped")
            and bool(mapping["identity"]) == (mapping["state"] == "unique")
            and bar["review_needed"] == (mapping["state"] != "unique")
            and mapping["day"].startswith(f"2024-{event['first']:02d}-"), "Changed first membership")
    if len(keys) == 1:
        require(bar["status"] == "no_prior" and not prior["comparison"], "Wrong missing comparison")
        return None
    older = entries[keys[1]]
    gap = (date.fromisoformat(current["period"])-date.fromisoformat(older["period"])).days
    require(350 <= gap <= 380 and older["cik"] == event["cik"] and older["form"] == FORM
            and older["url"] != current["url"] and older["accession"] != current["accession"]
            and older["filed"] < current["filed"]
            and datetime.fromisoformat(older["accepted"]) < datetime.fromisoformat(current["accepted"]),
            "Invalid prior period or filing order")
    return gap


def choose(prior, bar, addition):
    keys = prior["keys"]
    require(prior["observed"] in ([], keys) and bool(prior["comparison"]) ==
            (len(keys) == 2 and bool(prior["observed"])), "Partial earlier comparison")
    if addition is not None:
        require(bar["group"] == "same_issuer" and bar["status"] == "missing_both"
                and bar["mapping"]["state"] == "unique" and bar["missing"] == keys
                and prior["group"] == "missing" and not prior["observed"] and addition["form"] == FORM
                and len(keys) == 2 and all(addition[k] == prior[k] for k in ("keys", "cik", "first", "amendments"))
                and [v["input"] for v in addition["documents"]] == keys
                and addition["comparison"]["sections"] == [pin(v["reading"]) for v in addition["documents"]],
                "Mismatched new quarterly comparison")
        return "new", keys, addition["comparison"]
    if prior["comparison"]:
        require(bar["status"] == ("missing_both" if prior["group"] == "additional" else "both_verified"),
                "Changed prior observation")
        return prior["group"], keys, prior["comparison"]
    if len(keys) == 1:
        return "no_prior", prior["observed"], None
    state = bar["mapping"]["state"]
    require(not prior["observed"] and bar["status"] == "missing_both" and bar["missing"] == keys
            and state in ("multi_class", "not_member", "unmapped"), "Missing comparable pair")
    return state, [], None


def validate(result, current, previous_doc, gap):
    report = result["before"]
    detail = report["details"]
    flags = detail["flags"]
    require(detail["source"] == pin(dict(current=current, candidates=[previous_doc])) and detail["form"] == FORM
            and detail["gap"] == gap and len(result["lengths"]) == len(result["sections"]) == 2
            and report["same"] == bool(detail["status"] == "matched" and flags["sole_registrant"])
            and report["mdna"] == bool(report["same"] and flags["mdna_linked"]), "Changed fiscal comparison")
    old, new = result["old"], result["new"]
    require(old["risk"] == report["risk"] and old["both"] == report["both"]
            and len(old["links"]) == len(new["links"]) == 2 and all(not a or b for a, b in zip(
                old["links"], new["links"], strict=True)), "Changed baseline or lost original link")
    for reading in (old, new):
        long = bool(flags["risk_long"]) and all(reading["links"])
        require(reading["qualified"] == long and reading["risk"] == (long and report["same"])
                and reading["both"] == (long and report["mdna"]), "Invalid paired measurement")


def inspect():
    data, entries, notes = inventory()
    prior = previous(ARCHIVE / "quarterly-pairs", EARLIER)
    new = previous(ROOT / "linked-pairs", NEW)
    ledger = previous(DIRECTORY, MEMBERSHIP)
    members = {r["source"]: r for r in ledger["records"] if r["form"] == FORM}
    more = {r["keys"][0]: r for r in new["records"] if r["form"] == FORM}
    history = [r for r in data["records"] if r["form"] == FORM]
    require(pin(data) == ISSUERS and notes == prior["amendments"] == new["amendments"][FORM]
            and len(members) == len(history) == 514 and len(more) == 323, "Changed quarterly inventories")
    seen, held, records = set(), set(), []
    for event, original in zip(history, prior["records"], strict=True):
        bar = members.pop(pin(event))
        keys = original["keys"]
        gap = reconcile_clock(event, bar, original, entries)
        current = entries[keys[0]]
        addition = more.pop(keys[0], None)
        group, observed, result = choose(original, bar, addition)
        amendments = clocks(keys, notes, current["accepted"])
        require(original["amendments"] == amendments and not seen.intersection(keys)
                and bool(result) == (len(observed) == 2), "Duplicate filing or altered amendment")
        seen.update(keys)
        held.update(observed)
        if result:
            validate(result, current, entries[keys[1]], gap)
        records.append(dict(keys=keys, cik=event["cik"], first=event["first"], period=current["period"],
                            accepted=current["accepted"], gap=gap, mapping=bar["mapping"]["state"],
                            membership=pin(bar), prior=pin(original), later=pin(addition) if addition else None,
                            comparison=result, observed=observed, group=group, amendments=amendments))
    require(not members and not more and len(seen) == len({entries[k]["url"] for k in seen}) == 1025
            and len(held) == 1005 and sum(bool(v["comparison"]) for v in records) == 502
            and len({r["cik"] for r in records}) == 172, "Incomplete quarterly review")
    return dict(host="quantitative", inputs=SOURCES, records=records, outcomes_examined=False, **GUARDS)


def counts(doc):
    def describe(rows):
        pairs = [r for r in rows if r["comparison"]]
        results = [r["comparison"] for r in pairs]
        prior = [r for r in pairs if any(n["before_current"] for n in r["amendments"])]
        return dict(rows=len(rows), docs=sum(len(r["observed"]) for r in rows), pairs=len(pairs),
                    issuers=len({r["cik"] for r in pairs}), fiscal=Counter(v["before"]["details"]["status"] for v in results),
                    same=sum(v["before"]["same"] for v in results), mdna=sum(v["before"]["mdna"] for v in results),
                    long=sum(v["before"]["details"]["flags"]["risk_long"] for v in results),
                    old_risk=sum(v["old"]["risk"] for v in results), risk=sum(v["new"]["risk"] for v in results),
                    old_both=sum(v["old"]["both"] for v in results), both=sum(v["new"]["both"] for v in results),
                    earlier=len(prior), earlier_risk=sum(v["comparison"]["new"]["risk"] for v in prior),
                    risk_issuers=len({r["cik"] for r in pairs if r["comparison"]["new"]["risk"]}),
                    joint_issuers=len({r["cik"] for r in pairs if r["comparison"]["new"]["both"]}))
    rows = doc["records"]
    return dict(all=describe(rows), unique=describe([r for r in rows if r["mapping"] == "unique"]),
                groups=Counter(r["group"] for r in rows), mapping=Counter(r["mapping"] for r in rows))


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Changed coverage of original quarters")
    if save:
        path = ROOT / "complete-quarters" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Unverified quarterly comparison")
    return dict(proof=PROOF, counts=counts(doc), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
