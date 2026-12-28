"""Audit original 2024 periodic submissions within all 174 results-sample issuers. Offline evidence only."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
import json

from scripts.capture_sec_periodic_pairs import FORMS, SOURCE, SUBMISSIONS, document_url, earlier, submissions
from scripts.report_sec_periodic_coverage import FILINGS, submission_rows
from scripts.report_sec_periodic_monthly_calendar import (
    GUARDS, PROOF as MONTHS, ROOT, SELECTION, calendar, classify, clock, frozen, pin, previous, read_tables,
    require, write_json,
)
from scripts.report_sec_periodic_monthly_evidence import PROOF as TEXT


ALL = "70454ab33abebca2d727d83cf0a3d4ec475ce082fe357dbc61109e487e2bfad0"
PROOF = "15c46a4fbf410c068bb64a535f97c9265ce119f0714b42c48a4192eed605a411"


def identity(raw):
    cik, key = raw["cik"], raw["accession"]
    require(raw["form"] in FORMS and date.fromisoformat(raw["filing_date"]).year == 2024, "Wrong filing window")
    return dict(cik=cik, accession=key, form=raw["form"], period=raw["report_date"],
                accepted=raw["accepted"], filed=raw["filing_date"],
                url=document_url(cik, key, raw["primary_document"]))


def month_bound(slots, row):
    filed = date.fromisoformat(row["filed"])
    require(filed.year == 2024, "Outside original development inventory")
    state, limit = clock(datetime.fromisoformat(row["accepted"]), filed)
    result = classify(slots, limit, filed.month)
    require(result["relative"] in ("same", "after", "outside"), "Backdated public filing")
    return dict(state=state, first=result["first"], relation=result["relative"], limit=limit.isoformat())


def linked_records(sample, months, text):
    linked = {}
    for event, entry, section in zip(sample, months, text, strict=True):
        require(event["index"] == entry["index"] == section["index"] and entry["reports"] == section["reports"],
                "Different original slot")
        if not event["current"]:
            require(not entry["reports"] and not event["candidates"], "Unexpected original filing")
            continue
        current = event["current"]
        key = (current["cik"], current["accession"])
        require(key not in linked and entry["current"] == pin(current) and
                int(entry["cik"]) == int(section["cik"]) == key[0], "Repeated or mismatched linked filing")
        linked[key] = event, entry, section
    return linked


def examine(slots, row, peers, link, *, linked_issuer):
    candidates = earlier(row, peers)
    times = month_bound(slots, row)
    status = ("none", "one", "multiple")[min(2, len(candidates))]
    out = dict(cik=row["cik"], accession=row["accession"], form=row["form"], report=pin(row),
               older=[pin(v) for v in candidates], status=status, month=int(row["filed"][5:7]),
               linked_issuer=linked_issuer, linked=bool(link), **times)
    if link:
        event, entry, section = link
        require(linked_issuer and event["current"] == row and event["candidates"] == candidates and
                len(candidates) <= 1 and entry["available"]["first"] == out["first"] and
                entry["lower"] == out["limit"] and entry["reports"] == len(candidates)+1,
                "Different original filing, month or comparative set")
        out.update(index=event["index"], prior=pin(section), month_of_result=entry["month"])
        if status == "one":
            require(section["current"] == out["report"] and section["first"] == out["first"] and
                    section["same"] == (entry["month"] == out["first"]), "Different primary text month")
            out.update(same_match=section["same"] and section["single_match"],
                       linked_text=section["flags"]["both_linked"])
    return out


def inspect():
    events = frozen()
    _, sources = read_tables()
    issuers = {int(v["cik"]) for v in sources}
    group = {int(v["cik"]) for v in sources if v["matches"] == "1"}
    require(pin(events) == SELECTION and len(events) == 200 and len(issuers) == 174 and len(group) == 157,
            "Changed sample or issuer count")
    raw = submission_rows(SOURCE, issuers)
    history = submissions(SOURCE, issuers)
    require(pin(raw) == FILINGS and pin(history) == ALL and pin({i: history[i] for i in group}) == SUBMISSIONS,
            "Changed filing inventory")
    monthly = previous(ROOT / "monthly-calendar", MONTHS)
    sections = previous(ROOT / "monthly-sections", TEXT)
    slots = calendar()
    require(slots == monthly["calendar"], "Different 2024 cutoffs")
    links = linked_records(events, monthly["records"], sections["records"])
    results = []
    for cik in sorted(issuers):
        peers = history[cik]
        current = {v["accession"]: identity(v) for v in raw[cik] if v["form"] in FORMS}
        require(current == {k: v for k, v in peers.items() if v["filed"].startswith("2024-")},
                "Different 2024 records in the two prior archive checks")
        for key in sorted(current):
            link = links.pop((cik, key), None)
            results.append(examine(slots, current[key], peers.values(), link, linked_issuer=cik in group))
    require(not links and len(results) == len({(r["cik"], r["accession"]) for r in results}) == 687 and
            sum(r["linked"] for r in results) == 183 and sum("same_match" in r for r in results) == 181 and
            sum(r.get("same_match", False) for r in results) == 118 and
            sum(r.get("same_match", False) and r["linked_text"] for r in results) == 19,
            "Changed original filing or earlier text totals")
    return dict(host="quantitative", inputs=[SELECTION, FILINGS, ALL, SUBMISSIONS, MONTHS, TEXT],
                issuers=sorted(issuers), records=results, outcomes_examined=False, timing_adjustments=0, **GUARDS)


def profile(rows):
    monthly = Counter((v["cik"], v["first"]) for v in rows if v["first"])
    by_acc = Counter(r["accession"] for r in rows)
    return dict(filings=len(rows), issuers=len({v["cik"] for v in rows}),
                forms=Counter(v["form"] for v in rows), candidates=Counter(v["status"] for v in rows),
                relation=Counter(v["relation"] for v in rows), state=Counter(v["state"] for v in rows),
                first=[sum(v["first"] == m for v in rows) for m in range(1, 13)],
                shared=sum(n > 1 for n in by_acc.values()), repeated=sum(n > 1 for n in monthly.values()),
                issuer_months=len(monthly), linked=sum(v["linked"] for v in rows),
                one_by_end=sum(v["status"] == "one" and bool(v["first"]) for v in rows))


def counts(doc):
    rows = doc["records"]
    groups = dict(all=rows, linked=[r for r in rows if r["linked"]], other=[r for r in rows if not r["linked"]],
                  already=[r for r in rows if not r["linked"] and r["linked_issuer"]],
                  extra=[r for r in rows if not r["linked_issuer"]])
    for k in ("all", "linked", "other"):
        for kind in sorted(FORMS):
            groups[k+"_"+kind] = [r for r in groups[k] if r["form"] == kind]
    return dict(original=len(doc["issuers"]), no_original=len(set(doc["issuers"])-{r["cik"] for r in rows}),
                groups={k: profile(group) for k, group in groups.items()})


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Changed periodic submission review")
    if save:
        path = ROOT / "issuer-inventory" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Different saved filing inventory")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
