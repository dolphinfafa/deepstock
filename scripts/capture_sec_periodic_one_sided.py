"""Complete only the frozen one-sided SEC comparisons. All command-line options are offline."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
import shutil

from scripts.capture_sec_periodic_pairs import MAX_BODY_BYTES, _command_lock, local_client
from scripts.capture_sec_spacing_supplement import acquire, inspect_folder
from scripts.report_sec_periodic_receipt_inventory import INDEX, find
from scripts.report_sec_periodic_reused_pairs import (
    BASE, GUARDS, HELD, PROOF as REVIEWED, ROOT as PRIOR, DataStore, assess, counts as coverage, facts, inventories,
    measure, original, pin, previous, projection, receipt, require, review, write_json,
)


ROOT = BASE / "sec-periodic-counterparts-20261228"
QUEUE = "bfcfb6b25a933508db953b29bb1616413bbc1280629c6a5f671596d6c8c76c87"
STEPS = {1: 1, 2: 3, 3: 21}
PROOFS = {
    1: "25a05de0fcd90691478b2a5de359ce49330919241763ef16c5ffe554d6723555",
    2: "527104ac83314c86e6b219d3d7a041a0cbe2410cc917334e028e8fb651b2ca84",
    3: "865f81413806784b242f63f86d7ed3dc2ab15b7af50e947c1748f6f2864a4257",
}
START = datetime(2026, 12, 28, 5, tzinfo=timezone.utc)
END = datetime(2026, 12, 28, 9, tzinfo=timezone.utc)
GROUPS = {"current_10-K": 14, "earlier_10-K": 4, "earlier_10-Q": 3}


def selection(item, source, event, held):
    require(len(item["older"]) == 1, "Expected a single comparator")
    first, second = item["report"], item["older"][0]
    require(not item["linked"] and item["status"] == "one" and first != second and
            event["source"] == pin(source) and source["history"] == pin(item) and
            event["held"] == source["status"] and event["missing"] == source["need"] and
            len(event["missing"]) == 1 and all(event[k] == item[k] == source[k] for k in ("cik", "first", "form")),
            "Changed supplemental match")
    key = event["missing"][0]
    current = key == first
    known, side = (second, "earlier") if current else (first, "current")
    ref = source[side]
    retained = event[side]
    require(key in (first, second) and key not in held and known in held and key != known and
            source["current" if current else "earlier"] is None and event["held"] == "only_"+side and
            retained["input"] == known and retained["receipt"] == ref["receipt"] == held[known][1] and
            retained["identity"] == "single" and retained["status"] == "common",
            "Different retained side or prior receipt")
    return dict(request=key, current=first, earlier=second, original=ref, held=retained, event=event,
                group=("current_" if current else "earlier_")+item["form"])


def order(tasks):
    require(Counter(v["group"] for v in tasks.values()) == GROUPS and
            all(k == r["request"] for k, r in tasks.items()), "Different request groups")
    heads = [min(k for k, r in tasks.items() if r["group"] == g) for g in GROUPS]
    return heads + sorted(tasks.keys() - set(heads))


def source_list():
    rows, events = inventories()
    held, other = find(rows)
    prior = previous(PRIOR / "reused-pairs", REVIEWED)
    reviewed = {r["source"]: r for r in prior["records"] if r["missing"]}
    require(len(held) == 461 and not other and len(reviewed) == STEPS[3], "Archive needs separate review")
    tasks = {}
    for item, source in events:
        if source["status"] not in ("only_earlier", "only_current"):
            continue
        record = selection(item, source, reviewed.pop(pin(source)), held)
        k = record["request"]
        require(k not in tasks, "Repeated primary")
        tasks[k] = record
    keys = {v[side] for v in tasks.values() for side in ("current", "earlier")}
    require(not reviewed and len(keys) == 42 and len(keys & held.keys()) == 21, "Unverified counterpart")
    return dict(inputs=[HELD, INDEX, REVIEWED], tasks=tasks, docs={k: rows[k] for k in keys}, order=order(tasks))


def targets(queue, stage):
    require(type(stage) is int and stage in STEPS and pin(queue) == QUEUE, "Unknown document queue or stage")
    return queue["order"][:STEPS[stage]]


def files(root, queue):
    present = inspect_folder(root, set(queue["order"]))
    attempted = {p.stem for p in (root / "attempts").glob("*.json")}
    require(present == attempted == set(queue["order"][:len(present)]), "Unexpected attempts or partial capture")
    return present


def reserve(root, remaining, stamp):
    require(type(remaining) is int and 1 <= remaining <= STEPS[3] and stamp.utcoffset() is not None and
            START <= stamp < END and (END-stamp).total_seconds() > 120 and
            shutil.disk_usage(root).free > 12*2**30 + remaining*4*MAX_BODY_BYTES,
            "Outside collection time or insufficient space")


def issued(row, attempt, position, ref):
    start = datetime.fromisoformat(attempt["started"])
    observed = datetime.fromisoformat(ref["observed_at"])
    require(attempt["position"] == position and attempt["request"] == pin(row) and attempt["queue"] == QUEUE and
            ref["url"] == row["url"] and row["form"] in ("10-K", "10-Q") and start.utcoffset() is not None and
            observed.utcoffset() is not None and START <= start <= observed < END and
            datetime.fromisoformat(row["accepted"]) < start, "Incorrect stage, source or receipt clock")
    return observed


def inspect(queue, stage, progress=False):
    selected = targets(queue, stage)
    present = files(ROOT, queue)
    require(set(selected) <= present, "Missing counterpart receipt")
    docs, stores = queue["docs"], {}
    output, references, versions, hashes = [], [], set(), set()
    data = DataStore(ROOT)
    last = START
    for i, k in enumerate(selected, 1):
        task, row = queue["tasks"][k], docs[k]
        body, ref = receipt(ROOT, data, row)
        attempt = json.loads((ROOT / "attempts" / (k+".json")).read_bytes())
        actual = issued(row, attempt, i, ref)
        require(last <= datetime.fromisoformat(attempt["started"]) and ref["body_sha256"] not in hashes and
                ref["version"] not in versions, "Reused primary or overlapping request")
        last = actual
        hashes.add(ref["body_sha256"])
        versions.add(ref["version"])
        native = projection(body, ref)
        section = measure(row, native)
        links = assess(body, native["text"], section)
        fiscal = facts(body, row)
        summary = dict(input=k, receipt=pin(ref), terms=pin([section, links, fiscal]),
                       identity=section["identity"], status=fiscal["status"])
        a, b = task["current"], task["earlier"]
        retained = b if k == a else a
        held = original(docs[retained], task["original"], stores)
        require(held[0] == task["held"], "Changed old side")
        readings = {retained: held, k: (summary, section, links, fiscal)}
        event = task["event"]
        comparison = review(docs[a], docs[b], readings[a], readings[b])
        output.append(dict(source=pin(event), cik=event["cik"], form=event["form"], first=event["first"],
                           held=event["held"], current=readings[a][0], earlier=readings[b][0], pair=comparison))
        references.append(dict(position=i, key=k, receipt=ref, started=pin(attempt), group=task["group"]))
        if progress and (i <= 3 or i % 5 == 0 or i == len(selected)):
            print("verified", i, comparison["details"]["status"], flush=True)
    return dict(host="quantitative", inputs=[HELD, INDEX, REVIEWED, QUEUE], stage=stage, records=output,
                new=references, outcomes_examined=False, **GUARDS)


def capture(stage, *, authorization, progress=False):
    queue = source_list()
    selected = targets(queue, stage)
    require(os.name == "nt" and authorization == (QUEUE, stage, STEPS[stage]), "Wrong collection scope")
    with _command_lock(ROOT, "counterparts") as active:
        require(active, "Counterpart collector busy")
        present = files(ROOT, queue)
        require(len(present) == (STEPS[stage-1] if stage > 1 else 0), "Not the preceding verified stage")
        if stage > 1:
            require(pin(inspect(queue, stage-1)) == PROOFS[stage-1], "Recheck previously acquired comparisons")
        for i, key in enumerate(selected, 1):
            if key in present:
                continue
            row = queue["docs"][key]
            require(pin(row) == key and key == queue["tasks"][key]["request"], "Wrong accession")
            client = local_client(ROOT, DataStore(ROOT))
            require(client.enabled()[0] and client.cooldown_until() is None, "SEC disabled or cooling down")
            stamp = datetime.now(timezone.utc)
            reserve(ROOT, len(selected)-i+1, stamp)
            path = ROOT / "attempts" / (key+".json")
            require(not path.exists(), "Cannot repeat an attempted original")
            attempt = dict(request=key, position=i, queue=QUEUE, started=stamp.isoformat())
            write_json(path, attempt)
            body, ref = acquire(ROOT, row, set(selected), fetch=True)
            issued(row, attempt, i, ref)
            native = projection(body, ref)
            check = measure(row, native)
            require(check["identity"] in ("single", "multiple_registrants"), "Missing identity")
            if progress:
                print("received", i, row["form"], check["identity"], flush=True)
        require(files(ROOT, queue) == set(selected), "Incomplete counterpart capture")
        return inspect(queue, stage, progress=progress)


def counts(data):
    dates = [r["receipt"]["observed_at"] for r in data["new"]]
    return dict(covered=coverage(data["records"]), gathered=Counter(r["group"] for r in data["new"]),
                first=min(dates), last=max(dates))


def report(*, stage, save=False):
    data = inspect(source_list(), stage)
    proof = pin(data)
    require(proof == PROOFS[stage], "Different SEC counterpart evidence")
    if save:
        path = ROOT / "verified" / (proof+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, proof) == data, "Changed counterpart record")
    return dict(proof=proof, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stage", type=int, required=True, choices=(1, 2, 3))
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
