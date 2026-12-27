"""Reconcile pilot amendments and isolate uncertainty at the start of the original receipt window."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import timedelta
import html
import json
from pathlib import Path
import re
import sqlite3

from deepstock.data.disclosure_store import first_observation
from scripts.build_sec_event_history import document_url
from scripts.report_us_live_groups import (
    DEFAULT_ROOT, GUARDS, INITIAL, ISSUERS, PERIOD, TARGET, DataStore, anchor, candidates, elapsed, locked,
    parse_utc, pin, preserve, replay, require, sec_edgar, sessions, snapshot, source, stamp,
)

GROUPS = "58fb39b95bf35f7e193cf0ffb3b03258a093f4456b06a9e19e508c49b9379891"


def prior_days(day, width=PERIOD):
    """Calendar days before the index, collapsing equal EDGAR business-day distances."""
    options = {}
    d = day
    while len(options) < width:
        d -= timedelta(days=1)
        if sessions.is_edgar_business_day(d):
            distance = elapsed(d, day)
            require(0 < distance <= width, "Earlier anchor outside calendar scope")
            options[distance] = d
    return options


def scenarios(rows):
    """Only a group's most recent active anchor can affect its first in-window filing."""
    require(all(not r["amendment"] and stamp(r["public"]) >= INITIAL for r in rows)
            and len({r["public"] for r in rows}) == len(rows)
            and len({(r["cik"], r["kind"]) for r in rows}) == 1, "Incomplete or tied starting state")
    prior = prior_days(INITIAL)
    dates = [stamp(r["public"]) for r in rows]
    require(dates == sorted(dates), "Reversed filing dates")
    traces = {}
    for offset, last in {0: None, **prior}.items():
        parent = None if not offset else "outside"
        trace = []
        for r, d in zip(rows, dates, strict=True):
            if last is None or elapsed(last, d) > PERIOD:
                trace.append(None)
                last, parent = d, r["key"]
            else:
                trace.append(parent)
        traces[offset] = trace
    result = []
    for i, r in enumerate(rows):
        official = r["checks"]["public"]
        actual = traces[0][i]
        require(official["first"] == (actual is None) == r["original"]
                and official["parents"] == ([] if actual is None else [actual]),
                "Different unmodified group or parent")
        changes = [o for o, t in traces.items() if (t[i] is None) != (actual is None)]
        identity = [o for o, t in traces.items() if actual != t[i]]
        result.append(dict(key=r["key"], cik=r["cik"], kind=r["kind"], sample=r["sample"], tags=r["tags"],
                           left=official["left"], original=r["original"], first_changed=changes,
                           parent_changed=identity, parents=[t[i] for t in traces.values()]))
    return result


def boundary(rows):
    groups = defaultdict(list)
    expected = anchor(rows, "public")
    for r in rows:
        require(expected[r["key"], r["cik"]] == r["checks"]["public"] and not r["tied"],
                "Different clocks or simultaneous decisions")
        if not r["amendment"]:
            groups[r["cik"], r["kind"]].append(r)
    output = []
    for key in sorted(groups):
        output.extend(scenarios(sorted(groups[key], key=lambda r: parse_utc(r["public"]))))
    return output


def sensitivity(rows):
    by_group = defaultdict(list)
    for r in rows:
        by_group[r["cik"], r["kind"]].append(r)
    counts = [[sum(q["parents"][j] is None for q in grp) for j in range(PERIOD + 1)]
              for grp in by_group.values()]
    return dict(links=len(rows), groups=len(counts), first=sum(r["original"] for r in rows),
                lower=sum(map(min, counts)), upper=sum(map(max, counts)),
                first_sensitive=sum(bool(r["first_changed"]) and r["original"] for r in rows),
                next_sensitive=sum(bool(r["first_changed"]) and not r["original"] for r in rows),
                altered_parent=sum(bool(r["parent_changed"]) and not r["first_changed"] for r in rows),
                propagated=sum(bool(r["first_changed"]) and not r["left"] for r in rows),
                exposed=sum(r["left"] for r in rows))


