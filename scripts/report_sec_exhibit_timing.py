"""Measure serial handling of local 8-Ks and exhibits. No historical arrival or processing time is inferred."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import re
from time import perf_counter_ns, process_time_ns

from deepstock.data.store import write_json
from scripts.report_sec_exhibit_only import EVENTS, OUTPUT, PROOF, SAMPLE, SOURCE, pin, read_event, require, select
from scripts.report_sec_results_delivery import EVIDENCE, report as delivery

ORDERS = {
    "original": list(range(200)),
    "reverse": list(reversed(range(200))),
    "shift": list(range(73, 200)) + list(range(73)),
}
LOCKS = dict(network_requests=0, periodic_inputs=False, historical_delivery_verified=False,
             strategy_input_approved=False, trials_run=0, outcomes_examined=False, holdout_locked=True)
BATCH = 23
RESIDUAL_NS = 114084907000


def describe(samples):
    data = sorted(samples)
    require(data and all(type(n) is int and n > 0 for n in data), "Invalid elapsed time")
    size = len(data)
    return dict(n=size, p50=data[(size - 1) // 2], p95=data[(95 * size - 1) // 100], maximum=data[-1], total=sum(data))


def cohort(row):
    checks = list(row["checks"].values())
    if any(v["paired"] for v in checks):
        return "paired"
    return "dated_only" if any(v["cells"] for v in checks) else "no_cells"


def evidence(output):
    original = json.loads((output / "exhibit-only" / (PROOF + ".json")).read_bytes())
    require(pin(original) == PROOF and original["original"] == SAMPLE and not original["periodic_inputs"],
            "Different event evidence")
    events = original["events"]
    require(len(events) == 200 and len({v["accession"] for v in events}) == 200
            and sum(len(v["documents"]) for v in events) == 263
            and Counter(map(cohort, events)) == {"paired": 44, "dated_only": 47, "no_cells": 109},
            "Unexpected event or duration counts")
    return events


def timed(events, order):
    result, rows = [], {}
    start = perf_counter_ns()
    cpu = process_time_ns()
    for index in order:
        before = perf_counter_ns()
        event = read_event(index, events[index])
        key = pin(event)
        elapsed = perf_counter_ns() - before
        result.append([index, key, elapsed])
        rows[index] = event
    used = process_time_ns() - cpu
    duration = perf_counter_ns() - start
    packet = dict(events=[rows[i] for i in range(len(events))], original=SAMPLE, periodic_inputs=False,
                  historical_delivery_verified=False, strategy_input_approved=False, trials_run=0, holdout_locked=True)
    require(pin(packet) == PROOF, "Timed reader changed a filing decision")
    return dict(records=result, elapsed=duration, cpu=used, extraction=pin(packet))


def analyze(measurement, order, proofs):
    rows = measurement["records"]
    require([r[0] for r in rows] == order and sorted(order) == list(range(len(proofs)))
            and all(proofs[i] == key for i, key, _ in rows)
            and measurement["extraction"] == PROOF, "Missing event, changed result or different order")
    distribution = describe([r[2] for r in rows])
    require(type(measurement["elapsed"]) is int and measurement["elapsed"] >= distribution["total"]
            and type(measurement["cpu"]) is int and measurement["cpu"] >= 0, "Inconsistent benchmark clocks")
    return dict(elapsed=measurement["elapsed"], cpu=measurement["cpu"], events=distribution)


def bounds(per_event, batch, remaining):
    require(type(batch) is int and 0 < batch <= len(per_event) and type(remaining) is int
            and remaining > 0, "Invalid reference interval")
    ordered = sorted(per_event, reverse=True)
    group = sum(ordered[:batch])
    return dict(available=remaining, number=batch, stress=group, longest=ordered[0],
                single_overrun=ordered[0] >= remaining, serial_overrun=group >= remaining)


def summarize(data, events):
    require(set(data["runs"]) == set(ORDERS) and data["input"] == PROOF and data["headers"] == EVIDENCE
            and all(data[k] == v and type(data[k]) is type(v) for k, v in LOCKS.items())
            and datetime.fromisoformat(data["at"]).utcoffset() == timezone.utc.utcoffset(None),
            "Wrong benchmark group or scope")
    hashes = [pin(event) for event in events]
    passes = {k: analyze(data["runs"][k], order, hashes) for k, order in ORDERS.items()}
    worst = [0] * len(events)
    for result in data["runs"].values():
        for index, _, elapsed in result["records"]:
            worst[index] = max(worst[index], elapsed)
    groups = {}
    for name, field in (("extraction", cohort), ("exhibits", lambda r: str(len(r["documents"])))):
        members = {}
        for event, elapsed in zip(events, worst, strict=True):
            members.setdefault(field(event), []).append(elapsed)
        groups[name] = {k: describe(v) for k, v in sorted(members.items())}
    return dict(proof=pin(data), units="ns", at=data["at"], runs=passes, maxima=describe(worst),
                groups=groups, separate_reference=bounds(worst, BATCH, RESIDUAL_NS), **LOCKS)


def report(output=OUTPUT, *, measure=False, save=False, replay=None, progress=False):
    require(measure == (replay is None) and (not save or measure), "Select a fresh measurement or a saved receipt")
    path = output / "local-exhibit-time"
    if measure:
        history = delivery()
        group = history["groups"]["results"]
        require(history["evidence"] == EVIDENCE and history["header_only"] and group["n"] == 152
                and round(group["first_margin"] * 10**9) == RESIDUAL_NS and len(group["counts"]) == 14
                and max(group["counts"]) == BATCH, "Changed separate header interval")
        selected = select(SOURCE / EVENTS)
        data = dict(input=PROOF, headers=EVIDENCE, at=datetime.now(timezone.utc).isoformat(), runs={}, **LOCKS)
        for label, order in ORDERS.items():
            data["runs"][label] = timed(selected, order)
            if progress:
                print(json.dumps(dict(finished=label)), flush=True)
    else:
        require(re.fullmatch(r"[a-f0-9]{64}", replay), "Invalid timing receipt")
        data = json.loads((path / (replay + ".json")).read_bytes())
        require(pin(data) == replay, "Changed timing receipt")
    result = summarize(data, evidence(output))
    if save:
        file = path / (result["proof"] + ".json")
        if not file.exists():
            write_json(file, data)
        require(json.loads(file.read_bytes()) == data, "Unverified benchmark record")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    group = cli.add_mutually_exclusive_group(required=True)
    group.add_argument("--measure", action="store_true")
    group.add_argument("--replay")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
