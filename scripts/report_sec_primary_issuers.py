"""Verify the original SEC 8-K issuer, referenced contexts and direct attachment names offline."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from deepstock.data.store import write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, pin
from scripts.report_sec_exhibit_eps import PILOT
from scripts.report_sec_other_exhibits import body, files
from scripts.report_sec_source_pilot import EVENTS, SAMPLE, require, select
from scripts.sec_primary_issuers import check


def audit(*, progress=False):
    records, seen = [], set()
    for i, event in enumerate(select(SOURCE / EVENTS)):
        primary, extras = files(PILOT, event["accession"])
        raw, _, stamp = body(PILOT, event, event["primary_document"], primary)
        require(event["form"] == "8-K" and primary not in extras.values() and len(extras) == len(set(extras.values()))
                and not seen.intersection(extras.values()), "Unexpected primary membership")
        seen.update(extras.values())
        result = check(raw, event, extras)
        records.append(dict(i=i, cik=event["cik"], accession=event["accession"], primary=pin(stamp), **result))
        if progress and i % 50 == 49:
            print(json.dumps(dict(checked=i + 1)), flush=True)
    require(len(records) == len({r["accession"] for r in records}) == 200 and len(seen) == 263
            and sum(not r["links"] for r in records) == 2, "Changed results events or attachment roster")
    return dict(records=records, original=SAMPLE, periodic_inputs=False, exhibit_inputs=False,
                historical_delivery_verified=False, strategy_input_approved=False, trials_run=0, holdout_locked=True)


def summarize(data):
    records = data["records"]
    links = [s for r in records for s in r["links"].values()]
    return dict(proof=pin(data), events=len(records), issuers=len({r["cik"] for r in records}),
                status=Counter(r["status"] for r in records),
                scopes=[Counter(r["identity"][j]["scope"] for r in records) for j in range(2)],
                single=sum(r["single"] for r in records),
                hidden=[Counter(k for r in records for k in r["identity"][j]["hidden"]) for j in range(2)],
                contexts=[sum(r["identity"][j]["contexts"] for r in records) for j in range(2)],
                item=Counter(str(r["item"]) for r in records), attachments=len(links),
                direct=sum(s["direct"] for s in links), visible=sum(s["visible"] for s in links),
                multiple=sum(s["direct"] and s["counts"][0] > 1 for s in links),
                any_direct=sum(any(v["direct"] for v in r["links"].values()) for r in records),
                historical_delivery_verified=False, strategy_input_approved=False, trials_run=0, holdout_locked=True)


PROOF = "1dbf96d8bf0f65e28a0dfc689d5eab16e25fd8acf477e3f3dffbad0328a01afe"


def report(output=OUTPUT, *, progress=False, save=False):
    data = audit(progress=progress)
    require(pin(data) == PROOF, "Changed original primary evidence")
    if save:
        path = output / "primary-issuers" / (PROOF + ".json")
        if not path.exists():
            write_json(path, data)
        require(json.loads(path.read_bytes()) == data, "Changed issuer archive")
    return summarize(data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
