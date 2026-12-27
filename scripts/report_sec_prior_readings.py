"""Read only verified earlier filings, without using current periodic reports, clocks or comparisons."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, pin, receipt
from scripts.report_sec_eps_comparisons import statement
from scripts.report_sec_exhibit_history import within_year
from scripts.report_sec_exhibit_only import KINDS, token
from scripts.report_sec_periodic_eps import scan, select
from scripts.report_sec_periodic_sections import check_facts, structural
from scripts.report_sec_primary_windows import locked
from scripts.report_sec_prior_metadata import EARLIER, LOCKS, eligible, require

READINGS = "858e84432aeb5c195144988591d08787436c795283d178c01153e85cd820751d"


def statement_check(body, row):
    from lxml import etree

    facts = structural(body)["facts"]
    identity = check_facts(facts, row)
    terms = scan(body, row)
    amounts = {k: {"prior": select(terms, k, row["form"], row["period"])} for k in KINDS}
    start = within_year(row["form"], amounts, "prior", row["period"])
    if start:
        doc = etree.HTML(body.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
        common = statement(doc, row, terms, amounts, "prior")
    else:
        common = dict(positions={}, common=[])
    return dict(identity=identity, header=pin(facts), terms=pin(terms), start=start,
                statuses={k: v["prior"]["state"] for k, v in amounts.items()}, table=common,
                counts={k: v["prior"]["selected"] for k, v in amounts.items()},
                amounts={k: token(v["prior"]["signed"]) if v["prior"]["state"] == "unique" else None
                         for k, v in amounts.items()})


def verdict(item, opening, data):
    values = {k: "unverified" if data["amounts"][k] is None else
              "same" if data["amounts"][k] == item["values"][k] else "different" for k in KINDS}
    reasons = []
    if not opening:
        reasons.append("registrant")
    if not item["visible"]:
        reasons.append("not_visible")
    if data["identity"] != "single":
        reasons.append("earlier_issuer")
    if "unverified" in values.values():
        reasons.append("uncertain")
    if not data["start"]:
        reasons.append("duration")
    if not data["table"]["common"]:
        reasons.append("statement")
    if "different" in values.values():
        reasons.append("different")
    return dict(status=reasons[0] if reasons else "verified", reasons=reasons, values=values)


def inspect(output):
    root = locked(output / "exhibit-earlier", EARLIER)
    require(not root["current_periodic_inputs"], "Unexpected current-period inputs")
    store, results, files = DataStore(output), [], {}
    for event in root["records"]:
        accepted = datetime.fromisoformat(event["acceptance"])
        items = []
        for entry in event["comparisons"]:
            item = {k: entry[k] for k in ("group", "form", "strict", "locations", "latest", "end", "visible")}
            if entry["status"] != "unique" or not entry["retained"]:
                items.append(dict(item, status=entry["status"] if entry["status"] != "unique" else "unavailable"))
                continue
            source, = entry["originals"]
            when = datetime.fromisoformat(source["accepted"])
            require(not entry["amendments"] and source["cik"] == event["cik"]
                    and source["period"] == item["end"] and source["form"] == item["form"]
                    and eligible(when, date.fromisoformat(source["filed"]), accepted),
                    "Earlier filing is not unique or not strictly earlier")
            key = pin(source)
            if key not in files:
                raw, evidence = receipt(output, store, source)
                require(datetime.fromisoformat(evidence["observed_at"]) > when, "Impossible retrieval date")
                files[key] = dict(statement_check(raw, source), original=pin(evidence))
            reading = verdict(entry, event["single"], files[key])
            items.append(dict(item, key=key, **reading))
        results.append(dict(i=event["i"], cik=event["cik"], single=event["single"], comparisons=items))
    return dict(records=results, readings=files, source=EARLIER, **LOCKS)


def summarize(packet):
    results = {}
    for name in ("10-Q", "10-K", "original", "repeat"):
        values = [(r["i"], r["cik"], v) for r in packet["records"] for v in r["comparisons"]
                  if (v["group"] == name or (v["group"] == "original" and v["form"] == name))]
        matches = [(i, cik, v) for i, cik, v in values if v["status"] == "verified"]
        results[name] = dict(pairs=len(values), events=len({i for i, _, _ in values}),
                             statuses=Counter(v["status"] for _, _, v in values),
                             reasons=Counter(w for _, _, v in values for w in v.get("reasons", [])),
                             read=Counter(t for _, _, v in values for t in v.get("values", {}).values()),
                             verified=len({i for i, _, _ in matches}), issuers=len({c for _, c, _ in matches}),
                             strict=sum(v["strict"] for _, _, v in matches))
    require(len(packet["records"]) == 200 and results["original"]["events"] == 44
            and results["original"]["pairs"] == 57 and results["repeat"]["pairs"] == 1, "Wrong denominators")
    return dict(proof=pin(packet), files=len(packet["readings"]), groups=results, **LOCKS)


def report(output=OUTPUT, *, save=False):
    packet = inspect(output)
    result = summarize(packet)
    require(result["proof"] == READINGS, "Changed pre-event comparisons")
    if save:
        path = output / "exhibit-earlier-readings" / (result["proof"] + ".json")
        if not path.exists():
            write_json(path, packet)
        require(json.loads(path.read_bytes()) == packet, "Different earlier readings")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
