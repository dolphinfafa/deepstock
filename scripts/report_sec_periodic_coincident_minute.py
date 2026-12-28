"""Bound the unique release minute containing both acceptances. Offline Windows review."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
import json

from scripts import report_sec_observed_clocks as local
from scripts.report_sec_periodic_public_bounds import (
    DOCUMENTS, GUARDS, LAG, OUTPUT, PROOF as PRESS, ROOT, comparison, observations, pin, previous,
    read_tables, require, sessions, span, write_json,
)


PROOF = "f3c1a75f04ab7117ef0f9d590807eef8923926bab8b98b66da7f97e79eb68f24"
WIRE = "https://www.prnewswire.com/news-releases/garmin-announces-first-quarter-2024-results-302132614.html"


def partition(begin, stop, accepted, periodic, earliest, deadline):
    require(all(r.utcoffset() == timedelta(0) and not r.microsecond
                for r in (begin, stop, accepted, periodic, earliest, deadline))
            and begin.second == 0 and stop-begin == timedelta(minutes=1)
            and begin < accepted < periodic < stop and LAG == timedelta(minutes=30),
            "Expected distinct interior SEC clocks and a full public minute")
    bound = max(sessions.sec_public_at(accepted, "8-K"), accepted+LAG, earliest)
    require(bound == earliest == periodic+LAG and stop+LAG < deadline, "Conflicting latest clock")
    i, j = [(v-begin).seconds for v in (accepted, periodic)]
    return dict(first=begin.isoformat(), stop_exclusive=stop.isoformat(), acceptance_gap_seconds=j-i,
                alternatives=[["before", 0, i, True, False], ["at_8k", i, i, True, True],
                              ["between", i, j, False, False], ["at_q", j, j, True, True],
                              ["after", j, 60, False, False]],
                earliest_inclusive=bound.isoformat(), latest_exclusive=(stop+LAG).isoformat(),
                remaining=span(deadline, begin+LAG, stop+LAG, bound), deadline=deadline.isoformat())


def receipts(row, study):
    periods = study["periodic"] + study["annuals"]
    require(row["accession"] == "0000950170-24-050880" and row["cutoff"] == study["cutoff"]
            and len(periods) == 4 and all(v and not v["arrived"] and
            local.utc(v["observed"]) > local.utc(row["cutoff"]) for v in periods), "Different local archive")
    times = {}
    for label in ("primary", "chosen", "current", "prior"):
        items = row[label]
        require(len(items) == 1 and items[0][0] and items[0][2] == "later" and
                local.utc(items[0][1]) > local.utc(row["cutoff"]), "Missing or timely observation")
        times[label] = items[0][1]
    require(not row["additional"] and [times["current"], times["prior"]] ==
            [v["observed"] for v in periods[:2]], "Earlier quarterly evidence changed")
    return dict(local=pin(row), observed=times, annuals=[r["observed"] for r in periods[2:]])


def inspect():
    prior = previous(ROOT / "public-bounds", PRESS)
    study = previous(ROOT / "joint-clocks", DOCUMENTS)
    matched = [r for r in prior["records"] if r.get("relative") == "same_minute"]
    require(len(prior["records"]) == len(study["records"]) == 200 and len(matched) == 1 and
            matched[0]["index"] == 60 and matched[0]["public_8k"] == "same_minute" and
            matched[0]["joint"] and matched[0]["combined"], "Different minute overlap")
    public, _ = observations()
    _, reports = read_tables()
    event, source, item = reports[60], public[60], study["records"][60]
    require(int(event["index"]) == int(source["index"]) == item["index"] == 60
            and event["accession"] == source["accession"] == "0000950170-24-050880"
            and event["report_accession"] == "0000950170-24-050879" and event["cik"] == "1121788"
            and event["form"] == "10-Q" and source["issuer"] == "Garmin" and source["source"] == WIRE
            and source["publication_day"] == event["session"] == "2024-05-01"
            and (source["clock_et"], source["zone"], source["kind"]) == ("07:00", "ET", "wire"),
            "Different issuer, filing, date or wire precision")
    rows = local.sec(OUTPUT)
    require(pin(local.count(rows, ("primary", "chosen", "additional", "current", "prior"))) ==
            local.PROOFS["sec"] and rows[60]["i"] == 60, "Changed filing receipts")
    kept = receipts(rows[60], item)
    a = local.utc(event["results_accepted_utc"])
    q = local.utc(event["accepted_utc"])
    earlier = item["periodic"] + item["annuals"]
    floor = max(local.utc(r["earliest"]) for r in earlier)
    day = date.fromisoformat(event["session"])
    deadline = local.utc(item["cutoff"])
    check = comparison(source, a, day)
    start, end = [local.utc(check[k]) for k in ("begin", "stop_exclusive")]
    require(a == local.utc(item["accepted"]) == local.utc("2024-05-01T11:00:11+00:00")
            and q == local.utc(earlier[0]["accepted"]) == local.utc("2024-05-01T11:00:29+00:00")
            and floor == local.utc(earlier[0]["earliest"]) and deadline == sessions.decision_cutoff(day),
            "Different SEC detail clocks, index or cutoff")
    result = partition(start, end, a, q, floor, deadline)
    require(result["remaining"] == matched[0]["window"], "Earlier public window changed")
    return dict(host="quantitative", inputs=[PRESS, DOCUMENTS, local.PROOFS["sec"], pin([source, event])],
                index=60, archive=kept, timing=result, timing_adjustments=0, outcomes_examined=False, **GUARDS)


def report(*, save=False):
    value = inspect()
    require(pin(value) == PROOF, "Changed publication minute or acceptance")
    if save:
        path = ROOT / "coincident" / (PROOF+".json")
        if not path.exists():
            write_json(path, value)
        require(previous(path.parent, PROOF) == value, "Changed minute comparison")
    return dict(proof=PROOF, timing=value["timing"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
