"""Supplement the sole missing earlier 10-Q for the spacing study in a separate public SEC archive."""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import shutil
import time

import httpx

from deepstock.data.sec_edgar import MAX_BODY_BYTES
from deepstock.data.store import DataStore, digest, write_json
from deepstock.strategies.cn.auction.forward import _command_lock
from deepstock.strategies.us.sec_events import history
from scripts.build_sec_event_history import document_url
from scripts.capture_sec_periodic_pairs import ARCHIVE_CHECKS, BASE, OUTPUT, SOURCE, local_client, pin, receipt
from scripts.report_sec_prior_metadata import LOCKS, locked, require, search
from scripts.report_sec_prior_readings import statement_check, verdict
from scripts.report_sec_spacing_earlier import EARLY, SPACING, selection


SUPPLEMENT = BASE / "sec-spacing-supplement-20261227"
METADATA = "be49edc28bfe83ca1c469cc3e5a34df0399f2abaecef322d731fc7de68ef47af"
ARCHIVE = "bf37d15bc79d345c0cd08c208ba399b396d0f571392c1f680f2b445b89c270e3"
REQUEST = "118a99ce2e6bf1ba0b6b3cd0d74ab4b27dd79b6183a53a01c5da4a8e973e2c08"
ORIGINAL = "eb90b5e7a279f516ca90d6a4a06aeb407e50dc0f3224cb770acdfdd88c132957"
CIK = 1393612
EPS = "2023-03-31"
NEXT = "2024-03-31"


def earlier():
    old = locked(OUTPUT / "spacing-earlier", EARLY)
    require(old["source"] == SPACING and len(old["records"]) == 13 and not old["current_periodic_inputs"],
            "Earlier evidence changed")
    event, = [r for r in old["records"] if r["comparisons"][0]["status"] == "unavailable"]
    candidate, = [r for r in selection(OUTPUT) if r["i"] == event["i"]]
    new, = candidate["comparisons"]
    saved, = event["comparisons"]
    require(event["cik"] == CIK and event["i"] == 92 and event["accession"] == "0001393612-24-000028"
            and all(event[k] == v for k, v in candidate.items() if k != "comparisons")
            and all(saved[k] == v for k, v in new.items()) and new["form"] == "10-Q"
            and new["end"] == EPS and new["latest"] == NEXT and event["single"] and new["visible"],
            "Different event or period")
    path = SOURCE / "submissions" / (str(CIK) + ".json")
    clock = SOURCE / "calibration.json"
    require(digest(path) == ARCHIVE == event["archive"] and digest(clock) == ARCHIVE_CHECKS[clock.name],
            "Different submission or acceptance clock")
    items = json.loads(path.read_bytes())["rows"]
    mode = json.loads(clock.read_bytes())["mode"]
    options = search(CIK, new["form"], EPS, datetime.fromisoformat(event["acceptance"]), items, mode)
    require(options == saved["metadata"] and options["status"] == "unique" and not options["amendments"],
            "Missing or competing pre-event original")
    row, = options["originals"]
    require(pin(row) == REQUEST == saved["key"] and not (OUTPUT / "receipts" / (REQUEST + ".json")).exists(),
            "Earlier file already acquired or metadata changed")
    return candidate, new, row


def later(event, old):
    mode = json.loads((SOURCE / "calibration.json").read_bytes())["mode"]
    path = SOURCE / "submissions" / (str(CIK) + ".json")
    require(digest(path) == ARCHIVE, "Wrong dated history")
    selected = []
    for r in json.loads(path.read_bytes())["rows"]:
        if not ("2022-01-01" <= r["filing_date"] <= "2024-12-31"
                and r["report_date"] in (EPS, NEXT) and r["form"] in ("10-Q", "10-Q/A")):
            continue
        acc = r["accession"]
        selected.append(dict(cik=int(r["cik"]), accession=acc, form=r["form"], period=r["report_date"],
                             accepted=history.bulk_acceptance_to_utc(r["acceptance_bulk"], mode).isoformat(),
                             filed=r["filing_date"], url=document_url(CIK, acc, r["primary_document"])))
    require(pin(selected) == METADATA, "Different later originals or amendment")
    amended, current, earlier_row = selected
    require(old == earlier_row and current["form"] == "10-Q" and amended["form"] == "10-Q/A"
            and current["period"] == amended["period"] == NEXT
            and old["accepted"] < event["acceptance"] < current["accepted"] < amended["accepted"]
            and all(not (OUTPUT / "receipts" / (pin(v) + ".json")).exists() for v in (current, amended)),
            "Unverified sequence or existing original")
    return [current, amended]


def allow(target, base):
    pending = True

    def check(request):
        nonlocal pending
        require(pending and request.method == "GET" and str(request.url) == target
                and shutil.disk_usage(base).free > 12 * 2**30 + 3 * MAX_BODY_BYTES,
                "Unexpected redirect, request or insufficient space")
        pending = False

    return check


def inspect_folder(base, allowed):
    saved = {p.stem for p in (base / "receipts").glob("*.json")}
    raw = list((base / "responses").glob("*.json"))
    require(saved <= allowed and len(raw) == len(saved), "Unverified prior response or unknown receipt")
    return saved


def acquire(base, row, allowed, *, fetch):
    key = pin(row)
    require(key in allowed, "Unexpected document")
    if not fetch:
        return receipt(base, DataStore(base), row)
    with _command_lock(base, "spacing") as acquired:
        require(acquired, "Another supplemental SEC request")
        present = inspect_folder(base, allowed)
        store = DataStore(base)
        if key in present:
            return receipt(base, store, row)
        client = local_client(base, store)
        client.backoff = ()
        with httpx.Client(timeout=httpx.Timeout(60, connect=5), follow_redirects=False,
                          event_hooks={"request": [allow(row["url"], base)]}) as http:
            client.client.http = http
            time.sleep(1.1)
            body, ref = receipt(base, store, row, client)
            require(client.stats["requests"] == 1 and client.client.requests == 1
                    and inspect_folder(base, allowed) == present | {key}, "Different transport or footprint")
        return body, ref


def preserve(base, name, evidence, *, save):
    key = pin(evidence)
    path = base / name / (key + ".json")
    if save and not path.exists():
        write_json(path, evidence)
    if save:
        require(locked(base / name, key) == evidence, "Different earlier evidence")
    return key


def check_earlier(*, fetch=False, save=False):
    event, item, row = earlier()
    present = (SUPPLEMENT / "receipts" / (REQUEST + ".json")).exists()
    body, ref = acquire(SUPPLEMENT, row, {REQUEST}, fetch=fetch and not present)
    evidence = statement_check(body, row)
    check = verdict(item, event["single"], evidence)
    require(datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(event["acceptance"]),
            "Unexpected collection clock")
    record = dict(i=event["i"], source=EARLY, request=row, receipt=ref, file=evidence, comparison=check,
                  event=pin(event), outcomes_examined=False, **LOCKS)
    require(pin(record) == ORIGINAL, "Unexpected earlier filing or comparison")
    return dict(proof=preserve(SUPPLEMENT, "earlier", record, save=save), receipt=pin(ref), request=pin(row),
                issuer=evidence["identity"], start=evidence["start"], common=bool(evidence["table"]["common"]),
                **check, outcomes_examined=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(check_earlier(**vars(cli.parse_args())), sort_keys=True))
