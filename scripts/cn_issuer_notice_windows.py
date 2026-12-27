"""Plan dated issuer notice checks for unmarked filings with no strictly earlier report anchor."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path

from scripts.cn_advanced_directory import Archive, ISSUER_SHA, ordinal, ranges, reference, requests_for, verified_manifests
from scripts.cn_primary_intervals import issues, start
from scripts.report_cn_interval_links import DEFAULT, FOLDER, RESULT, SAFETY, load, persist, pin, require

PLAN = "c32b9668cf658dde0b54821557eb9a9e0f7ee2e8a968faf0226978590bae486a"
QUERIES = "f22658685d3c9348d49419821eb2e366ad7a73ee64d9755f4cd882cf38e1bf7f"
ROOT = "cn-issuer-disclosures-20261228"


def subjects(base):
    review = load(base / FOLDER / "interval-links", RESULT)
    records = [r for r in review["records"] if not r["now"] and r["reasons"] == ["none"]]
    prior, _, readings, ids, opened, active = issues(base)
    opportunities = {}
    for case in records:
        paths = sorted((set(case["paths"]) & opened.keys()) - review["confirmed"].keys())
        require(paths and set(paths) <= active.keys() and case["cutoff"] > max(ids[p]["day"] for p in paths),
                "Incomplete earlier evidence")
        for p in paths:
            item = active[p]
            decision = readings["decisions"][p]
            require(case["code"][:6] == item["code"] and item["status"] == "unmarked"
                    and item["company"] == decision["word"] and decision["compatible"]
                    and decision["result"] == "name_only" and prior["documents"][p]["result"] == "none",
                    "Changed original issuer or document")
            opportunities[p] = item
    require(len(records) == 74 and sum(r["normal"] for r in records) == 61 and len(opportunities) == 15
            and len({s["code"] for s in opportunities.values()}) == 12,
            "Changed notice population")
    return records, opportunities


def history(root, selected):
    store = Archive(root)
    days, names, refs = reference(store, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Different original security histories")
    covered, observations = {}, {}
    for req in requests_for("issuers", "development", days, names):
        ticker = req.params["ts_code"]
        code = ticker[:6]
        if req.api == "namechange" and code in selected:
            rows, version = store.read(req)
            require(versions[req.key] == version and code not in covered and rows
                    and all(r["ts_code"] == ticker for r in rows), "Changed historical security code")
            covered[code] = version
            observations[code] = rows
    require(selected == covered.keys(), "Absent name history")
    return covered, observations


def stamps(subject, entries):
    """An effective, announcement or directory date is a search hint, never an identity assignment."""
    low, high = ordinal(start(subject["day"])), ordinal(subject["day"])-1
    days = set(range(max(low, high-30), high+1))
    changes = []
    for row in entries:
        start_day, notice = row["start_date"], row["ann_date"]
        if not start_day or not low <= ordinal(start_day) <= high:
            continue
        dates = [start_day]
        if notice and low <= ordinal(notice) <= high:
            dates.append(notice)
        changes.append([pin(row), dates])
        for value in dates:
            d = ordinal(value)
            days.update(range(max(low, d-7), min(d+7, high)+1))
    return sorted(changes), days


def intervals(subjects, names):
    orgs, wanted, sources, retained = {}, defaultdict(set), {}, {}
    for path, subject in subjects.items():
        code = subject["code"]
        require(orgs.setdefault(code, subject["organization"]) == subject["organization"], "Historical issuer change")
        evidence, days = stamps(subject, names[code])
        wanted[code].update(days)
        retained[path] = [list(pair) for pair in ranges(days)]
        sources[path] = evidence
    targets = [[code, orgs[code], a, b] for code, days in sorted(wanted.items()) for a, b in ranges(days)]
    return sources, retained, targets


def plan(base):
    records, focus = subjects(base)
    versions, observations = history(base / "cn-monthly-inputs-v1", {v["code"] for v in focus.values()})
    leads, individual, targets = intervals(focus, observations)
    return dict(source=RESULT, versions=versions, subjects=focus, records=pin(records),
                leads=leads, individual=individual, queries=targets, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = plan(base)
    require(pin(packet) == PLAN and pin(packet["queries"]) == QUERIES, "Historical notice scope changed")
    if save:
        persist(base / ROOT / "plan", packet)
    return dict(proof=PLAN, targets=QUERIES, windows=len(packet["queries"]),
                subjects=len(packet["subjects"]), leads=sum(bool(x) for x in packet["leads"].values()),
                days=sum(ordinal(b)-ordinal(a)+1 for _, _, a, b in packet["queries"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
