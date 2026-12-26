"""Compare separate, public, minute-resolution results with the fixed SEC evidence. No clock replacement."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from deepstock.data.store import write_json
from deepstock.research.provenance import text_sha256
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.report_sec_exhibit_history import KINDS, fixed, inspect, original_columns
from scripts.report_sec_source_pilot import (
    CLOCKS, DOCS, GUIDANCE, LAG, LATE, MATCHES, WIRES, check_clock, matched_clocks, require, table,
)

SOURCE = "us-publisher-times-20261227.csv"
READING = "213d7deeee1222af4dea70cd968f5c364d0ca37e1d9d34caf9f72f14532f3004"
HISTORY = "d0cb1f3c2d196655c7b7dba7a804b985ebb38485c8204111df4f4001c9b1d4b2"
INDICES = "bf6405f2f8a07a5479b62d578e5de1bc4c660207775bcbb57e4e5066a5084865"
HOSTS = {"issuer": {"www.goldmansachs.com"}, "wire": {"www.prnewswire.com", "www.globenewswire.com"},
         "syndicated": {"www.nasdaq.com", "investor.wedbush.com", "markets.financialcontent.com",
                        "markets.chroniclejournal.com"}}
VALUES = ("basic", "diluted", "prior_basic", "prior_diluted")


def public(path):
    require(text_sha256(path) == READING, "Different public clock file")
    with path.open(encoding="ascii", newline="") as src:
        rows = list(csv.DictReader(src))
    indices = [int(r["index"]) for r in rows]
    require(pin(indices) == INDICES and len(rows) == len(set(indices)) == len({r["source"] for r in rows}) == 37
            and len({r["accession"] for r in rows}) == 37, "Changed public observation set")
    for r in rows:
        url = urlsplit(r["source"])
        require(url.scheme == "https" and url.netloc in HOSTS.get(r["kind"], set()) and not url.fragment
                and date.fromisoformat(r["prior_end"]) < date.fromisoformat(r["end"]) < date.fromisoformat(r["publication_day"])
                and r["issuer"] and r["form"] in ("10-Q", "10-K")
                and (r["wire"] in {"BusinessWire", "PRNewswire", "GlobeNewswire"} if r["kind"] != "issuer"
                     else not r["wire"]), "Invalid distributor or fiscal period")
    return dict(zip(indices, rows, strict=True))


def interval(row, accepted, session):
    """Check the whole displayed minute. At 08:30 plus 30 minutes, today's strict cutoff has passed."""
    require(accepted.utcoffset() == timedelta(0) and session == sessions.assign_session(
        max(sessions.sec_public_at(accepted, "8-K"), accepted + LAG))[0], "Changed SEC session")
    dated = date.fromisoformat(row["publication_day"])
    require(abs((dated - accepted.astimezone(sessions.NEW_YORK).date()).days) <= 1, "Different release day")
    if row["kind"] == "issuer":
        require(not row["clock_et"] and not row["zone"], "Unverified issuer time")
        return dict(relation="unknown", decision="unknown", bounds=[])
    require(row["kind"] in ("wire", "syndicated") and re.fullmatch(r"[0-2]\d:[0-5]\d", row["clock_et"]),
            "Unsupported public clock")
    local = datetime.fromisoformat(row["publication_day"] + "T" + row["clock_et"]).replace(tzinfo=sessions.NEW_YORK)
    require(row["zone"] in ("ET", local.tzname()) and local.utcoffset() == local.replace(fold=1).utcoffset()
            and local.astimezone(timezone.utc).astimezone(sessions.NEW_YORK) == local,
            "Missing zone, DST ambiguity or wrong daylight offset")
    first = local.astimezone(timezone.utc)
    stop = first + timedelta(minutes=1)
    relation = "earlier" if stop <= accepted else "later" if first > accepted else "same_minute"
    bounds = [sessions.assign_session(t + LAG)[0] for t in (first, stop - timedelta(microseconds=1))]
    decision = "uncertain" if bounds[0] != bounds[1] else (
        "earlier" if bounds[0] < session else "same" if bounds[0] == session else "later")
    observed = check_clock(dict(row, acceptance_utc=accepted.isoformat(), recorded_session=session.isoformat()))
    require(observed["relation"] == relation and observed["candidate_session"] == bounds[0].isoformat(),
            "Disagreement with original timing method")
    return dict(relation=relation, decision=decision, bounds=[v.isoformat() for v in bounds],
                begin=first.isoformat(), stop_exclusive=stop.isoformat())


