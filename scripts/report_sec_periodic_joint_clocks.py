"""Compare earlier quarterly references to the fixed development event clocks. Offline, no scoring."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from scripts.capture_sec_periodic_pairs import documents, frozen, manifest
from scripts.report_sec_filing_day import clock
from scripts.report_sec_information_timing import (
    CALLS, CLOCKS, GUIDANCE, LATE, MATCHES, NAVIGATION, SECTIONS, WIRES, assess, read_tables, sessions, table, timing,
)
from scripts.report_sec_periodic_annual_navigation import (
    ANNUALS, GUARDS, OUTPUT, PROOF as ANCHORS, QUEUE, ROOT, SECTIONS as RISK, pin, previous, require, source_list,
    write_json,
)
from scripts.report_sec_periodic_sections import RECEIPTS
from scripts.report_sec_prior_outlook_calendar import TIMING, locked


STUDY = "d241e9e5c651bff97bcefc137df24561b762d61b474131cecc53aff2139e77c0"
PROOF = "3d90a6e1235b50d7a7d7d53439bc3c3fdbe796780037d32e19d666ba237f0f41"


def stamp(doc, receipt, deadline):
    require(doc["url"] == receipt["url"], "Different document receipt")
    accepted = datetime.fromisoformat(doc["accepted"])
    filed = date.fromisoformat(doc["filed"])
    state, earliest = clock(accepted, filed)
    observed = datetime.fromisoformat(receipt["observed_at"])
    require(observed.tzinfo is not None and deadline.tzinfo is not None and accepted < observed,
            "Missing or impossible observation")
    return dict(identity=pin(doc), receipt=pin(receipt), accepted=doc["accepted"], filing=doc["filed"],
                observed=receipt["observed_at"], state=state, earliest=earliest.isoformat(),
                possible=earliest < deadline, arrived=observed < deadline)


def cited(quarter, annual, cut, calendar, references):
    require(quarter["form"] == "10-Q" and annual["form"] == "10-K" and annual["cik"] == quarter["cik"]
            and annual["filed"] < quarter["filed"] and annual["period"] < quarter["period"]
            and datetime.fromisoformat(annual["accepted"]) < datetime.fromisoformat(quarter["accepted"]),
            "Non-prior or unrelated annual")
    original = calendar[quarter["url"]]
    item = stamp(annual, references[annual["url"]]["receipt"], cut)
    q = datetime.fromisoformat(quarter["accepted"])
    return dict(item, prior_to_q=datetime.fromisoformat(item["earliest"]) < q,
                observed_by_q=datetime.fromisoformat(item["observed"]) < q,
                received_before_q_copy=datetime.fromisoformat(item["observed"]) <
                datetime.fromisoformat(original["observed_at"]))


def reconcile(event, source, period, earlier, h4, registration, section, nav):
    i = event["index"]
    current = event["current"]
    require(i == int(source["index"]) == int(period["index"]) == h4["i"] == registration["index"] == section["index"]
            and event["session"] == source["session"] == h4["session"]
            and source["accession"] == period["accession"] == h4["accession"] and int(source["cik"]) == h4["cik"]
            and section["source"] == pin(registration) and section["status"] == registration["status"],
            "Event, periodic report or reference mismatch")
    require(bool(current) == bool(period["period"]) == (earlier["lag"] != "no_current")
            and earlier["pair"] == (len(event["candidates"]) == 1), "Missing report or comparator")
    if current:
        require((current["period"], current["accession"], current["cik"]) ==
                (period["period"], source["report_accession"], h4["cik"]), "Wrong issuer or period")
    both = bool(section.get("both"))
    require((nav is not None) == both and (not both or (nav["source"] == pin(section)
            and nav["combined"] == section["combined"] and nav["mapped"] == section["mapped"])),
            "Annual navigation scope changed")
    joint = h4["intersection"]
    possible = earlier["lag"] == "by_original"
    require(h4["possible"] == possible and (not joint or possible), "Conflicting 8-K time checks")
    return dict(index=i, source=pin([event, source, period, earlier, h4, section, nav]), status=section["status"],
                lag=earlier["lag"], possible=possible, long_linked=earlier["corroborated"], public=earlier["release"],
                intersection=joint["tier"] if joint else None, annual_links=sum(bool(x) for x in registration["annuals"]),
                both=both, mapped=bool(section.get("mapped")), combined=bool(section.get("combined")),
                unqualified=bool(section.get("unqualified")), qualified=bool(section.get("qualified")))


def inspect():
    pairs = frozen()
    reports = documents(pairs)
    refs = {key: json.loads((OUTPUT / "receipts" / (pin(doc)+".json")).read_bytes()) for key, doc in reports.items()}
    require(manifest(refs) == json.loads((OUTPUT / "verified.json").read_bytes()) and pin(refs) == RECEIPTS,
            "Changed archived periodic receipts")
    files = previous(OUTPUT / "section-index", SECTIONS)
    links = previous(OUTPUT / "navigation", NAVIGATION)
    require(files.keys() == links.keys() == reports.keys(), "Periodic documents changed")
    periods, sources = read_tables()
    public = table(WIRES, MATCHES) | table(CLOCKS, GUIDANCE | LATE)
    calls = table(CALLS, GUIDANCE)
    original = [assess(p, s, files, links, public.get(i), calls.get(i))
                for i, (p, s) in enumerate(zip(pairs, sources, strict=True))]
    require(pin([original, SECTIONS, NAVIGATION]) == STUDY, "Earlier timing upper bound changed")
    h4 = locked(OUTPUT / "timely-reconciliation", TIMING)["records"]
    queue = source_list()
    verified = previous(ROOT / "verified", ANNUALS)["records"]
    notes = previous(ROOT / "section-audit", RISK)
    navigation = previous(ROOT / "navigation", ANCHORS)
    anchors = {r["index"]: r for r in navigation["pairs"]}
    require(pin(queue) == QUEUE and queue["linked"].keys() == notes["links"].keys()
            and queue["annuals"].keys() == verified.keys() == notes["records"].keys() and len(anchors) == 56,
            "Different annual assignments")
    records = []
    for event, src, period, old, other, reg, risk in zip(
            pairs, sources, periods, original, h4, queue["events"], notes["events"], strict=True):
        row = reconcile(event, src, period, old, other, reg, risk, anchors.get(event["index"]))
        day = date.fromisoformat(event["session"])
        cutoff = sessions.decision_cutoff(day)
        actual = datetime.fromisoformat(src["results_accepted_utc"])
        selected = [event["current"]]+event["candidates"] if event["current"] else []
        clocks = [stamp(doc, refs[doc["url"]], cutoff) for doc in selected]
        status = None
        if clocks:
            report = selected[0]
            state, changed, order = timing(datetime.fromisoformat(report["accepted"]),
                                           date.fromisoformat(report["filed"]), day, actual)
            status = dict(state=state, shifted=changed, order=order)
            require(row["possible"] == clocks[0]["possible"] == state.endswith("_possible"),
                    "Inconsistent filing-day or lag check")
        annuals = []
        if row["status"] == "quarterly":
            for doc, target in zip(selected, reg["annuals"], strict=True):
                require(queue["linked"].get(doc["url"]) == target, "Wrong annual assigned")
                if target is None:
                    annuals.append(None)
                    continue
                evidence = notes["links"][doc["url"]]
                require(evidence["quarter"] == pin(doc) and evidence["annual"] == target, "Wrong quarterly link")
                record = cited(doc, queue["annuals"][target], cutoff, refs, verified)
                record["before_8k"] = datetime.fromisoformat(record["earliest"]) < actual
                annuals.append(record)
        valid = [v for v in annuals if v is not None]
        require(len(valid) == row["annual_links"] and row["both"] == (len(valid) == 2), "Different annual counts")
        bundle = row["both"] and len(clocks) == 2
        records.append(dict(row, cutoff=cutoff.isoformat(), accepted=src["results_accepted_utc"], category=status,
                            periodic=clocks, annuals=annuals, all_possible=bundle and all(v["possible"] for v in clocks+valid),
                            all_arrived=bundle and all(v["arrived"] for v in clocks+valid)))
    require(len(records) == 200 and sum(r["possible"] for r in records) == 40 and
            sum(r["combined"] for r in records) == 20 and sum(r["annual_links"] for r in records) == 122,
            "Changed group coverage")
    return dict(host="quantitative", inputs=[STUDY, RECEIPTS, TIMING, QUEUE, ANNUALS, RISK, ANCHORS],
                records=records, outcomes_examined=False, **GUARDS)


def profile(rows):
    current = [r["category"] for r in rows if r["category"]]
    cited = [v for r in rows for v in r["annuals"] if v]
    return dict(events=len(rows), linked=len(cited), earlier=sum(r["prior_to_q"] for r in cited),
                before_8k=sum(r["before_8k"] for r in cited), prior_copy=sum(r["received_before_q_copy"] for r in cited),
                prior_received=sum(r["observed_by_q"] for r in cited), local=sum(v["arrived"] for r in rows
                for v in r["periodic"]+r["annuals"] if v), filings=Counter(c["state"] for c in current),
                shifted=sum(c["shifted"] for c in current), order=Counter(c["order"] for c in current),
                lag=Counter(r["lag"] for r in rows), timely=sum(r["possible"] for r in rows),
                both=sum(r["both"] for r in rows), mapped=sum(r["mapped"] for r in rows),
                long_linked=sum(r["long_linked"] for r in rows), combined=sum(r["combined"] for r in rows),
                no_qualifier=sum(r["unqualified"] for r in rows), joint=sum(r["all_possible"] for r in rows),
                arrived=sum(r["all_arrived"] for r in rows), h4=Counter(r["intersection"] for r in rows if r["intersection"]))


def counts(doc):
    rows = doc["records"]
    groups = dict(all=rows, paired=[r for r in rows if r["status"] == "quarterly"],
                  both=[r for r in rows if r["both"]], combined=[r for r in rows if r["combined"]],
                  possible=[r for r in rows if r["possible"]], intersection=[r for r in rows if r["intersection"]],
                  timed_both=[r for r in rows if r["all_possible"]],
                  timed_combined=[r for r in rows if r["combined"] and r["all_possible"]],
                  public_earlier=[r for r in rows if r["public"] == "earlier"])
    return {k: profile(v) for k, v in groups.items()}


def report(*, save=False):
    packet = inspect()
    require(pin(packet) == PROOF, "Different annual reference clocks")
    if save:
        path = ROOT / "joint-clocks" / (PROOF+".json")
        if not path.exists():
            write_json(path, packet)
        require(previous(path.parent, PROOF) == packet, "Different saved clock evidence")
    return dict(proof=PROOF, counts=counts(packet), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
