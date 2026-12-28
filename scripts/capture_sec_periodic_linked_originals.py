"""Verify original SEC periodic receipts of the already represented issuers. Offline CLI only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
import os
import shutil

from scripts.capture_sec_periodic_one_sided import (
    BASE, END, GUARDS, MAX_BODY_BYTES, DataStore, _command_lock, acquire, files,
    local_client, pin, previous, receipt, require, write_json,
)
from scripts.report_sec_periodic_linked_coverage import PROOF as QUEUE, source_list


ROOT = BASE / "sec-periodic-linked-originals-20261228"
START = datetime(2026, 12, 28, 7, 25, tzinfo=timezone.utc)
PAUSE = datetime(2026, 12, 28, 7, 53, tzinfo=timezone.utc)
AFTER = datetime(2026, 12, 28, 7, 58, tzinfo=timezone.utc)
STEPS = {1: 2, 2: 4, 3: 40, 4: 400, 5: 744}
PROOFS = {
    1: "f4ecec58203008081de817ad13a840fc04e2c1e8d2990a9fc811b8a54f451cdb",
    2: "e63d50d6cc452c06a34baa073760e76a4b23cba8f859e755be6ad13aa06d3cc6",
    3: "2cde216839d73aef086ca405cd93eb84a465725fe3cf780b6816e7b86ccc8c33",
    4: "d8e239d37016c7960998939f3ade1da437a2e0fcabf506eed2b902418708a18d",
    5: "937f484731cd1d19d572743b71eb7c52d6e48ce2b97f7ff06696be2f2f2a8b60",
}


def prefix(queue, stage):
    require(type(stage) is int and stage in STEPS and pin(queue) == QUEUE and queue["prefix"] == STEPS[4]
            and len(queue["order"]) == len(set(queue["order"])) == STEPS[5], "Unexpected issuer queue")
    return queue["order"][:STEPS[stage]]


def reserve(root, remaining, now, *, continued=False):
    require(type(remaining) is int and 1 <= remaining <= STEPS[5] and now.utcoffset() is not None
            and START <= now < END and (END-now).total_seconds() > 120, "Outside collection time")
    require(shutil.disk_usage(root).free > 12*2**30 + remaining*4*MAX_BODY_BYTES, "Insufficient storage")
    return now < PAUSE or (continued and now >= AFTER)


def verify(row, position, key, attempt, ref, last):
    start = datetime.fromisoformat(attempt["started"])
    observed = datetime.fromisoformat(ref["observed_at"])
    require(attempt["queue"] == QUEUE and attempt["position"] == position and key == attempt["key"] == pin(row)
            and row["form"] in ("10-Q", "10-K") and row["url"] == ref["url"] and start.utcoffset() is not None
            and observed.utcoffset() is not None and datetime.fromisoformat(row["accepted"]) < start
            and START <= last <= start <= observed < END and not PAUSE <= start < AFTER,
            "Wrong original, clock, pause or order")
    return observed


def inspect(queue, stage, *, length=None, progress=False):
    order = prefix(queue, stage)
    if length is not None:
        require(0 < length <= len(order), "Invalid receipt prefix")
        order = order[:length]
    require(set(order) <= files(ROOT, queue), "Missing originals")
    store = DataStore(ROOT)
    records, versions, last = [], set(), START
    for i, key in enumerate(order, 1):
        row = queue["docs"][key]
        _, ref = receipt(ROOT, store, row)
        attempt = json.loads((ROOT / "attempts" / (key+".json")).read_bytes())
        last = verify(row, i, key, attempt, ref, last)
        pair = queue["pairs"][(i-1)//2]
        require(key == pair["keys"][(i-1)%2] and row["cik"] == pair["cik"] and row["form"] == pair["form"]
                and ref["version"] not in versions, "Different side or repeated transport identity")
        versions.add(ref["version"])
        records.append(dict(key=key, request=pin(attempt), form=row["form"], ref=ref, pair=pin(pair)))
        if progress and (i % 100 == 0 or i == len(order)):
            print("Reviewed", i, flush=True)
    return dict(host="quantitative", queue=QUEUE, stage=stage, records=records, outcomes_examined=False, **GUARDS)


def capture(stage, *, authorization, resume=None, progress=False):
    """Explicit single invocation. A clean pause may resume only after an independent check of the prefix."""
    queue = source_list()
    order = prefix(queue, stage)
    require(os.name == "nt" and authorization == (QUEUE, stage, len(order)), "Unexpected original scope")
    with _command_lock(ROOT, "issuerperiodics") as locked:
        require(locked, "Another issuer capture")
        present = files(ROOT, queue)
        count = len(present)
        last = START
        if stage > 1:
            prior = inspect(queue, stage-1)
            require(pin(prior) == PROOFS[stage-1], "Recheck preceding issuer stage")
            last = datetime.fromisoformat(prior["records"][-1]["ref"]["observed_at"])
        if resume is None:
            require(count == STEPS.get(stage-1, 0), "Different preceding prefix")
        else:
            require(STEPS.get(stage-1, 0) < count < len(order), "Unexpected continuation")
            packet = inspect(queue, stage, length=count)
            last = datetime.fromisoformat(packet["records"][-1]["ref"]["observed_at"])
            require(pin(packet) == resume and last < AFTER and datetime.now(timezone.utc) >= AFTER,
                    "Unverified clean continuation")
        for i, key in enumerate(order[count:], count+1):
            client = local_client(ROOT, DataStore(ROOT))
            require(client.enabled()[0] and client.cooldown_until() is None, "SEC not available")
            now = datetime.now(timezone.utc)
            if not reserve(ROOT, len(queue["order"])-i+1, now, continued=now >= AFTER):
                require(i-1 > count, "Wait for the end of the startup pause")
                return inspect(queue, stage, length=i-1)
            row = queue["docs"][key]
            require(key == pin(row) == queue["pairs"][(i-1)//2]["keys"][(i-1)%2], "Different primary key")
            path = ROOT / "attempts" / (key+".json")
            require(not path.exists(), "Earlier attempt must not be retried")
            attempt = dict(key=key, queue=QUEUE, position=i, started=now.isoformat())
            write_json(path, attempt)
            _, ref = acquire(ROOT, row, set(order), fetch=True)
            last = verify(row, i, key, attempt, ref, last)
            if progress and (i <= count+2 or i % 20 == 0 or i == len(order)):
                print("Received", i, last.isoformat(), flush=True)
        require(files(ROOT, queue) == set(order), "Incomplete receipt inventory")
        return inspect(queue, stage, progress=progress)


def report(stage, *, save=False):
    data = inspect(source_list(), stage)
    key = pin(data)
    require(key == PROOFS[stage], "Different SEC primary receipt set")
    if save:
        path = ROOT / "verified" / (key+".json")
        if not path.exists():
            write_json(path, data)
        require(previous(path.parent, key) == data, "Different retained output")
    return dict(proof=key, stage=stage, forms=Counter(r["form"] for r in data["records"]),
                bodies=len({r["ref"]["body_sha256"] for r in data["records"]}), outcomes_examined=False, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--stage", type=int, choices=sorted(STEPS), required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
