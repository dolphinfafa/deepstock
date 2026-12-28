"""Reconcile annual and quarterly issuer dependence and dated amendments, with no outcome data."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json

from scripts.report_sec_periodic_complete_quarters import PROOF as QUARTERS
from scripts.report_sec_periodic_complete_years import PROOF as YEARS
from scripts.report_sec_periodic_linked_pairs import (
    GUARDS, ROOT, SOURCE, annual, clocks, inventory, pin, previous, require, write_json,
)
from scripts.report_sec_periodic_quarterly_pairs import ISSUERS


PROOF = "89aee650a0c222ab3732abce3cfeac3dbdee8f622e2796292aaead81856c5df0"
REVIEW = {
    "0000007084-23-000033": ("10-Q/A", 7084, "adm-20230630.htm", "tagging_item_5"),
    "0000072971-23-000142": ("10-Q/A", 72971, "wfc-20230630.htm", "cover_shares"),
    "0001156039-23-000102": ("10-Q/A", 1156039, "elv-20230630.htm", "tagging_item_5"),
    "0000950170-23-062425": ("10-Q/A", 1725057, "cday-20230630.htm", "controls_item_4"),
    "0000950170-23-062419": ("10-Q/A", 1725057, "cday-20230331.htm", "controls_item_4"),
    "0001618921-23-000106": ("10-K/A", 1618921, "wba-20230831.htm", "investee_statements_item_15"),
    "0000950170-23-062413": ("10-K/A", 1725057, "cday-20221231.htm", "controls_items_8_9a"),
}
SOURCES = [ISSUERS, YEARS, QUARTERS, pin(REVIEW)]


def verify_note(row, amended, previous_doc, current):
    form, cik, document, role = REVIEW[row["accession"]]
    require(pin(row) == amended["source"] and pin(previous_doc) == amended["original"]
            and current["cik"] == previous_doc["cik"] == amended["cik"] == cik == int(row["cik"])
            and previous_doc["period"] == row["report_date"] and document == row["primary_document"]
            and form == row["form"] == current["form"]+"/A" == previous_doc["form"]+"/A"
            and row["accession"] not in (previous_doc["accession"], current["accession"])
            and datetime.fromisoformat(previous_doc["accepted"]) < datetime.fromisoformat(amended["accepted"])
            < datetime.fromisoformat(current["accepted"]), "Different amendment identity or timing")
    return dict(source=pin(amended), key=amended["original"], accepted=amended["accepted"], role=role,
                accession=row["accession"], amended_text_substituted=False)


def annotated(keys, entries, amendments, linked):
    current = entries[keys[0]]
    require(clocks(keys, amendments, current["accepted"]) == linked, "Changed amendments")
    found = []
    for reference in linked:
        if not reference["before_current"]:
            continue
        require(reference["position"] == 1 and len(keys) == 2, "Prior change without prior original")
        match, = [x for x in amendments if pin(x) == reference["source"]]
        path = SOURCE / "submissions" / (str(current["cik"])+".json")
        row, = [x for x in json.loads(path.read_bytes())["rows"] if pin(x) == match["source"]]
        found.append(verify_note(row, match, entries[keys[1]], current))
    return found


def indicators(form, comparison):
    require(form in ("10-Q", "10-K"), "Unexpected report type")
    if comparison is None:
        return None
    base = comparison["before"] if form == "10-Q" else comparison
    reviewed = comparison["new"] if form == "10-Q" else comparison
    require(all(not base[k] or reviewed[k] for k in ("risk", "both"))
            and reviewed["both"] == (base["mdna"] and reviewed["risk"])
            and base["both"] == (base["mdna"] and base["risk"]), "Changed section requirement")
    return dict(same=base["same"], mdna=base["mdna"], prior_risk=base["risk"], prior_both=base["both"],
                risk=reviewed["risk"], both=reviewed["both"])


def inspect():
    data, entries, quarterly = inventory()
    years = previous(ROOT / "complete-years", YEARS)
    quarters = previous(ROOT / "complete-quarters", QUARTERS)
    notes = {"10-Q": quarterly, "10-K": annual(data["issuers"], entries)}
    indexed = {row["keys"][0]: (kind, row) for kind, group in [("10-Q", quarters), ("10-K", years)]
               for row in group["records"]}
    require(len(indexed) == len(data["records"]) == 687 and pin(data) == ISSUERS,
            "Incomplete annual or quarterly inventory")
    seen, actual, records = set(), set(), []
    for event in data["records"]:
        form, row = indexed.pop(event["report"])
        keys = row["keys"]
        old = row["observed"] if form == "10-Q" else [value["input"] for value in row["documents"]]
        require(keys == [event["report"], *event["older"]] and row["cik"] == event["cik"]
                and row["first"] == event["first"] and form == event["form"] and old in ([], keys)
                and not seen.intersection(keys) and all(pin(entries[k]) == k and entries[k]["form"] == form
                for k in keys), "Changed original issuer, month or document")
        seen.update(keys)
        actual.update(old)
        tags = indicators(form, row["comparison"])
        require(bool(tags) == (len(old) == 2), "Unverified pair")
        amendments = annotated(keys, entries, notes[form], row["amendments"])
        records.append(dict(cik=row["cik"], form=form, first=row["first"], origin=pin(event), source=pin(row),
                            membership=row["mapping"], keys=keys, observed=old, status=tags, earlier=amendments,
                            references=row["amendments"]))
    earlier = [a["accession"] for r in records for a in r["earlier"]]
    require(len(actual) == 1348 and len(seen) == 1370 and len({r["cik"] for r in records}) == 174
            and set(earlier) == REVIEW.keys() and len(earlier) == 7, "Unexpected periods or earlier changes")
    return dict(inputs=SOURCES, host="quantitative", records=records, outcomes_examined=False, **GUARDS)


def overlap(rows, mark):
    annual, quarterly = set(), set()
    for row in rows:
        value = row["status"]
        if value and (mark is None or value[mark]):
            (annual if row["form"] == "10-K" else quarterly).add(row["cik"])
    return dict(year=len(annual), quarter=len(quarterly), both=len(annual & quarterly),
                either=len(annual | quarterly), observed=len({r["cik"] for r in rows}))


def describe(rows):
    return {(k or "paired"): overlap(rows, k) for k in (None, "same", "prior_risk", "risk", "mdna",
                                                         "prior_both", "both")}


def counts(doc):
    rows = doc["records"]
    return dict(all=describe(rows), unique=describe([r for r in rows if r["membership"] == "unique"]),
                notes=Counter(a["role"] for r in rows for a in r["earlier"]))


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Different annual or quarterly issuer support")
    if save:
        output = ROOT / "issuer-comparisons" / (PROOF+".json")
        if not output.exists():
            write_json(output, doc)
        require(previous(output.parent, PROOF) == doc, "Unverified issuer coverage")
    return dict(proof=PROOF, counts=counts(doc), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
