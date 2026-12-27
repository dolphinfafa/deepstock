"""Recheck the same two quarterly concepts in the registered later filing and preserve the original window."""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json

from deepstock.data.store import DataStore, digest
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, frozen, pin, receipt
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_assuming_earlier import EARLIER, EARLY_SINGLE, INDEX, PROOF, pick
from scripts.report_sec_exhibit_history import fixed, period_support
from scripts.report_sec_exhibit_only import KINDS, require, token
from scripts.report_sec_filing_day import clock
from scripts.report_sec_incomplete_alignment import COMPARISON, SAFETY
from scripts.report_sec_incomplete_publication import REVIEW
from scripts.report_sec_primary_windows import locked
from scripts.sec_assuming_dilution import DATES, ISSUER, compare, verify


PAIRED = "94d8c46e2c687d1d31a804b489a874557f5e5f78f5e761ac4f3cf929ae0e3b69"


def check_originals(rows, sources):
    require([s["period"] for s in sources] == DATES and all(s["cik"] == ISSUER and s["form"] == "10-Q"
            for s in sources), "Different original filings")
    for doc in sources:
        all_versions = [r for r in rows if r["form"] in ("10-Q", "10-Q/A") and r["report_date"] == doc["period"]
                        and "2022-01-01" <= r["filing_date"] <= "2024-12-31"]
        require(len(all_versions) == 1 and all_versions[0]["form"] == "10-Q"
                and all_versions[0]["accession"] == doc["accession"] and int(all_versions[0]["cik"]) == ISSUER,
                "Another original or an amendment")


def window(source, timing):
    accepted = datetime.fromisoformat(source["accepted"])
    state, public = clock(accepted, date.fromisoformat(source["filed"]))
    cutoff = sessions.decision_cutoff(date.fromisoformat(timing["session"]))
    require(state == "same" and cutoff < accepted < public and timing["signed"] and timing["timed_page"]
            and not timing["verified"] and timing["bound"] is None and not timing["possible"]
            and timing["notice_joint"] is None and timing["table_joint"] is None
            and 0 < timing["sec"][0] < timing["release"][0], "Changed sources, eligibility or window")
    return dict(accepted=source["accepted"], cutoff=cutoff.isoformat(), processed=public.isoformat(),
                raw_delay=int((accepted - cutoff).total_seconds()), delay=int((public - cutoff).total_seconds()),
                timely=False, page=pin(timing))


def match(values, reading, role):
    for kind in KINDS:
        check = values[kind][role]
        require(check["state"] == "unique" and reading["start"] == check["start"] and reading["end"] == check["end"]
                and reading["verified"][kind][2:] == [token(check["signed"]), check["selected"]],
                "Changed underlying period, count or sign")


def measure(output):
    early = locked(output / "assuming-earlier", EARLIER)
    prior = pick(locked(output / "incomplete-earlier", EARLY_SINGLE))
    view = pick(locked(output / "exhibit-incomplete", PROOF))["checks"]["10-Q"]
    old = pick(locked(output / "incomplete-alignment", COMPARISON))
    time = pick(locked(output / "incomplete-publication", REVIEW))
    require(early["sources"] == [EARLY_SINGLE, PROOF] and not early["current_periodic_inputs"]
            and early["exhibit"] == pin(view) and early["i"] == INDEX and early["cik"] == ISSUER
            and old["status"] == time["periodic"] == "matched" and old["earlier"] == time["earlier"] == "statement"
            and not old["eligible"] and not old["structure"]["complete"] and not old["possible"]
            and old["sec"] == time["sec"] and not old["joint"], "Wrong pre-registered controls")
    pair = frozen()[INDEX]
    _, events, statements = fixed(output)
    event, eps, source = events[INDEX], statements["events"][INDEX], pair["current"]
    require(pair["candidates"] == [early["filing"]] and pair["index"] == event["index"] == eps["index"] == INDEX
            and pair["session"] == time["session"] and source["accession"] == "0000773840-24-000082"
            and source["accepted"] == event["periodic_accepted"] and source["filed"] == event["filed"]
            and source["period"] == event["period"] and eps["all_single"] and event["cik"] == ISSUER
            and event["accession"] == early["accession"] and datetime.fromisoformat(event["accepted"])
            == datetime.fromisoformat(early["accepted"]) < datetime.fromisoformat(source["accepted"]),
            "Different filing, issuer or event")
    path = SOURCE / "submissions" / (str(ISSUER) + ".json")
    require(digest(path) == prior["archive"], "Changed submissions")
    check_originals(json.loads(path.read_bytes())["rows"], [early["filing"], source])
    store = DataStore(output)
    raw, ref = receipt(output, store, source)
    parsed, doc, terms = verify(raw, source)
    require(terms == statements["terms"][source["url"]] and parsed["table"] == early["primary"]["table"]
            and datetime.fromisoformat(ref["observed_at"]) > datetime.fromisoformat(source["accepted"]),
            "Changed document, observation or physical table order")
    both = {"prior": early["comparison"], "current": compare(parsed, doc, terms, source, view["main"]),
            "copy": compare(parsed, doc, terms, source, view["prior"])}
    evidence = period_support(output, store, source, eps, statements["terms"],
                              {"current": DATES[1], "copy": DATES[0]})
    evidence.update(period_support(output, store, early["filing"], eps, statements["terms"], {"prior": DATES[0]}))
    require([both[k]["column"] for k in ("prior", "current", "copy")] == [4, 4, 10], "Wrong year column")
    for role, check in both.items():
        match(eps, check, role)
        require(not evidence[role]["statement"] and evidence[role]["start"] == check["start"]
                and evidence[role]["digest"] == (early["body"] if role == "prior" else ref["body_sha256"]),
                "Changed prior statement rule, document or opening date")
    return dict(i=INDEX, cik=ISSUER, sources=[EARLIER, COMPARISON, REVIEW, PROOF], original=pin(old), filing=source,
                primary=parsed, document=pin(ref), positions=both, calendar=window(source, time),
                amounts=6, retained_veto=True, **SAFETY)


def report(output=OUTPUT, *, save=False):
    data = measure(output)
    require(pin(data) == PAIRED, "Changed subsequent observations")
    return dict(proof=preserve(output, "assuming-pair", data, save=save), amounts=data["amounts"],
                calendar=data["calendar"], retained_veto=True, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
