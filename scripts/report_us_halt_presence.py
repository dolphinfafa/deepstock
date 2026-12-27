"""Index the actual successful polls containing each key in the frozen 14-session pilot."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json

from deepstock.data.store import DataStore
from scripts.report_us_halt_coverage import REPLAY, locked
from scripts.report_us_halt_replay import GUARDS, HOME, decode, observe, pin, preserve, receipt, require


def append(spans, index):
    """Range endpoints are zero-based, inclusive successful poll indices. Poll failures stay separate."""
    require(type(index) is int and index >= 0 and (not spans or index > spans[-1][1]),
            "Duplicate key in one snapshot or reversed poll")
    if spans and index == spans[-1][1] + 1:
        spans[-1][1] = index
    else:
        spans.append([index, index])


def unpack(attempt, store):
    poll, start, seen, status, published, count, control, version, sha = attempt
    row = dict(poll_id=poll, requested_at_utc=start, observed_at_utc=seen, status=status,
               feed_pub_date=published, item_count=count, content_sha256=control, capture_version=version,
               http_status=200 if status == "ok" else None, unparsed_items=0)
    value, digest = receipt(store, row)
    require(digest == sha, "Changed original raw response")
    row["error"] = value.get("error")
    return row, value


def index(source, store, *, progress=False):
    """Read frozen capture IDs. Later polling can update the live database's last-observed columns."""
    spans, clocks = defaultdict(list), []
    originals, latest, changes, resumptions = {}, {}, defaultdict(list), []
    other = 0
    for i, attempt in enumerate(source["attempts"], 1):
        row, value = unpack(attempt, store)
        items = decode(value, row, source["dates"])
        if row["status"] != "ok":
            require(not items, "Records from a failed call")
            continue
        for item in items:
            if item["HaltDate"] not in source["dates"]:
                other += 1
                continue
            append(spans[item["halt_key"]], len(clocks))
            observe(item, row, originals, latest, changes, resumptions)
        clocks.append([row["poll_id"], row["observed_at_utc"]])
        if progress and i % 2000 == 0:
            print("checked", i, flush=True)
    require(pin([originals[k] for k in sorted(originals)]) == source["records"]
            and pin(resumptions) == source["resumptions"] and changes == source["changes"]
            and spans.keys() == source["states"].keys(), "Different original values, stamps or schedules")
    require(all(clocks[rows[0][0]][0] == changes[k][0][0] and
                clocks[rows[-1][1]] == [source["states"][k][6], source["states"][k][5]] for k, rows in spans.items()),
            "Different first or last appearance")
    total = sum(b - a + 1 for runs in spans.values() for a, b in runs)
    require(total == source["summary"]["counts"]["items"] and total + other == source["summary"]["rows"]
            and len(clocks) == source["summary"]["statuses"]["ok"], "Incomplete successful poll index")
    summary = dict(keys=len(spans), polls=len(clocks), in_scope=total, outside=other,
                   repeated_ranges=sum(len(v) > 1 for v in spans.values()),
                   interruptions=sum(len(v) - 1 for v in spans.values()),
                   missing_in_between=sum(v[-1][1] - v[0][0] + 1 for v in spans.values()) - total)
    return dict(replay=REPLAY, clocks=clocks, ranges=spans, summary=summary, **GUARDS)


def report(*, save=False, progress=False):
    feed = locked(HOME / "replay", REPLAY)
    require(all(feed[k] == v for k, v in GUARDS.items()), "Unexpected replay permissions")
    result = index(feed, DataStore(), progress=progress)
    key = preserve(HOME, "presence", result, save=save)
    return dict(proof=key, **result["summary"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
