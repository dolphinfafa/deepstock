"""Retain exact SEC pairs outside the linked issuers. Command-line verification is always offline."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
import shutil

from scripts.capture_sec_periodic_one_sided import (
    BASE, END, GUARDS, MAX_BODY_BYTES, DataStore, _command_lock, acquire, assess, coverage, facts, files,
    inventories, local_client, measure, pin, previous, projection, receipt, require, review, write_json,
)
from scripts.report_sec_periodic_other_issuers import (
    INVENTORY, PROOF as MEMBERSHIP, ROOT as DIRECTORY, all_receipts,
)


ROOT = BASE / "sec-periodic-other-issuers-20261228"
START = datetime(2026, 12, 28, 6, tzinfo=timezone.utc)
QUEUE = "f3c9e75b2a183c51dd60f9c5be6648ef07794296e3445942a688a755f0136d38"
STEPS = {1: 2, 2: 4, 3: 64, 4: 122}
PROOFS = {
    1: "82fc6b0e36fcb2dbef3606928644b8473dc8a9b4bdb349fcfb70eecbad1e7b5e",
    2: "6606515c3869d3d50d417bbee4d9521ea39d0e1ddfc09e5b193ebdbf1f8fb367",
    3: "5ce39913caa2eb5bde5037fa0fd214ba80214e28e2e662ce24c65f35e7601355",
    4: "49a481c553deb1e820387748b8470fcf967ab0c721e4c84cd092b52a9dbcdd5b",
}


def order(pairs):
    keys = sorted(pairs)
    roles = {}
    firsts = {}
    for k in keys:
        v = pairs[k]
        roles.setdefault((v["cik"], v["form"]), k)
        firsts.setdefault(v["form"], k)
    require(set(firsts) == {"10-Q", "10-K"}, "Need both document types")
    head = [firsts["10-Q"], firsts["10-K"]]
    group = head + sorted(set(roles.values()) - set(head))
    return group + sorted(set(keys) - set(group)), 2*len(group)


def select(row, earlier, event, held):
    require(len(row["older"]) == 1 and not row["linked"] and not row["linked_issuer"] and
            event["group"] == "other_issuer" and event["outside_linked"] and event["mapping"]["state"] == "unique"
            and event["mapping"]["identity"] and not event["review_needed"] and event["status"] == "missing_both"
            and event["source"] == earlier["history"] == pin(row) and event["earlier"] == pin(earlier)
            and all(event[k] == row[k] == earlier[k] for k in ("cik", "form", "first")),
            "Unverified issuer, comparator or date")
    keys = [row["report"], *row["older"]]
    require(event["keys"] == event["missing"] == keys and event["receipts"] == [None, None] and
            earlier["status"] == "neither" and len(set(keys)) == 2 and not held.keys() & set(keys),
            "Unverified original or duplicate receipt")
    return dict(cik=row["cik"], form=row["form"], first=row["first"], keys=keys, source=pin(event))


def source_list():
    verified = previous(DIRECTORY, MEMBERSHIP)
    rows, events = inventories()
    held = all_receipts(rows)
    unlinked = {r["source"]: r for r in verified["records"] if r["outside_linked"]}
    pairs = {}
    skipped = []
    for row, old in events:
        if row["linked_issuer"]:
            continue
        event = unlinked.pop(pin(row))
        if event["review_needed"] or event["status"] != "missing_both":
            skipped.append(event)
            continue
        chosen = select(row, old, event, held)
        k = chosen["keys"][0]
        require(k not in pairs and all(rows[x]["form"] == row["form"] and rows[x]["cik"] == row["cik"]
                                       for x in chosen["keys"]), "Different submission identity")
        pairs[k] = chosen
    require(not unlinked and len(held) == 482 and len({v["cik"] for v in pairs.values()}) == 17 and
            Counter(r["form"] for r in pairs.values()) == {"10-K": 17, "10-Q": 44} and
            sorted((r["mapping"]["state"], r["status"]) for r in skipped) ==
            [("unique", "both_verified"), ("unmapped", "missing_both")], "Changed selection")
    ordered, prefix = order(pairs)
    targets = [x for k in ordered for x in pairs[k]["keys"]]
    require(len(set(targets)) == len(targets) == 122, "Repeated or missing target")
    return dict(inputs=[INVENTORY, MEMBERSHIP], pairs=[pairs[k] for k in ordered], prefix=prefix,
                docs={k: rows[k] for k in targets}, order=targets, excluded=pin(skipped))


def targets(queue, stage):
    require(type(stage) is int and stage in STEPS and queue["prefix"] == STEPS[3] and pin(queue) == QUEUE,
            "Unknown document queue or stage")
    return queue["order"][:STEPS[stage]]


def reserve(root, remaining, stamp):
    require(type(remaining) is int and 1 <= remaining <= STEPS[4] and stamp.utcoffset() is not None and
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


def reading(body, ref, row):
    native = projection(body, ref)
    section = measure(row, native)
    links = assess(body, native["text"], section)
    fiscal = facts(body, row)
    summary = dict(input=pin(row), receipt=pin(ref), terms=pin([section, links, fiscal]),
                   identity=section["identity"], status=fiscal["status"])
    return summary, section, links, fiscal


def inspect(queue, stage, progress=False):
    keys = targets(queue, stage)
    require(set(keys) <= files(ROOT, queue), "Missing captured original")
    docs, stamps = queue["docs"], set()
    data = DataStore(ROOT)
    last = START
    output, references, versions, hashes = [], [], set(), set()
    for pair in queue["pairs"][:len(keys)//2]:
        readings = []
        for k in pair["keys"]:
            row = docs[k]
            position = len(references)+1
            body, ref = receipt(ROOT, data, row)
            attempt = json.loads((ROOT / "attempts" / (k+".json")).read_bytes())
            actual = issued(row, attempt, position, ref)
            require(last <= datetime.fromisoformat(attempt["started"]) and ref["body_sha256"] not in hashes and
                    ref["version"] not in versions and keys[position-1] == k == pin(row) and k not in stamps,
                    "Unexpected primary or overlapping receipt")
            stamps.add(k)
            last = actual
            hashes.add(ref["body_sha256"])
            versions.add(ref["version"])
            readings.append(reading(body, ref, row))
            references.append(dict(position=position, key=k, receipt=ref, started=pin(attempt), group=pair["form"]))
        a, b = pair["keys"]
        comparison = review(docs[a], docs[b], *readings)
        output.append(dict(pair, held="neither", current=readings[0][0], earlier=readings[1][0], pair=comparison))
        if progress and (len(output) <= 2 or len(output) % 10 == 0 or len(references) == len(keys)):
            print("verified", len(output), comparison["details"]["status"], flush=True)
    require(len(output)*2 == len(references) == len(keys), "Incomplete paired stage")
    return dict(host="quantitative", inputs=[MEMBERSHIP, QUEUE], stage=stage, records=output,
                new=references, outcomes_examined=False, **GUARDS)


def capture(stage, *, authorization, progress=False):
    queue = source_list()
    selected = targets(queue, stage)
    require(os.name == "nt" and authorization == (QUEUE, stage, STEPS[stage]), "Wrong collection scope")
    with _command_lock(ROOT, "otherissuers") as active:
        require(active, "Periodic collector busy")
        present = files(ROOT, queue)
        require(len(present) == (STEPS[stage-1] if stage > 1 else 0), "Not the preceding verified stage")
        if stage > 1:
            require(pin(inspect(queue, stage-1)) == PROOFS[stage-1], "Recheck previously acquired comparisons")
        for i, key in enumerate(selected, 1):
            if key in present:
                continue
            row = queue["docs"][key]
            require(pin(row) == key and key == queue["pairs"][(i-1)//2]["keys"][(i-1) % 2], "Wrong accession")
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
            if progress:
                print("received", i, row["form"], len(body), flush=True)
        require(files(ROOT, queue) == set(selected), "Incomplete periodic capture")
        return inspect(queue, stage, progress=progress)


def counts(data):
    dates = [r["receipt"]["observed_at"] for r in data["new"]]
    return dict(covered=coverage(data["records"]), gathered=Counter(r["group"] for r in data["new"]),
                first=min(dates), last=max(dates))


def report(*, stage, save=False):
    data = inspect(source_list(), stage)
    proof = pin(data)
    require(proof == PROOFS[stage], "Different SEC periodic evidence")
    if save:
        path = ROOT / "verified" / (proof+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, proof) == data, "Changed periodic record")
    return dict(proof=proof, counts=counts(data), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stage", type=int, required=True, choices=(1, 2, 3, 4))
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
