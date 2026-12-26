"""Offline review of distinct source clocks with no claims about historical delivery."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
import json
from pathlib import Path

from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, documents, frozen, pin
from scripts.report_sec_navigation import KINDS, NAVIGATION, SECTIONS, totals
from scripts.report_sec_periodic_coverage import read_tables, timing
from scripts.report_sec_source_pilot import (
    CALLS, CLOCKS, GUIDANCE, LAG, LATE, MATCHES, WIRES, call_bounds, check_clock,
    matched_clocks, require, table,
)


def lower_bound(accepted, filed):
    """An earliest *possible* decision day, without imputing any time on the filing date."""
    require(accepted.utcoffset() == timedelta(0) and filed >= accepted.astimezone(sessions.NEW_YORK).date(),
            "Different filing day or non-UTC acceptance")
    day = sessions.assign_session(accepted + LAG)[0]
    require((filed - day).days <= 31, "Unexpected gap between acceptance and filing")
    while day < filed:
        day = sessions.next_session(day)
    require(day >= filed and accepted + LAG < sessions.decision_cutoff(day), "Date or allowance not satisfied")
    prior = sessions.previous_session(day)
    require(prior < filed or accepted + LAG >= sessions.decision_cutoff(prior), "Missed earlier eligible day")
    return day


def spacing(lower, day):
    require(sessions.is_xnys_session(lower) and sessions.is_xnys_session(day), "Off-calendar session")
    if lower <= day:
        return "by_original"
    count = len(sessions.sessions_between(day, lower)) - 1
    require(count >= 1, "Empty session difference")
    return "one" if count == 1 else "two_to_five" if count <= 5 else "six_to_twenty" if count <= 20 else "over_twenty"


def questions(call, day):
    if call is None or call["coverage"] not in ("qa", "indexed_qa"):
        return "not_verified"
    end = call["scheduled_end_et"]
    effective = datetime.strptime(call["call_day"] + (end or call["clock_et"]), "%Y-%m-%d%H:%M")
    when = effective.replace(tzinfo=sessions.NEW_YORK) + LAG
    return "not_excluded" if when < sessions.decision_cutoff(day) else "too_late"


def pair_evidence(event, files, nav):
    if not event["current"] or len(event["candidates"]) != 1:
        return dict(pair=False, both_fields=False, corroborated=False, single=False)
    newer, older = event["current"], event["candidates"][0]
    require((newer["cik"], newer["form"]) == (older["cik"], older["form"]) and
            older["period"] < newer["period"] and older["accepted"] < newer["accepted"]
            and older["filed"] <= newer["filed"], "Chronology or issuer mismatch")
    ids = (newer["url"], older["url"])
    both = all(files[k][s]["status"] == "long" for s in KINDS for k in ids)
    links = both and all(nav[k][s]["status"] == "both" for s in KINDS for k in ids)
    return dict(pair=True, both_fields=both, corroborated=links, single=all(files[k]["identity"] == "single" for k in ids))


def assess(event, source, files, nav, clock=None, call=None):
    d = date.fromisoformat(source["session"])
    actual = datetime.fromisoformat(source["results_accepted_utc"])
    require(event["index"] == int(source["index"]) and event["session"] == source["session"]
            and d == sessions.assign_session(max(sessions.sec_public_at(actual, "8-K"), actual + LAG))[0],
            "Changed 8-K decision clock")
    if clock:
        require(clock["accession"] == source["accession"] and clock["recorded_session"] == source["session"]
                and datetime.fromisoformat(clock["acceptance_utc"]) == actual, "Wrong issuer release")
    public = check_clock(clock) if clock else {}
    day = date.fromisoformat(public["candidate_session"]) if public.get("candidate_session") else None
    if call:
        require(call["accession"] == source["accession"], "Different call and event")
    current = event["current"]
    code = "no_current"
    comparison = None
    if current:
        accepted, filed = datetime.fromisoformat(current["accepted"]), date.fromisoformat(current["filed"])
        require(accepted == datetime.fromisoformat(source["accepted_utc"]) and source["filed"] == current["filed"]
                and current["form"] == source["form"] and current["url"] == source["source"],
                "Wrong periodic release")
        lower = lower_bound(accepted, filed)
        code = spacing(lower, d)
        require((code == "by_original") == timing(accepted, filed, d, actual)[0].endswith("_possible"),
                "Different original periodic time screen")
        if day:
            comparison = "possible" if lower <= day else "too_late"
    return dict(pair_evidence(event, files, nav), form=source["form"], lag=code, public_periodic=comparison,
                release=public.get("decision", "unreviewed"), questions=questions(call, d),
                public_questions=questions(call, day) if day else None)


def summarize(records):
    results = Counter()
    details = defaultdict(Counter)
    for r in records:
        by_original = r["lag"] == "by_original"
        results["events"] += 1
        results["current"] += int(r["lag"] != "no_current")
        results["paired"] += int(r["pair"])
        results["prior_unpaired"] += int(not r["pair"] and r["lag"] != "no_current")
        results["fields"] += int(r["both_fields"])
        results["corroborated"] += int(r["corroborated"])
        results["periodic_not_excluded"] += int(by_original)
        results["with_both_fields"] += int(by_original and r["both_fields"])
        results["with_links"] += int(by_original and r["corroborated"])
        results["with_links_sole"] += int(by_original and r["corroborated"] and r["single"])
        possible = r["public_periodic"] == "possible"
        results["possible_by_public"] += int(possible)
        results["public_with_links"] += int(possible and r["corroborated"])
        results["questions_reviewed"] += int(r["questions"] != "not_verified")
        q = r["questions"] == "not_excluded"
        results["possible_questions"] += int(q)
        results["periodic_and_questions"] += int(by_original and q)
        results["links_and_questions"] += int(by_original and q and r["corroborated"])
        results["public_questions"] += int(r["public_questions"] == "not_excluded")
        results["common_public_bound"] += int(possible and r["public_questions"] == "not_excluded")
        details[r["form"] or "missing"][r["lag"]] += 1
    return dict(counts=results, sessions=details, release=Counter(r["release"] for r in records))


def report(output=OUTPUT):
    paired = frozen()
    files = json.loads((output / "section-index" / (SECTIONS + ".json")).read_bytes())
    nav = json.loads((output / "navigation" / (NAVIGATION + ".json")).read_bytes())
    require(pin(files) == SECTIONS and pin(nav) == NAVIGATION and documents(paired).keys() == files.keys() == nav.keys(),
            "Unverified filing structure")
    _, sources = read_tables()
    clocks = table(CLOCKS, GUIDANCE | LATE)
    wires = table(WIRES, MATCHES)
    calls = table(CALLS, GUIDANCE)
    cross = matched_clocks(wires, clocks)
    earlier = call_bounds(calls, clocks)
    public = wires | clocks
    events = [assess(event, row, files, nav, public.get(i), calls.get(i))
              for i, (event, row) in enumerate(zip(paired, sources, strict=True))]
    all_rows = summarize(events)
    guidance = summarize([events[i] for i in sorted(GUIDANCE)])
    originals = totals(paired, files, nav)
    require(len(events) == 200 and all_rows["counts"]["periodic_not_excluded"] == 40 and
            all_rows["counts"]["with_links"] == originals["timing"]["original_clock"]["both_long_linked"] == 8
            and len(public) == 47 and cross["also_in_targeted_review"] == 5 and
            guidance["counts"]["possible_questions"] == earlier["with_questions"]["not_ruled_out"] == 5,
            "Incomplete or changed reference sample")
    require(pin([events, SECTIONS, NAVIGATION]) == "d241e9e5c651bff97bcefc137df24561b762d61b474131cecc53aff2139e77c0",
            "Unexpected event clock evidence")
    return dict(all_events=all_rows, guidance=guidance, public=summarize([events[i] for i in sorted(public)]),
                early=summarize([r for r in events if r["release"] == "earlier"]),
                inputs=pin([events, SECTIONS, NAVIGATION]), timing_adjustments=0, historical_receipt_proven=False,
                strategy_input_approved=False, holdout_locked=True, trials_run=0, orders_authorized=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=OUTPUT)
    print(json.dumps(report(cli.parse_args().output), sort_keys=True))
