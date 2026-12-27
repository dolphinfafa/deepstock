"""Check separately dated SEC results periods against the original submission clocks, by duration."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from deepstock.data.store import digest
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import document_url
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_amendment_calendar import (
    ARCHIVE_CHECKS, EVENTS, HISTORY, LOCKS, OMIT, OUTPUT, PROOF as CALENDAR, SOURCE,
    locked, metadata, pin, related, require, select, stamp, timed,
)
from scripts.report_sec_missing_dates import PROOF as DATES
from scripts.report_sec_periodic_coverage import MATCH_SHA, read_tables, timing


def query(records, cik, end, form, event, session, role):
    """Keep original filing day, acceptance and lag as separate requirements, even for an amended report."""
    cutoff = sessions.decision_cutoff(session)
    require(role in {"current", "prior"} and date.fromisoformat(end) < session and event < cutoff, "Unknown comparison or incomplete period")
    matched = related(records, cik, form, end, event, cutoff)
    require(len(matched["originals"]) <= 1, "Cannot choose among original filings")
    observed = None
    if matched["originals"]:
        original, = (r for r in records if r["accession"] == matched["originals"][0])
        observed = stamp(original, event, cutoff)
        if role == "current":
            category, moved, order = timing(datetime.fromisoformat(original["accepted"]),
                                            date.fromisoformat(original["filed"]), session, event)
            observed.update(clock=category, shifted_day=moved, order=order)
        require(all(r["link"] == "unique" for r in matched["amendments"]), "Unbound amendment")
    return dict(role=role, observed=observed, **matched)


def reconcile(results, role, title):
    """There must be an independent date reference in an attachment for each side of a duration comparison."""
    terms = [s for s in results if s["role"] == role]
    original, = [s for s in terms if s["source"] == "frozen"]
    annual, = [s for s in terms if s["source"] != "frozen" and s["form"] == "10-K"]
    quarter, = [s for s in terms if s["source"] != "frozen" and s["form"] == "10-Q"]
    require(original["form"] == "10-K" and len(terms) == 3 and len(original["originals"]) == 1
            and original["end"] == annual["end"] == quarter["end"] and original["originals"] == annual["originals"]
            and original["amendments"] == annual["amendments"] and (not title or title == original["end"]),
            "Changed annual or interim reference")
    return quarter, annual


def check_reference(query_result, reference):
    require(all(query_result[k] == reference[k] for k in ("role", "form", "end", "originals", "amendments")),
            "Changed exact-date search")


def review(i, entry, calendar, gap, report, label, rows, mode):
    cik = int(entry["cik"])
    acc = entry["accession"]
    session = date.fromisoformat(entry["session"])
    event = datetime.fromisoformat(entry["acceptance_at"])
    cutoff = sessions.decision_cutoff(session)
    require(i == calendar["i"] == int(report["index"]) and cik == int(report["cik"])
            and acc == report["accession"] == label["accession"] == calendar["anchor"]["accession"]
            and report["session"] == entry["session"] and event.isoformat() == calendar["anchor"]["accepted"]
            and cutoff == datetime.fromisoformat(calendar["cutoff"])
            == datetime.fromisoformat(entry["decision_cutoff"]), "Different issuer or clock")
    records = []
    for row in rows:
        if row["accession"] == OMIT:
            continue
        item = timed(row, cik, mode)
        if item["form"] in {"10-Q", "10-K", "10-Q/A", "10-K/A"}:
            item["url"] = document_url(cik, item["accession"], row["primary_document"])
        records.append(item)
    require(len({v["accession"] for v in records}) == len(records) and calendar["anchor"] in records,
            "Unverified calendar")
    searches = calendar["searches"]
    cases = []

    def add(role, end, refs):
        for form in ("10-Q", "10-K"):
            result = query(records, cik, end, form, event, session, role)
            if form in refs:
                expected = refs[form]
                # The calendar contains metadata only. Check any amendment before appending the source URL.
                stripped = json.loads(json.dumps(result))
                for change in stripped["amendments"]:
                    del change["record"]["url"]
                check_reference(stripped, expected)
            cases.append(result)

    if gap:
        require(int(gap["cik"]) == cik and gap["i"] == i and gap["accession"] == acc
                and not label["period"] and report["matches"] == "0" and gap["status"] == label["review"]
                and not any(s["source"] == "frozen" for s in searches), "Missing date is not an original gap")
        group = "no_date"
        evidence = gap["date_evidence"]
        if evidence:
            group = "new_date"
            require(gap["status"] == "date_unclear" and evidence["form"] == "10-Q", "Unsupported date source")
            refs = [s for s in searches if s["role"] == "current"]
            require(len(refs) <= 1 and all(s["source"] == "spacing" and s["form"] == "10-Q" for s in refs),
                    "Unknown extra reference")
            add("current", evidence["end"], {s["form"]: s for s in refs})
            if refs:
                old, = [s for s in searches if s["role"] == "prior"]
                require(old["form"] == "10-Q" and old["source"] == "spacing" and old["end"] < evidence["end"],
                        "Unverified previous quarter")
                add("prior", old["end"], {"10-Q": old})
        else:
            require(not searches, "Unexpected dated reference")
    else:
        group = "different_duration"
        require(report["form"] == "10-K" and report["matches"] == "1" and label["period"]
                and sorted(x[1] for x in calendar["agreement"] if x[2] == "other_form") == ["current", "prior"],
                "Unverified difference in duration")
        for role in ("current", "prior"):
            q, k = reconcile(searches, role, label["period"] if role == "current" else None)
            add(role, k["end"], {"10-Q": q, "10-K": k})
        current = cases[1]["observed"]["record"]
        require(cases[3]["end"] < current["period"] and current["accession"] == report["report_accession"]
                and current["accepted"] == report["accepted_utc"] and current["filed"] == report["filed"]
                and current["url"] == report["source"], "Different original annual submission")
    return dict(i=i, cik=cik, accession=acc, group=group, event=event.isoformat(), cutoff=cutoff.isoformat(),
                evidence=pin(gap) if gap else None, prior_calendar=pin(calendar), searches=cases)


def measure():
    dates = locked(OUTPUT / "missing-dates", DATES)
    require(not dates["submissions_used"] and not dates["original_changed"], "Dependent date recovery")
    gaps = {r["i"]: r for r in dates["records"]}
    calendar = locked(OUTPUT / "amendment-calendar", CALENDAR)
    labels, matches = read_tables()
    events = list(select(SOURCE / EVENTS))
    archive = metadata({int(e["cik"]) for e in events})
    cal = SOURCE / "calibration.json"
    require(digest(cal) == ARCHIVE_CHECKS[cal.name] and HISTORY in calendar["sources"]
            and len(gaps) == 17 and len(events) == 200
            and set(gaps) == {i for i, v in enumerate(labels) if not v["period"]}, "Different source cohort")
    mode = json.loads(cal.read_bytes())["mode"]
    records = []
    for i, (e, c, m, r) in enumerate(zip(events, calendar["records"], matches, labels, strict=True)):
        if i in gaps or any(x[2] == "other_form" for x in c["agreement"]):
            records.append(review(i, e, c, gaps.get(i), m, r, archive[str(int(e["cik"]))], mode))
    require(len(records) == 31 and len({v["accession"] for v in records}) == 31,
            "Changed count of blanks or duration checks")
    return dict(records=records, sources=[DATES, HISTORY, MATCH_SHA, CALENDAR], original_changed=False,
                outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


def counts(records):
    results = [s for v in records for s in v["searches"]]
    return dict(events=len(records), checked=len(results),
                originals=Counter("/".join((s["role"], s["form"], str(len(s["originals"])))) for s in results),
                current=Counter(s["form"] + "/" + s["observed"]["clock"] for s in results
                                if s["observed"] and s["role"] == "current"),
                previous=Counter(s["form"] + "/" + s["observed"]["timing"] for s in results
                                 if s["observed"] and s["role"] == "prior"),
                changes=Counter(s["form"] + "/" + s["role"] + "/" + a["timing"] for s in results
                                for a in s["amendments"]))


PROOF = "40f11c02b48b712980ac07f4db0e0f9ec0790d1ed055cdb027cafd9628e288d8"


def report(*, save=False):
    data = measure()
    require(pin(data) == PROOF, "Changed timing, duration or submission")
    return dict(proof=preserve(OUTPUT, "missing-matches", data, save=save),
                groups={k: counts([r for r in data["records"] if r["group"] == k])
                        for k in ("no_date", "new_date", "different_duration")},
                original_changed=False, outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
