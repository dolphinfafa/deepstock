"""Recheck the independent SEC earlier-only register against later statements, retaining failures and date vetoes."""
from __future__ import annotations

import argparse
from datetime import datetime
import json

from deepstock.data.store import DataStore
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_exhibit_alignment import ALIGNMENT, result
from scripts.report_sec_exhibit_history import fixed, period_support
from scripts.report_sec_exhibit_only import PROOF as EXHIBITS, redacted, require
from scripts.report_sec_incomplete_earlier import EARLY_SINGLE, PROOF, selection
from scripts.report_sec_markup_alignment import reconcile, summarize, support
from scripts.report_sec_primary_windows import PROOF as WINDOWS, locked


COMPARISON = "537e3e9f00a451249b3a5fc925d4bc5f1609c4034521d78cb462f80533241fdf"
SAFETY = dict(selection_changes=0, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False,
              historical_delivery_verified=False, trials_run=0)


def compare(form, view, row, pair, eps):
    """Verify the two original basic locations and the separate attested caption. Never augment the old cells."""
    version = view["version"]
    require(view["paired"] and view["current"] == view["earlier"] == "verified" and not view["strict"]
            and view["rule"] in {"assuming", "spacing", "conversions"}, "Missing exhibit attestations")
    same = bool(row["source"] and row["source"]["version"] == version)
    original = [dict(c, version=version) for c in row["cells"] if c["form"] == form]
    places = [view["main"][0], view["prior"][0]]
    if same:
        require(redacted(original) == view["earlier_cells"] and len(original) == 2
                and all(c in view["earlier_cells"] for c in places), "Changed basic positions")
    for a, b in (view["main"], view["prior"]):
        require(a["version"] == b["version"] == version and a["form"] == b["form"] == form
                and a["kind"] == "basic" and b["kind"] == "diluted" and a["end"] == b["end"]
                and a["column"] == b["column"] and a["row"] < b["row"]
                and a["table"] == b["table"] == view["table"], "Competing position in attachment")
    end, before = places[0]["end"], places[1]["end"]
    current, old = pair["current"], pair["candidates"]
    check = dict(form=form, end=end, before=before, strict=False, lag=view["lag_days"], previous_attachment=same,
                 current_end=None, earlier_end=None, links=False, supplement=same, single=False, values={},
                 status="no_report")
    if not current:
        return check
    check["current_end"] = current["period"] == end
    if current["form"] != form or not check["current_end"]:
        return dict(check, status="other_duration" if current["form"] != form else "other_end")
    check["values"]["current"] = result(view["main"], eps, "current")
    if len(old) != 1 or old[0]["period"] != before:
        return dict(check, status="no_earlier" if len(old) != 1 else "other_prior", earlier_end=False)
    check.update(earlier_end=True, single=eps["all_single"])
    for role in ("prior", "copy"):
        check["values"][role] = result(view["prior"], eps, role)
    verdicts = {v for values in check["values"].values() for v in values.values()}
    check["status"] = ("multiple_issuers" if not check["single"] else "different" if "different" in verdicts
                       else "matched" if verdicts == {"same"} else "unresolved")
    return check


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
                    and reading["supplement"] and valid["complete"])
    return dict(reading, earlier=item["status"], earlier_key=pin(item), structure=valid, eligible=eligible)


def measure(output):
    earlier = locked(output / "incomplete-earlier", EARLY_SINGLE)
    review = locked(output / "exhibit-incomplete", PROOF)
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
    require(len(rows) == 3 and len({r["i"] for r in rows}) == 3
            and all(sum(r["eligible"] for r in rows if r["i"] == e["i"]) <= 1 for e in events),
            "Duplicate comparison or accounting eligibility")
    return dict(records=rows, sources=[EARLY_SINGLE, PROOF, ALIGNMENT, WINDOWS], **SAFETY)


def report(output=OUTPUT, *, save=False):
    packet = measure(output)
    require(pin(packet) == COMPARISON, "Changed retrospective evidence")
    return dict(proof=preserve(output, "incomplete-alignment", packet, save=save),
                **summarize(packet["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
