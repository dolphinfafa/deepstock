"""Join frozen primary and attachment checks to pre-existing filing and publication clocks, offline."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json
import re

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, pin
from scripts.report_sec_cutoff_margins import LAG, RESULT, measure, packet, require, span
from scripts.report_sec_exhibit_alignment import ALIGNMENT, WINDOWS, evidence
from scripts.report_sec_exhibit_only import FORMS, KINDS, PROOF as EXHIBITS, token
from scripts.report_sec_primary_issuers import PROOF as PRIMARY
from scripts.report_sec_publisher_times import DOCS, READING, SOURCE, VALUES, public
from scripts.report_sec_release_window import comparison


def locked(path, key):
    data = json.loads((path / (key + ".json")).read_bytes())
    require(pin(data) == key and not data["historical_delivery_verified"] and not data["strategy_input_approved"]
            and data["holdout_locked"] and data["trials_run"] == 0, "Unexpected private source")
    return data


def public_fields(row, view):
    if row["reading"] == "incomplete":
        require(not any(row[k] for k in VALUES), "Partial release cannot supply a complete pair")
        return False
    require(row["reading"] == "signed" and view["paired"], "Unsupported comparison")
    for key, label, end in (("main", "", "end"), ("prior", "prior_", "prior_end")):
        cells = view[key]
        require(len(cells) == 2 and {r["kind"] for r in cells} == set(KINDS), "Missing GAAP concept")
        for cell in cells:
            signed = row[label + cell["kind"]]
            require(cell["form"] == row["form"] and cell["end"] == row[end] and re.fullmatch(r"-?\d+\.\d{2}", signed)
                    and token(signed) == cell["amount"], "Different signed release or fiscal column")
    return True


def intersect(sec, release, periodic):
    require(sec[0] == sec[1] > 0 and 0 <= release[0] < release[1] and release[1] - release[0] == 60,
            "Wrong SEC bound or printed minute")
    combined = [min(limit, sec[0]) for limit in release]
    if periodic is not None:
        require(periodic[0] == periodic[1] > 0, "Unsupported periodic bound")
    which = "sec" if sec[0] <= release[0] else "publication" if sec[0] > release[1] else "overlap"
    return combined, which, None if periodic is None else [min(limit, periodic[0]) for limit in combined]


def evaluate(i, root, raw, match, old, current, page):
    require(i == root["i"] == raw["i"] == match["index"] == old["i"] == current["i"]
            and root["accession"] == raw["accession"] == old["accession"] and root["primary"] == raw["primary"]
            and root["cik"] == raw["cik"] == match["cik"] and root["links"].keys() == raw["documents"].keys()
            and current["initial"] == pin(old) and current["possible"] == match["possible"]
            and bool(current["joint"]) == match["joint"], "Changed primary, cutoff or event order")
    accepted = datetime.fromisoformat(raw["acceptance"])
    day = date.fromisoformat(old["day"])
    cutoff = sessions.decision_cutoff(day)
    sec = max(sessions.sec_public_at(accepted, "8-K"), accepted + LAG)
    require(old["sec"] == span(cutoff, sec) and sessions.assign_session(sec)[0] == day, "Changed original decision")
    pairs = {}
    for form in FORMS:
        check = raw["checks"][form]
        if not check["paired"]:
            continue
        versions = {cell["version"] for k in ("main", "prior") for cell in check[k]}
        require(len(versions) == 1 and form in match["readings"], "Incompatible original exhibit")
        link = root["links"][next(iter(versions))]
        pairs[form] = dict(direct=link["direct"], visible=link["visible"], compared=match["readings"][form]["status"])
    require(pairs.keys() == match["readings"].keys() and bool(page) == match["earlier_37"],
            "Changed comparison population")
    result = dict(i=i, cik=root["cik"], accession=root["accession"], status=root["status"], single=root["single"],
                  label=root["item"] == [True, True], forms=pairs, durations=len(pairs), sec=old["sec"],
                  eligible_39=match["earlier_39"], eligible_37=match["earlier_37"], joint=match["four"],
                  possible=match["joint"], signed=False, timed=False, shared=None, order=None, three=None)
    if not page:
        return result
    require(int(page["index"]) == i and root["accession"] == page["accession"]
            and page["form"] in pairs and old["source"] == pin(page), "Different public registration")
    result["signed"] = public_fields(page, raw["checks"][page["form"]])
    times = comparison(page, accepted, day)
    require(bool(times["bounds"]) == old["timed"], "Changed public minute")
    result["timed"] = old["timed"]
    if not (result["timed"] and result["signed"]):
        return result
    first = datetime.fromisoformat(times["begin"]) + LAG
    last = datetime.fromisoformat(times["stop_exclusive"]) + LAG
    require(span(cutoff, first, last) == old["release"], "Different release bounds")
    combined, which, three = intersect(old["sec"], old["release"], current["periodic"])
    require(combined == span(cutoff, first, last, sec) and three == current["joint"], "Wrong shared interval")
    result.update(shared=combined, order=which, three=three)
    return result


def inspect(output):
    issuers = locked(output / "primary-issuers", PRIMARY)
    readings = locked(output / "exhibit-only", EXHIBITS)
    matches = locked(output / "exhibit-alignment", ALIGNMENT)
    require(not issuers["periodic_inputs"] and not issuers["exhibit_inputs"] and not readings["periodic_inputs"],
            "Dependent primary readings")
    initial, filing = packet(), evidence(output)
    require(pin(initial) == RESULT and pin(filing) == WINDOWS, "Different fixed timing inputs")
    pages = public(DOCS / SOURCE)
    rows = [evaluate(i, *args, pages.get(i)) for i, args in enumerate(zip(
        issuers["records"], readings["events"], matches["records"], initial["records"], filing["records"], strict=True))]
    require(len(rows) == 200 and sum(bool(r["forms"]) for r in rows) == 44
            and sum(r["durations"] for r in rows) == 57 and sum(r["eligible_39"] for r in rows) == 39
            and sum(r["eligible_37"] for r in rows) == 37 and sum(r["joint"] for r in rows) == 4,
            "Different retrospective populations")
    return dict(records=rows, sources=[PRIMARY, EXHIBITS, ALIGNMENT, RESULT, WINDOWS, READING],
                trials_run=0, strategy_input_approved=False, historical_delivery_verified=False,
                timing_adjustments=0, holdout_locked=True)


def profile(rows):
    pairs = [(r, v) for r in rows for v in r["forms"].values()]
    return dict(events=len(rows), issuers=len({r["cik"] for r in rows}), status=Counter(r["status"] for r in rows),
                single=sum(r["single"] for r in rows), multi_period=sum(r["durations"] > 1 for r in rows),
                item=sum(r["label"] for r in rows), pairs=len(pairs), direct=sum(v["direct"] for _, v in pairs),
                visible=sum(v["visible"] for _, v in pairs), possible=sum(r["possible"] for r in rows),
                states=Counter((r["status"] + "_" + v["compared"]) for r, v in pairs),
                sec=measure(rows, "sec"), signed=sum(r["signed"] for r in rows), timed=sum(r["timed"] for r in rows),
                shared=measure(rows, "shared"), order=Counter(r["order"] for r in rows if r["order"]),
                three=measure(rows, "three"), shortened=sum(bool(r["three"]) and r["three"] != r["shared"] for r in rows))


def summary(data):
    rows = data["records"]
    return dict(proof=pin(data), all=profile(rows), paired=profile([r for r in rows if r["durations"]]),
                compared=profile([r for r in rows if r["eligible_39"]]),
                full=profile([r for r in rows if r["eligible_37"]]), both=profile([r for r in rows if r["shared"]]),
                trials_run=0, timing_adjustments=0, historical_delivery_verified=False,
                strategy_input_approved=False, holdout_locked=True)


PROOF = "5435a6bda6abc4a1bf7f8aacb9368f91197d3e0b3e101744a7b724f76607d414"


def report(output=OUTPUT, *, save=False):
    data = inspect(output)
    require(pin(data) == PROOF, "Different registered coverage")
    if save:
        path = output / "primary-windows" / (PROOF + ".json")
        if not path.exists():
            write_json(path, data)
        require(json.loads(path.read_bytes()) == data, "Changed primary window register")
    return summary(data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
