"""Independently pin the earlier Honeywell common-stock statement before reading the subsequent 10-Q."""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json

from deepstock.data.store import DataStore
from scripts.capture_sec_periodic_pairs import OUTPUT, pin, receipt
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_exhibit_only import require
from scripts.report_sec_incomplete_earlier import EARLY_SINGLE, PROOF
from scripts.report_sec_primary_windows import locked
from scripts.report_sec_prior_metadata import LOCKS, eligible
from scripts.report_sec_prior_readings import statement_check
from scripts.sec_assuming_dilution import DATES, ISSUER, compare, verify

EARLIER = "1314d66bccd631f1dfc7dd49bab10c11caa5a66f5d3404f243f10ca380d6e190"
INDEX = 149


def pick(packet):
    rows = [r for r in packet["records"] if r["i"] == INDEX]
    require(len(rows) == 1 and int(rows[0]["cik"]) == ISSUER, "Changed issuer or event")
    return rows[0]


def earlier(output):
    saved = locked(output / "incomplete-earlier", EARLY_SINGLE)
    first = locked(output / "exhibit-incomplete", PROOF)
    row, entry = pick(saved), pick(first)
    require(saved["sources"][0] == PROOF and not saved["current_periodic_inputs"] and not saved["outcomes_examined"]
            and not first["periodic_inputs"] and row["accession"] == entry["accession"] == "0000773840-24-000081"
            and row["acceptance"] == entry["acceptance"] and len(row["comparisons"]) == 1, "Changed inputs")
    view, old = entry["checks"]["10-Q"], row["comparisons"][0]
    lookup = old["metadata"]
    require(view["rule"] == "assuming" and view["paired"] and pin(view) == old["evidence"]
            and old["visible"] and old["status"] == "statement" and old["reasons"] == ["statement"]
            and old["values"] == {"basic": "same", "diluted": "same"} and old["form"] == "10-Q"
            and [old["end"], old["latest"]] == DATES and lookup["status"] == "unique"
            and not lookup["amendments"] and len(lookup["originals"]) == 1, "Changed original veto")
    source = lookup["originals"][0]
    accepted = datetime.fromisoformat(row["acceptance"])
    require(pin(source) == old["key"] and source["period"] == old["end"]
            and source["accession"] == "0000773840-23-000073" and eligible(datetime.fromisoformat(source["accepted"]),
                    date.fromisoformat(source["filed"]), accepted), "Different original filing or cutoff")
    raw, ref = receipt(output, DataStore(output), source)
    original = dict(statement_check(raw, source), original=pin(ref))
    require(original == saved["files"][old["key"]] and datetime.fromisoformat(ref["observed_at"]) > accepted,
            "Changed earlier filing, observation or literal positions")
    parsed, tree, facts = verify(raw, source)
    review = compare(parsed, tree, facts, source, view["prior"])
    require(review["retained"] == original["table"] and parsed["facts"] == original["terms"]
            and parsed["identity"] == original["header"] and review["column"] == 4, "Original reading changed")
    return dict(i=INDEX, cik=ISSUER, sources=[EARLY_SINGLE, PROOF], accession=row["accession"],
                accepted=row["acceptance"], filing=source, exhibit=pin(view), receipt=pin(ref), body=ref["body_sha256"],
                original=pin(original), primary=parsed, comparison=review, outcomes_examined=False, **LOCKS)


def report(output=OUTPUT, *, save=False):
    data = earlier(output)
    require(pin(data) == EARLIER, "Changed prior-only reading")
    return dict(proof=preserve(output, "assuming-earlier", data, save=save), amounts=2,
                table=data["primary"]["table"], retained_veto=True, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