def primary(raw, url, accession, cik, *, form="8-K/A"):
    """Use the original header directory and a single matching sequence-one document."""
    require(form in ("8-K", "8-K/A"), "Wrong operating form")
    parts = re.findall(r"<DOCUMENT>\s*(.*?)\s*</DOCUMENT>", html.unescape(raw), re.DOTALL | re.I)
    candidates = []
    for section in parts:
        ref = re.search(r"(?m)^<TYPE>\s*([^<\r\n]+)", section, re.I)
        if not ref or ref[1].strip().upper() != form:
            continue
        numbers = re.findall(r"(?mi)^<SEQUENCE>\s*(\d+)\s*$", section)
        filenames = re.findall(r"(?mi)^<FILENAME>\s*([^<\s]+)\s*$", section)
        links = re.findall(r'<a\s+href="([^"]+)">\s*Document\s+1\s*-\s*file:\s*([^<\s]+)\s*</a>', section, re.I)
        require(numbers == ["1"] and len(filenames) == 1 and links == [(filenames[0], filenames[0])],
                "Unverified sequence or link")
        name = filenames[0]
        require(re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,128}\.html?", name, re.I) and ".." not in name,
                "Unsafe primary link")
        origin = sec_edgar.header_url(cik, accession)
        target = document_url(cik, accession, name)
        require(origin == url and target.rsplit("/", 1)[0] == url.rsplit("/", 1)[0],
                "Outside the accession directory")
        candidates.append(target)
    require(len(candidates) == 1, "Ambiguous primary document")
    return candidates[0]


def header(db, store, file, party, holders):
    """Use a retained failed parse only as a separate, explicitly counterfactual check."""
    key = file["accession"]
    packet, sha, url = replay._load_capture(db, store, file["header_capture_version"], key)
    fields = sec_edgar.parse_filing_header(packet["body"], key)
    require(sha == party["evidence"] and file["form"] == fields["form"]
            and sorted({r["cik"] for r in fields["parties"] if r["role"] == "filer"}) == sorted(party["filers"])
            and set(holders) <= set(party["filers"]) and file["status"] in ("complete", "unparsed"),
            "Unverified filer")
    discovery, channel = first_observation(db, key)
    require(discovery <= parse_utc(packet["observed_at"]), "Header before first sighting")
    complete = file["status"] == "complete"
    accepted = sessions.parse_acceptance(fields["acceptance_raw"])
    if complete:
        require(fields["status"] == "complete" and fields["filed_date"] == file["filed_date"]
                and fields["items"] == json.loads(file["items_json"])
                and fields["period_of_report"] == file["period_of_report"]
                and accepted == parse_utc(file["acceptance_at_utc"])
                and parse_utc(file["details_available_at_utc"]) <= parse_utc(file["updated_at_utc"]),
                "Different completed header")
    return dict(sha=sha, form=file["form"], accepted=accepted.isoformat(), public=file["sec_public_at_utc"],
                filed=fields["filed_date"], period=fields["period_of_report"], items=fields["items"],
                amendment=fields["is_amendment"], filers=sorted(party["filers"]), captured=packet["observed_at"],
                first=discovery.isoformat(), channel=channel, details=file["details_available_at_utc"],
                complete=complete, replay=fields["status"], parsed=file["updated_at_utc"]), packet["body"], url


def audit_link(current, others, change, clock):
    """A period preceding the first index does not imply an unobserved filing date."""
    require(current["form"] == "8-K/A" and current["complete"] and current["amendment"]
            and current["period"] and change["cik"] in current["filers"], "Wrong qualifying amendment")
    accepted = parse_utc(current["accepted"])
    linked = parse_utc(clock)
    original = {k: r for k, r in others.items() if not r["amendment"] and change["cik"] in r["filers"]
                and parse_utc(r["accepted"]) <= accepted}
    completed = [(k, r) for k, r in original.items() if r["complete"]]
    label, before = candidates(current, completed, linked)
    later_label, later = candidates(current, completed, None)
    require(change["choices"] == before and change["rule"] == label and change["completed"] == later_label
            and change["later"] == later and parse_utc(current["parsed"]) <= linked, "Different link history")
    period = sorted(k for k, r in original.items() if r["period"] == current["period"])
    triggers = set(current["items"]) - {"7.01", "9.01"}
    related = sorted(k for k, r in original.items() if triggers.intersection(r["items"]))
    unavailable = sorted(k for k, r in original.items() if not r["complete"])
    extra = sorted(k for k in unavailable if k in period and k in related)
    require(set(later) == set(period) & set(related) - set(unavailable), "Unverified completed originals")
    return dict(linked=clock, earlier_period=current["period"] < INITIAL.isoformat(), candidates=sorted(original),
                same_period=period, overlap=related, incomplete=unavailable, replay_overlap=extra,
                same_accepted=sorted(k for k, r in original.items() if parse_utc(r["accepted"]) == accepted),
                at_link=before, by_end=later)