def compare(row, now, prior):
    """Current and previous total basic and diluted EPS. Never complete a page from a linked file."""
    if row["reading"] == "incomplete":
        require(row["columns"] == "none" and not any(row[k] for k in VALUES)
                and row["note"] in ("separate_pdf", "continuing_only"), "Unsupported public source field")
        return "incomplete"
    require(row["reading"] == "signed" and row["columns"] in (
        ("last_two",) if row["form"] == "10-K" else ("two", "first_two")), "Wrong column group")
    status = {}
    for columns, prefix, end in ((now, "", row["end"]), (prior, "prior_", row["prior_end"])):
        require(len(columns) == 2 and {c["kind"] for c in columns} == set(KINDS)
                and all(c["end"] == end and c["form"] == row["form"] for c in columns),
                "Different exhibit date or concepts")
        for col in columns:
            key = prefix + col["kind"]
            require(re.fullmatch(r"-?\d+\.\d{2}", row[key]), "Missing signed USD amount")
            status[key] = Decimal(row[key]) == Decimal(col["signed"])
    return "all_four" if all(status.values()) else "different"


def pair(row, item, earlier, source, prior, history):
    i = int(row["index"])
    require(i == item["index"] == history["index"] and history["full"] and
            row["accession"] == item["accession"] and row["form"] == item["form"] == source["form"]
            and row["end"] == item["period"] == source["period"] and row["prior_end"] == prior["period"]
            and int(history["issuer"]) == int(source["cik"]) == int(item["cik"]) == int(prior["cik"]),
            "Different accession, issuer or period")
    clock = history["clock"]
    result = interval(row, datetime.fromisoformat(item["accepted"]), date.fromisoformat(clock["session"]))
    if earlier:
        previous = check_clock(earlier)
        require(all(row[k] == earlier[k] for k in ("accession", "clock_et", "publication_day", "kind"))
                and row["source"].removesuffix("?Language=english") == earlier["source"]
                and result["relation"] == previous["relation"] and result["decision"] == previous["decision"],
                "Prior public clock changed")
    require((not earlier) == (clock["public"] == "no_record"), "Different first review")
    now, old, state = original_columns(item["cells"], row["form"], row["end"], row["prior_end"])
    require(state == "located", "Missing original EPS exhibit columns")
    return dict(index=i, accession=row["accession"], form=row["form"], source=row["kind"], prior=bool(earlier),
                published=result, original=clock["session"], periodic=clock["current"], possible=clock["possible"],
                relation=result["relation"], decision=result["decision"], reading=compare(row, now, old),
                exhibit=item["source"]["version"], publisher=pin(row))


def summarize(rows):
    return dict(events=len(rows), timed=sum(bool(r["published"]["bounds"]) for r in rows),
                verified_fields=4 * sum(r["reading"] == "all_four" for r in rows),
                **{key: dict(Counter(r[key] for r in rows)) for key in ("source", "relation", "decision", "reading")},
                earlier=[r["index"] for r in rows if r["decision"] == "earlier"],
                same_minute=[r["index"] for r in rows if r["relation"] == "same_minute"])


def report(output=OUTPUT, path=DOCS / SOURCE, *, save=False):
    rows = public(path)
    baseline = json.loads((output / "exhibit-history" / (HISTORY + ".json")).read_bytes())
    require(pin(baseline) == HISTORY and baseline["holdout_locked"] and not baseline["strategy_input_approved"]
            and not baseline["historical_delivery_verified"] and not baseline["trials_run"]
            and baseline["records"] == inspect(output), "Original filings no longer reproduce")
    history = {r["index"]: r for r in baseline["records"] if r["full"]}
    require(list(rows) == list(history), "Different corroborated event set")
    _, events, _ = fixed(output)
    pairs = frozen()
    old, wires = table(CLOCKS, GUIDANCE | LATE), table(WIRES, MATCHES)
    matched_clocks(wires, old)
    public_times = wires | old
    checked = [pair(r, events[i], public_times.get(i), pairs[i]["current"], pairs[i]["candidates"][0], history[i])
               for i, r in rows.items()]
    possible = [r for r in checked if r["possible"]]
    require([r["index"] for r in possible] == [120, 129, 186, 188]
            and sum(r["prior"] for r in checked) == 15, "Different review priority set")
    packet = dict(records=checked, public=READING, history=HISTORY, historical_delivery_verified=False,
                  strategy_input_approved=False, timing_adjustments=0, holdout_locked=True, trials_run=0)
    if save:
        dest = output / "publishers" / (pin(packet) + ".json")
        if not dest.exists():
            write_json(dest, packet)
        require(json.loads(dest.read_bytes()) == packet, "Changed publisher register")
    return dict(all=summarize(checked), prior=summarize([r for r in checked if r["prior"]]),
                new=summarize([r for r in checked if not r["prior"]]), possible=summarize(possible),
                by_form={form: summarize([r for r in checked if r["form"] == form]) for form in ("10-K", "10-Q")},
                evidence=pin(packet), historical_delivery_verified=False, strategy_input_approved=False,
                timing_adjustments=0, holdout_locked=True, trials_run=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=OUTPUT)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.output, save=args.save), sort_keys=True))
