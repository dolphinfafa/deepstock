"""After freezing earlier-only observations, reconcile against the existing later accounting and timing audit."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from deepstock.data.store import write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, pin
from scripts.report_sec_primary_windows import PROOF as WINDOWS, locked
from scripts.report_sec_prior_metadata import EARLIER, LAG, require
from scripts.report_sec_prior_readings import READINGS

CONTROL = "9f73624730c5454cd7b5b8c73b2bf1880df2e64f74f8629da61f68dcaab2b6a0"


def reconcile(entry, later, initial):
    require(entry["i"] == later["i"] == initial["i"] and int(later["cik"]) == entry["cik"] == initial["cik"]
            and later["accession"] == initial["accession"] and later["single"] == entry["single"],
            "Different assessment order")
    base = [v for v in entry["comparisons"] if v["group"] == "original"]
    extra = [v for v in entry["comparisons"] if v["group"] == "repeat"]
    require(len(base) == later["durations"] == len(later["forms"])
            and {r["form"] for r in base} == later["forms"].keys() and not (base and extra),
            "Retrospective selection changed")
    matched, skips = [], []
    accepted = datetime.fromisoformat(initial["acceptance"])
    for data, early in zip(entry["comparisons"], initial["comparisons"], strict=True):
        require([data[k] for k in ("form", "group", "latest", "end")] ==
                [early[k] for k in ("form", "group", "latest", "end")], "Changed period or duration")
        if data["group"] == "repeat":
            continue
        if data["status"] == "missing":
            skips.append(data["form"])
        if data["status"] != "verified":
            continue
        original, = early["originals"]
        received = datetime.fromisoformat(original["accepted"])
        gap = (accepted - received - LAG).total_seconds()
        require(gap > 0 and pin(original) == data["key"], "Unlinked earlier filing")
        matched.append(dict(form=data["form"], margin=int(gap), strict=data["strict"],
                            end=data["end"], age=(date.fromisoformat(data["latest"]) -
                                                  date.fromisoformat(data["end"])).days))
    return dict(i=entry["i"], matched=matched, repeat=[v["status"] for v in extra],
                missing=skips, durations=len(base), confirmed=later["eligible_39"], full=later["eligible_37"],
                timed=later["signed"] and later["timed"], joint=later["joint"], sec=later["sec"],
                shared=later["shared"], three=later["three"])


def inspect(output):
    rows = locked(output / "exhibit-earlier-readings", READINGS)
    earlier = locked(output / "exhibit-earlier", EARLIER)
    later = locked(output / "primary-windows", WINDOWS)
    require(rows["source"] == EARLIER and not rows["current_periodic_inputs"] and not earlier["current_periodic_inputs"],
            "Wrong comparison inputs")
    record = [reconcile(*group) for group in zip(rows["records"], later["records"], earlier["records"], strict=True)]
    require(len(record) == 200 and sum(r["confirmed"] for r in record) == 39 and sum(r["full"] for r in record) == 37
            and sum(r["joint"] for r in record) == 4 and sum(len(r["matched"]) for r in record) == 37,
            "Different original reporting sets")
    return dict(records=record, inputs=[READINGS, EARLIER, WINDOWS], historical_delivery_verified=False,
                strategy_input_approved=False, trials_run=0, selection_changes=0, holdout_locked=True)


def summary(data):
    rows = data["records"]
    selected = [r for r in rows if r["matched"]]
    matches = [v for r in selected for v in r["matched"]]
    outcomes = {}
    for key in ("confirmed", "full", "timed", "joint"):
        outcomes[key] = dict(both=sum(r[key] for r in selected), earlier_only=sum(not r[key] for r in selected),
                             later_only=sum(r[key] and not r["matched"] for r in rows))
    margins = sorted(v["margin"] for v in matches)
    return dict(proof=pin(data), comparisons=outcomes, events=len(selected),
                missing=Counter(str(r["durations"]) for r in rows if r["missing"]),
                durations=Counter(v["form"] for v in matches), shortest_sec=min(r["sec"][0] for r in selected),
                earlier_lead=[margins[0], margins[len(margins) // 2], margins[-1]],
                pairs=Counter(str(v["age"]) for v in matches),
                **{k: v for k, v in data.items() if k not in {"records", "inputs"}})


def report(output=OUTPUT, *, save=False):
    packet = inspect(output)
    result = summary(packet)
    require(result["proof"] == CONTROL, "Changed earlier-only comparison")
    if save:
        path = output / "exhibit-earlier-control" / (result["proof"] + ".json")
        if not path.exists():
            write_json(path, packet)
        require(json.loads(path.read_bytes()) == packet, "Changed earlier-only overlap")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