def verify(root, groups, verified):
    filings, stored, events = source(root)
    clock = {(v["accession"], v["cik"]): v["linked_at_utc"] for v in stored}
    expected = {(r["key"], r["cik"]) for r in groups["links"]}
    require(len(expected) == len(clock) == len(groups["links"]) == 45 and expected == clock.keys()
            and len(groups["events"]) == len(events), "Different amendment cohort")
    wanted = {r["cik"] for r in groups["links"]}
    amendment = {r["key"]: r["cik"] for r in groups["links"]}
    require(len(amendment) == 45, "Unexpected shared amendment")
    records, requests = {}, {}
    store = DataStore()
    with closing(sqlite3.connect(":memory:")) as db:
        snapshot(root, db)
        for key, party in sorted(verified.items()):
            holders = wanted.intersection(party["filers"])
            if not holders:
                continue
            file = filings[key]
            row, raw, url = header(db, store, file, party, holders)
            records[key] = row
            if key in amendment:
                cik = amendment[key]
                address = primary(raw, url, key, cik)
                requests[key] = dict(accession=key, cik=cik, form="8-K/A", url=address, header=row["sha"],
                                     accepted=row["accepted"], filed=row["filed"], observed=row["captured"])
    require(requests.keys() == amendment.keys() and len({q["url"] for q in requests.values()}) == 45,
            "Different set of primary documents")
    checks = []
    for change in groups["links"]:
        key, cik = change["key"], change["cik"]
        check = audit_link(records[key], records, change, clock[key, cik])
        checks.append(dict(key=key, cik=cik, kind=change["kind"], sample=change["sample"], **check))
    return records, checks, list(requests.values())


def outcomes(rows):
    return dict(links=len(rows), issuers=len({r["cik"] for r in rows}), before=sum(r["earlier_period"] for r in rows),
                any_earlier=sum(bool(r["candidates"]) for r in rows), same_period=sum(bool(r["same_period"]) for r in rows),
                overlap=sum(bool(r["overlap"]) for r in rows), replay=sum(bool(r["replay_overlap"]) for r in rows),
                ties=sum(bool(r["same_accepted"]) for r in rows), incomplete=sum(bool(r["incomplete"]) for r in rows),
                originals=len({k for r in rows for k in r["candidates"]}),
                total=sum(len(r["candidates"]) for r in rows))


def report(root=DEFAULT_ROOT, *, save=False):
    groups = locked(TARGET / "groups", GROUPS)
    verified = locked(TARGET / "issuers", ISSUERS)["observations"]
    records, links, requests = verify(root, groups, verified)
    status = boundary(groups["events"])
    ranges = {}
    for name in ("all", "startup", "deferred", "included", "2.02", "5.02"):
        sample = [r for r in status if name == "all" or name == r["sample"]
                  or (r["sample"] == "included" and name in r["tags"])]
        ranges[name] = sensitivity(sample)
    found = [r for r in links if r["at_link"]]
    missing = [r for r in links if not r["at_link"]]
    stats = dict(ranges=ranges, linked=outcomes(found), missing=outcomes(missing),
                 inside=outcomes([r for r in missing if not r["earlier_period"]]),
                 outside=outcomes([r for r in missing if r["earlier_period"]]),
                 headers=len(records), urls=len(requests), originals=pin(requests))
    output = dict(sources=[GROUPS, ISSUERS], links=links, records=records, requests=requests, rows=status,
                  summary=stats, **GUARDS)
    proof = preserve(TARGET, "amendments", output, save=save)
    return dict(proof=proof, **stats, **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
