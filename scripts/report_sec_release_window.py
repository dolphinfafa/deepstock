"""Compare 200 original results clocks with the issuer or distributor, leaving timing and trials fixed."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime
from decimal import Decimal
import json
import re
from urllib.parse import urlsplit

from deepstock.data.store import write_json
from deepstock.research.provenance import text_sha256
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, pin
from scripts.report_sec_other_exhibits import INVENTORY
from scripts.report_sec_periodic_coverage import read_tables
from scripts.report_sec_publisher_times import SOURCE as PRIOR, interval, public
from scripts.report_sec_release_revisions import EVIDENCE
from scripts.report_sec_source_pilot import (
    CLOCKS, DOCS, EVENTS, GUIDANCE, LAG, LATE, MATCHES, WIRES, check_clock, matched_clocks, require, select, table,
)
from scripts.sec_revision_headings import COMPARISONS

WINDOW = "us-release-window-20261227.csv"
FIELDS = "us-release-fields-20261227.csv"
WINDOW_SHA = "555856e88ee9ecb5ec7233c0791f0c835816cc29cebf05f45083f7e123905bdd"
FIELDS_SHA = "3ff707088d88d42549916ac1db329b134858c5b620516d02ed3542004430fa13"
REGISTER = "31149fb290d93e95b71e7d2c4daffa8f7e6e3861f46220998832fdc3f97b8222"
WIRE = {"www.prnewswire.com": "PRNewswire", "www.globenewswire.com": "GlobeNewswire"}
SYNDICATED = {"www.nasdaq.com", "markets.financialcontent.com", "investor.wedbush.com",
              "waow.marketminute.com", "whig.marketminute.com", "lodinews.marketminute.com",
              "wqow.marketminute.com", "kbjr.marketminute.com", "kwwl.marketminute.com", "wyow.marketminute.com"}
ISSUER = {13: "www.ge.com", 26: "investor.regeneron.com", 29: "s24.q4cdn.com", 30: "investors.pepsico.com",
          31: "humana.gcs-web.com", 85: "www.bookingholdings.com", 99: "www.investor.fisglobal.com"}
LAYOUTS = {13: "year_last_two", 17: "year_last_two", 28: "three_first_two", 106: "fiscal_last_two",
           122: "three_first_two", 165: "three_first_third", 191: "three_first_third"}
RELATED = {99, 119}


def verified(path, proof):
    require(text_sha256(path) == proof, "Changed public observations")
    with path.open(encoding="ascii", newline="") as source:
        return list(csv.DictReader(source))


def source(r):
    i = int(r["index"])
    state = r["kind"]
    loc = urlsplit(r["source"])
    host = loc.netloc
    require(r["issuer"] and r["event"] and not (set(r) & {None}), "Missing issuer or public subject")
    if state == "unlocated":
        require(i == 59 and r["review"] == "no_exhibit"
                and not any(r[k] for k in ("publication_day", "zone", "wire", "source", "clock_et")),
                "An unlocated release cannot provide timing")
        return
    require(loc.scheme == "https" and host and loc.path and not loc.username and not loc.password
            and date.fromisoformat(r["publication_day"]).year == 2024, "Invalid issuer release")
    if i in ISSUER:
        expected = "issuer_copy" if i in (29, 31) else "issuer_timed" if i == 99 else "issuer"
        require(state == expected and host == ISSUER[i] and
                (r["wire"] == "BusinessWire" if i == 99 else not (r["wire"] or r["clock_et"] or r["zone"])),
                "Invalid issuer, date-only record or press reference")
    else:
        require(not loc.fragment and ((state == "wire" and host in WIRE and r["wire"] == WIRE[host])
                or (state == "syndicated" and host in SYNDICATED and r["wire"] == "BusinessWire")),
                "Unverified publisher")
    require(bool(r["clock_et"]) == bool(r["zone"]) == (state in ("wire", "syndicated", "issuer_timed")),
            "Missing minute, extra time or unverified zone")


def observations(docs=DOCS):
    clocks, wires = table(CLOCKS, GUIDANCE | LATE, docs), table(WIRES, MATCHES, docs)
    matched_clocks(wires, clocks)
    headline = wires | clocks
    extended = public(docs / PRIOR)
    for n in headline.keys() & extended.keys():
        a, b = headline[n], extended[n]
        require(all(a[k] == b[k] for k in ("accession", "clock_et", "publication_day", "kind"))
                and a["source"] == b["source"].removesuffix("?Language=english"), "Different prior release")
    prior = headline | extended
    current = verified(docs / WINDOW, WINDOW_SHA)
    indices = [int(r["index"]) for r in current]
    require(len(headline) == 47 and len(prior) == 69 and len(indices) == 131
            and indices == sorted(set(range(200)) - prior.keys()), "Selection or order changed")
    for r in current:
        source(r)
    joined = prior | dict(zip(indices, current, strict=True))
    require(len({r["accession"] for r in joined.values()}) == 200
            and len({r["source"] for r in joined.values() if r["source"]}) == 199, "Reused public evidence")
    return joined, set(prior)


def comparison(row, accepted, session):
    """The date on an issuer-hosted copy cannot supply an SEC or press release minute."""
    original = max(sessions.sec_public_at(accepted, "8-K"), accepted + LAG)
    require(sessions.assign_session(original)[0] == session, "Inconsistent original 8-K bound")
    dated = row["publication_day"]
    if not dated:
        require(row["kind"] in ("unlocated", "conference_schedule") and not row["clock_et"],
                "Undated observations cannot change a session")
        return dict(relation="unknown", decision="unknown", bounds=[])
    if row["kind"] in ("issuer", "issuer_copy", "date_only"):
        prepared = dict(row, kind="issuer", zone=row.get("zone", ""))
    else:
        # The FIS issuer page carries an attributed wire notice and its own explicit time zone.
        prepared = dict(row, kind="syndicated" if row["kind"] == "issuer_timed" else row["kind"],
                        zone=row.get("zone", "ET"))
    result = interval(prepared, accepted, session)
    if "acceptance_utc" in row:
        previous = check_clock(row)
        require(result["decision"] == previous["decision"] and result["relation"] == previous["relation"],
                "Original public clock changed")
    return result


def assemble(i, row, before, event, info, end, match):
    accepted = datetime.fromisoformat(event["acceptance_at"])
    session = date.fromisoformat(event["session"])
    require(int(row["index"]) == i == info["index"] and row["accession"] == info["accession"] ==
            event["accession"] == end["accession"] == match["accession"]
            and info["cik"] == event["cik"] == int(match["cik"]) and info["form"] == (match["form"] or None)
            and session.isoformat() == match["session"] and accepted == datetime.fromisoformat(match["results_accepted_utc"])
            and datetime.fromisoformat(event["decision_cutoff"]) == sessions.decision_cutoff(session),
            "Changed issuer, periodic candidate or session")
    if not before:
        require(row["review"] == end["review"] and row["period"] == end["period"]
                and bool(info["reports"]) == (row["review"] != "no_exhibit"), "Changed filing evidence")
    if "acceptance_utc" in row:
        require(datetime.fromisoformat(row["acceptance_utc"]) == accepted and event["session"] == row["recorded_session"],
                "Different acceptance time")
    if "form" in row:
        require(row["end"] == end["period"] and row["form"] == info["form"], "Prior EPS period changed")
    require((1 + i // 50) == event["q"] and (not end["period"] or end["period"] < row["publication_day"]),
            "Incorrect quarter or future financial period")
    clock = comparison(row, accepted, session)
    group = "possible" if info["possible"] else "late" if info["form"] else "no_match"
    return dict(index=i, accession=row["accession"], issuer=event["cik"], q=event["q"], review=end["review"],
                date=event["session"], period=end["period"], source=pin(row), previous=before, kind=row["kind"],
                related=i in RELATED, timed=bool(clock["bounds"]), candidate=group, clock=clock,
                relation=clock["relation"], decision=clock["decision"], different_day=bool(row["publication_day"])
                and accepted.astimezone(sessions.NEW_YORK).date().isoformat() != row["publication_day"],
                primary=info["primary"]["version"])


def signed_cells(row):
    n = int(row["index"])
    cite = COMPARISONS[n]
    allowed = {sec.basis: {kind for kind, _ in sec.labels} for sec in cite.sections}
    if n == 17:
        allowed["ytd_repeated"] = {"diluted"}
    basis = row["basis"]
    require(basis in allowed and row["group"] == LAYOUTS[n], "Wrong EPS basis or column group")
    values = {}
    for role, stamp in zip(("current", "previous"), cite.dates, strict=True):
        require(row[role] == (stamp[:4] if cite.precision == "year" else stamp), "Changed printed period")
        for kind in ("basic", "diluted"):
            text = row[("" if role == "current" else "prior_") + kind]
            if kind not in allowed[basis]:
                require(not text, "Missing basic cannot be filled from another basis")
                continue
            require(re.fullmatch(r"-?(?:0|[1-9]\d*)\.\d{2}", text) is not None, "Unclear EPS sign or precision")
            values[n, basis, kind, role] = Decimal(text)
    return values


def amounts(rows, filings, sources):
    supplied, original = {}, {}
    for row in rows:
        new = signed_cells(row)
        require(not (supplied.keys() & new.keys()), "Repeated public EPS reading")
        supplied.update(new)
    for entry in filings:
        n = entry["index"]
        require(sources[n]["accession"] == entry["accession"] and sources[n]["kind"] not in ("issuer_copy", "unlocated")
                and entry["form"] == COMPARISONS[n].form, "Different exhibit")
        for cell in entry["cells"]:
            loc = n, cell["basis"], cell["kind"], cell["role"]
            require(loc not in original and cell["currency"] == "USD" and cell["precision"] == 2, "Duplicate field")
            original[loc] = Decimal(cell["signed"])
    require(set(k[0] for k in supplied) == set(COMPARISONS) and supplied.keys() == original.keys()
            and len(supplied) == 34, "Incomplete or extra GAAP fields")
    return [dict(index=k[0], basis=k[1], kind=k[2], role=k[3], matches=supplied[k].as_tuple() == original[k].as_tuple())
            for k in sorted(original)]


def packet(output=OUTPUT, docs=DOCS):
    events = select(SOURCE / EVENTS)
    dates, matches = read_tables()
    index = json.loads((output / "other-exhibits" / (INVENTORY + ".json")).read_bytes())
    amendments = json.loads((output / "revision-releases" / (EVIDENCE + ".json")).read_bytes())
    require(pin(index) == INVENTORY and pin(amendments) == EVIDENCE and amendments["inventory"] == INVENTORY
            and all(r["holdout_locked"] and not r["strategy_input_approved"] and not r["trials_run"]
                    and not r["historical_delivery_verified"] for r in (index, amendments)), "Unverified retained inputs")
    obs, prior = observations(docs)
    rows = [assemble(i, obs[i], i in prior, *parts) for i, parts in
            enumerate(zip(events, index["events"], dates, matches, strict=True))]
    fields = amounts(verified(docs / FIELDS, FIELDS_SHA), amendments["events"], obs)
    require(len(rows) == 200 and sum(r["candidate"] == "possible" for r in rows) == 40, "Different timing selection")
    return dict(evidence=INVENTORY, revisions=EVIDENCE, clocks=WINDOW_SHA, fields=FIELDS_SHA,
                records=rows, checks=fields, historical_delivery_verified=False, strategy_input_approved=False,
                holdout_locked=True, trials_run=0, timing_adjustments=0)


def profile(rows):
    return dict(events=len(rows), timed=sum(r["timed"] for r in rows),
                **{k: dict(Counter(r[k] for r in rows)) for k in ("relation", "decision", "kind")},
                different_day=[r["index"] for r in rows if r["different_day"]],
                changed=[r["index"] for r in rows if r["decision"] in ("earlier", "later")],
                unknown=[r["index"] for r in rows if not r["timed"]])


def summarize(data):
    rows, checks = data["records"], data["checks"]
    return dict(proof=pin(data), all=profile(rows), previous=profile([r for r in rows if r["previous"]]),
                additional=profile([r for r in rows if not r["previous"]]),
                quarter={q: profile([r for r in rows if r["q"] == q]) for q in range(1, 5)},
                periodic={g: profile([r for r in rows if r["candidate"] == g]) for g in ("possible", "late", "no_match")},
                separate=profile([r for r in rows if not r["related"]]),
                timeline=[[r["index"], r["date"], r["clock"]["bounds"], r["candidate"]] for r in rows
                          if r["decision"] in ("earlier", "later") or r["related"]],
                checked=len(checks), agreement=sum(x["matches"] for x in checks),
                missing_support=[x for x in checks if not x["matches"]],
                historical_delivery_verified=False, strategy_input_approved=False, holdout_locked=True,
                trials_run=0, timing_adjustments=0)


def report(output=OUTPUT, docs=DOCS, *, save=False):
    content = packet(output, docs)
    stats = summarize(content)
    require(stats["proof"] == REGISTER, "Changed issuer release results")
    if save:
        location = output / "release-window" / (REGISTER + ".json")
        if not location.exists():
            write_json(location, content)
        require(json.loads(location.read_bytes()) == content, "Changed timing register")
    return stats


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(save=cli.parse_args().save), sort_keys=True))
