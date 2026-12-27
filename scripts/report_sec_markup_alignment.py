"""Recheck the independent SEC earlier-only register against later statements, retaining failures and date vetoes."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from deepstock.data.store import DataStore
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_exhibit_alignment import ALIGNMENT, compare
from scripts.report_sec_exhibit_history import fixed, period_support
from scripts.report_sec_exhibit_only import PROOF as EXHIBITS, require
from scripts.report_sec_markup_earlier import EARLY_MARKUP, PROOF, selection
from scripts.report_sec_primary_windows import PROOF as WINDOWS, locked


COMPARISON = "7df31f7a14c29dd8aad54b2e59836515a03b1838007f6dd5f9d708839bda40ba"
SAFETY = dict(selection_changes=0, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False,
              historical_delivery_verified=False, trials_run=0)


def reconcile(basis, item):
    require(all(item[k] == v for k, v in basis.items() if k != "values") and not basis["strict"],
            "Changed earlier locations")
    if "reasons" in item:
        require(item["values"].keys() == basis["values"].keys()
                and set(item["values"].values()) <= {"same", "different", "unverified"}
                and item["metadata"]["status"] == "unique"
                and (item["status"] == "verified") == (not item["reasons"] and set(item["values"].values()) == {"same"}),
                "Missing or changed earlier verdict")
    else:
        require(item["values"] == basis["values"] and item["status"] != "verified", "Unconfirmed earlier statement")


def support(proof):
    require(proof["current"]["digest"] == proof["copy"]["digest"]
            and proof["prior"]["digest"] != proof["current"]["digest"], "Wrong statement versions")
    tables = set(proof["copy"]["statement"]) & set(proof["current"]["statement"])
    same = bool(proof["prior"]["start"] and proof["prior"]["start"] == proof["copy"]["start"])
    valid = bool(proof["current"]["start"] and tables and same and proof["prior"]["statement"])
    return dict(common=sorted(tables), same_start=same, versions=proof, complete=valid)


def check(output, store, earlier, view, lag, item, issued, pair, facts, filings):
    form = item["form"]
    require(view["paired"] and pin(view) == item["evidence"] and item["version"] == view["version"]
            and view["end"] == item["latest"] and all(c["end"] == item["end"] for c in view["prior"])
            and not view["strict"] and issued["form"] == facts["form"], "Different accounting terms")
    reading = compare(form, dict(view, lag_days=lag), issued, pair, facts)
    valid = dict(complete=False)
    if reading["earlier_end"]:
        current, old = pair["current"], pair["candidates"][0]
        require(old["cik"] == current["cik"] and int(old["cik"]) == int(issued["cik"])
                and old["form"] == current["form"] == facts["form"] == form
                and old["period"] < current["period"] == issued["period"]
                and old["accepted"] < current["accepted"] == issued["periodic_accepted"]
                and current["filed"] == issued["filed"], "Different signed statement issuer or dates")
        if item["status"] == "verified":
            require(pin(old) == item["key"] and pin(old) in earlier["files"] and not item["metadata"]["amendments"]
                    and item["metadata"]["originals"] == [old], "Different earlier filing or amendment")
        versions = period_support(output, store, current, facts, filings, {"current": view["end"], "copy": item["end"]})
        versions.update(period_support(output, store, old, facts, filings, {"prior": item["end"]}))
        valid = support(versions)
    eligible = bool(reading["status"] == "matched" and item["status"] == "verified"
                    and reading["links"] and valid["complete"])
    return dict(reading, earlier=item["status"], earlier_key=pin(item), structure=valid, eligible=eligible)


def measure(output):
    earlier = locked(output / "markup-earlier", EARLY_MARKUP)
    review = locked(output / "markup-review", PROOF)
    initial = locked(output / "exhibit-only", EXHIBITS)
    subjects = {r["i"]: r for r in review["records"]}
    events = selection(output)
    require(earlier["sources"][:2] == [PROOF, EXHIBITS] and not earlier["current_periodic_inputs"]
            and not earlier["outcomes_examined"] and not review["periodic_inputs"], "Earlier registration required")
    _, original, statements = fixed(output)
    old = locked(output / "exhibit-alignment", ALIGNMENT)
    timing = locked(output / "primary-windows", WINDOWS)
    pairs = list(frozen())
    rows, store = [], DataStore(output)
    for event, register in zip(events, earlier["records"], strict=True):
        i = event["i"]
        require(all(register[k] == v for k, v in event.items() if k != "comparisons"), "Wrong earlier event")
        issued, facts, pair = original[i], statements["events"][i], pairs[i]
        prior, control, base = old["records"][i], timing["records"][i], initial["events"][i]
        require(i == issued["index"] == facts["index"] == pair["index"] == prior["index"] == control["i"] == base["i"]
                and event["accession"] == issued["accession"] == control["accession"] == base["accession"]
                and event["cik"] == int(issued["cik"]) == int(prior["cik"]) == int(control["cik"])
                and datetime.fromisoformat(event["acceptance"]) == datetime.fromisoformat(issued["accepted"])
                and prior["four"] == control["joint"] and not event["previous"] and not prior["readings"]
                and not prior["earlier_37"], "Different issuer, filing time or original overlap")
        for basis, item in zip(event["comparisons"], register["comparisons"], strict=True):
            reconcile(basis, item)
            form = item["form"]
            require(form not in control["forms"], "Already adjudicated accounting period")
            view = subjects[i]["checks"][form]
            result = check(output, store, earlier, view, base["checks"][form]["lag_days"], item, issued,
                           pair, facts, statements["terms"])
            rows.append(dict(i=i, cik=event["cik"], sec=control["sec"], possible=prior["possible"],
                             joint=prior["joint"], **result))
    require(len(rows) == 9 and len({r["i"] for r in rows}) == 6
            and all(sum(r["eligible"] for r in rows if r["i"] == e["i"]) <= 1 for e in events),
            "Duplicate comparison or accounting eligibility")
    return dict(records=rows, sources=[EARLY_MARKUP, PROOF, ALIGNMENT, WINDOWS], **SAFETY)


def summarize(rows):
    joint = [r for r in rows if r["eligible"]]
    return dict(events=len({r["i"] for r in rows}), terms=len(rows), status=Counter(r["status"] for r in rows),
                earlier=Counter(r["earlier"] + "/" + r["status"] for r in rows),
                amounts=Counter(v for r in rows for x in r["values"].values() for v in x.values()),
                same_file=sum(r["previous_attachment"] for r in rows), cells=sum(r["links"] for r in rows),
                structural=sum(r["structure"]["complete"] for r in rows),
                confirmed=[r["i"] for r in joint], issuers=len({r["cik"] for r in joint}),
                forms=Counter(r["form"] for r in joint), possible=sum(r["possible"] for r in joint),
                joint=sum(r["joint"] for r in joint))


def report(output=OUTPUT, *, save=False):
    packet = measure(output)
    require(pin(packet) == COMPARISON, "Changed retrospective evidence")
    return dict(proof=preserve(output, "markup-alignment", packet, save=save),
                **summarize(packet["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
