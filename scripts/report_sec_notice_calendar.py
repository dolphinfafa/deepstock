"""Rebuild in-range SEC metadata from the original local receipts and isolate all NT periodic references."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, datetime
from hashlib import sha256
import json

from deepstock.data.store import DataStore, digest
from deepstock.strategies.us.sec_events import history, sessions
from scripts.capture_sec_periodic_pairs import document_url
from scripts.report_sec_prior_control import CONTROL
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_amendment_calendar import (
    ARCHIVE_CHECKS, COPIES, EVENTS, FIRST_DAY, FORMS_USED, HISTORY, LAST_DAY, LOCKS, OUTPUT,
    PROOF as CALENDAR, SOURCE, locked, metadata, pin, require, select, stamp, timed,
)


ARCHIVE = "e1f6d65fe909a4202ad8b55881d366e1663ee9e925eab651ab24b11c34648d43"
GAPS = "40f11c02b48b712980ac07f4db0e0f9ec0790d1ed055cdb027cafd9628e288d8"
FORMS = {f"NT 10-{k}{suffix}" for k in ("Q", "K") for suffix in ("", "/A")}
NAMES = ("accessionNumber", "form", "filingDate", "reportDate", "items", "primaryDocument", "acceptanceDateTime")


def receipt(store, version, url, endpoint):
    manifest = store.get(version)
    meta = manifest["contract"]
    require(manifest["id"] == version and manifest["status"] == "evidence"
            and manifest["provider"] == meta["provider"] == "SEC" and meta["market"] == "US"
            and manifest["origin"] == meta["origin"] == "provider_response" and meta["endpoint"] == endpoint,
            "Not an original SEC receipt")
    raw = json.loads(store.verified_path(manifest, "raw").read_bytes())
    require(raw["http_status"] == 200 and raw["url"] == url
            and datetime.fromisoformat(raw["observed_at"]).utcoffset() is not None, "Unverified capture")
    text = raw["body"]
    ref = dict(version=version, raw=manifest["raw_sha256"], url=url, observed=raw["observed_at"],
               source=sha256(text.encode()).hexdigest())
    return json.loads(text), ref


def within(columns, expected=None):
    """Use only the original filing-date interval. Ignore other records before examining filing types."""
    n = len(columns["filingDate"])
    require(all(isinstance(columns[k], list) and len(columns[k]) == n for k in NAMES)
            and (expected is None or n == expected), "Unequal submission columns or missing page records")
    indices = [i for i, day in enumerate(columns["filingDate"]) if FIRST_DAY <= day <= LAST_DAY]
    return {k: [columns[k][i] for i in indices] for k in NAMES}


def issuer_pages(store, issuer, expected):
    source = json.loads((SOURCE / "submissions" / f"{issuer}.json").read_bytes())
    versions = source["capture_versions"]
    data, header = receipt(store, versions[0], history.submissions_url(issuer), "submissions")
    items = data["filings"]
    old = items["files"]
    pages = [p["name"] for p in old]
    counts = {p["name"]: p["filingCount"] for p in old}
    require(int(data["cik"]) == issuer == int(source["cik"]) and len(versions) == 1 + len(pages)
            and pages == source["pages"] and counts == source["page_counts"] and len(counts) == len(pages),
            "Different SEC index or capture list")
    batches = [(within(items["recent"]), header)]
    for page, version in zip(pages, versions[1:], strict=True):
        raw, label = receipt(store, version, history.submissions_page_url(page), "submissions-page")
        batches.append((within(raw, counts[page]), label))
    reproduced, all_forms, found = [], Counter(), []
    keys = set()
    for columns, label in batches:
        identifiers = columns["accessionNumber"]
        require(len(set(identifiers)) == len(identifiers) and not keys.intersection(identifiers),
                "Repeated in-range accession")
        keys.update(identifiers)
        all_forms.update(str(s).strip().upper() for s in columns["form"])
        reproduced.extend(history.parse_submission_columns(columns, issuer, FORMS_USED))
        for record in history.parse_submission_columns(columns, issuer, FORMS):
            found.append(dict(record, receipt=pin(label)))
    require(reproduced == expected and sum(all_forms[k] for k in FORMS_USED) == len(reproduced)
            and sum(all_forms[k] for k in FORMS) == len(found), "In-range source rows changed")
    return dict(captures=[r for _, r in batches], forms=all_forms, notices=found, original=pin(reproduced))


def read():
    store = DataStore()
    events = list(select(SOURCE / EVENTS))
    original = metadata({int(r["cik"]) for r in events})
    archive = {c: issuer_pages(store, int(c), rows) for c, rows in original.items()}
    versions = [v["version"] for record in archive.values() for v in record["captures"]]
    require(len(versions) == len(set(versions)) == 456 and sum(map(len, original.values())) == 9085
            and len(events) == 200, "Missing raw copy or submission row")
    return archive


def notice(raw, issuer, rows, mode):
    """Keep the period of report independent of the notice filing date. No imputation from calendar proximity."""
    cik = int(raw["cik"])
    key = raw["accession"]
    form = raw["form"]
    end = raw["report_date"]
    filed = date.fromisoformat(raw["filing_date"])
    when = history.bulk_acceptance_to_utc(raw["acceptance_bulk"], mode)
    local = when.astimezone(sessions.NEW_YORK).date()
    require(cik == issuer and history.ACCESSION.fullmatch(key) and form in FORMS
            and FIRST_DAY <= filed.isoformat() <= LAST_DAY and local <= filed
            and (not end or date.fromisoformat(end) < local), "Unknown SEC notice or time")
    target = form.removeprefix("NT ").removesuffix("/A")
    originals = []
    for row in rows:
        require(int(row["cik"]) == issuer, "Different issuer in the calendar")
        if end and row["report_date"] == end and row["form"] == target:
            original = timed(row, issuer, mode)
            accepted = datetime.fromisoformat(original["accepted"])
            order = "earlier" if accepted < when else "later" if accepted > when else "same"
            originals.append(dict(filing=original, order=order,
                                  url=document_url(cik, original["accession"], row["primary_document"])))
    require(len(originals) <= 1, "Duplicate periodic originals")
    return dict(cik=cik, form=form, target=target, accession=key, period=end,
                accepted=when.isoformat(), filed=filed.isoformat(), moved=local < filed, capture=raw["receipt"],
                raw=pin(raw), url=document_url(cik, key, raw["primary_document"]), originals=originals)


def terms(calendar, extra):
    result = {}
    if extra:
        require(extra["i"] == calendar["i"] and extra["accession"] == calendar["anchor"]["accession"]
                and extra["prior_calendar"] == pin(calendar), "Different date review")
    for item in calendar["searches"] + (extra["searches"] if extra and extra["group"] == "new_date" else []):
        if "source" not in item and item["form"] != "10-Q":
            continue  # Opposite-duration search in the gap study is a control, not an additional reference.
        key = (item["role"], item["form"], item["end"])
        require(result.setdefault(key, item["originals"]) == item["originals"], "Different original reference")
    return [[*k, v] for k, v in sorted(result.items())]


def align(calendar, links, bulletins):
    anchor = calendar["anchor"]
    event = datetime.fromisoformat(anchor["accepted"])
    cutoff = datetime.fromisoformat(calendar["cutoff"])
    confirmed, other = [], []
    for v in bulletins:
        require(v["cik"] == anchor["cik"], "Unrelated notice")
        matched = False
        for role, form, end, originals in links:
            if form != v["target"] or not v["period"] or v["period"] != end:
                continue
            require(originals == [p["filing"]["accession"] for p in v["originals"]], "Different original report")
            status = stamp(v, event, cutoff)
            periodic = None
            if v["originals"]:
                main = v["originals"][0]["filing"]
                delta = event - datetime.fromisoformat(main["accepted"])
                periodic = dict(seconds_before_event=int(delta.total_seconds()),
                                **{k: val for k, val in stamp(main, event, cutoff).items() if k != "record"})
            confirmed.append(dict(role=role, accession=v["accession"], timing=status["timing"],
                                  periodic=periodic, days=status["day_delta"],
                                  lag_before_cutoff=status["lag_before_cutoff"]))
            matched = True
        if not matched:
            other.append(v["accession"])
    return dict(i=calendar["i"], cik=anchor["cik"], accession=anchor["accession"], references=links,
                matched=confirmed, other=other, original_warning=bool(calendar["non_reliance"]))


def evaluate(archive):
    require(pin(archive) == ARCHIVE, "Unverified original notices")
    events = list(select(SOURCE / EVENTS))
    sources = metadata({int(r["cik"]) for r in events})
    path = SOURCE / "calibration.json"
    require(digest(path) == ARCHIVE_CHECKS[path.name] and sources.keys() == archive.keys(),
            "Changed acceptance time calibration")
    mode = json.loads(path.read_bytes())["mode"]
    calendar = locked(OUTPUT / "amendment-calendar", CALENDAR)
    references = locked(OUTPUT / "missing-matches", GAPS)
    extra = {r["i"]: r for r in references["records"]}
    groups = {c: [notice(v, int(c), sources[c], mode) for v in data["notices"]] for c, data in archive.items()}
    records = []
    controls = locked(OUTPUT / "exhibit-earlier-control", CONTROL)["records"]
    require(sum(bool(r["matched"]) for r in controls) == 37 and sum(r["timed"] for r in controls) == 35
            and sum(r["joint"] for r in controls) == 4, "Different accounting or publisher checks")
    for i, (event, row, control) in enumerate(zip(events, calendar["records"], controls, strict=True)):
        require(i == row["i"] == control["i"] and event["accession"] == row["anchor"]["accession"]
                and int(event["cik"]) == row["anchor"]["cik"] and datetime.fromisoformat(row["cutoff"])
                == sessions.decision_cutoff(date.fromisoformat(event["session"])), "Wrong SEC lookup")
        linked = align(row, terms(row, extra.get(i)), groups[str(int(event["cik"]))])
        records.append(dict(linked, earlier=bool(control["matched"]), timed=control["timed"], joint=control["joint"]))
    totals = Counter(v["accession"] for group in groups.values() for v in group)
    require(len(records) == len({r["accession"] for r in records}) == 200 and all(n == 1 for n in totals.values()),
            "Different event or notice denominator")
    return dict(records=records, notices={k: g for k, g in groups.items() if g}, archive=archive,
                sources=[COPIES, HISTORY, ARCHIVE, CALENDAR, GAPS, CONTROL], interval=[FIRST_DAY, LAST_DAY],
                outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


def summary(data):
    rows = data["records"]
    items = [v for group in data["notices"].values() for v in group]
    forms = Counter()
    for info in data["archive"].values():
        forms.update(info["forms"])
    matched = [v for r in rows for v in r["matched"]]
    return dict(events=len(rows), issuers=len(data["archive"]), forms=len(forms), filings=sum(forms.values()),
                copies=sum(len(g["captures"]) for g in data["archive"].values()),
                alerts=Counter(v["form"] for v in items), affected_issuers=len(data["notices"]),
                shifted=sum(v["moved"] for v in items), original=Counter(
                    v["originals"][0]["order"] if v["originals"] else "absent" for v in items),
                references=sum(len(r["references"]) for r in rows), with_reference=sum(
                    bool(r["references"]) for r in rows), same_issuer=sum(bool(r["matched"] or r["other"]) for r in rows),
                matched=Counter(v["role"] + "/" + v["timing"] for v in matched),
                documents=len({v["accession"] for v in matched}), indices=[r["i"] for r in rows if r["matched"]],
                overlap={k: [r["i"] for r in rows if r["matched"] and r[k]]
                         for k in ("original_warning", "earlier", "timed", "joint")})


PROOF = "3590b36f245100009bc4cae46d75b952d9440018d4234cbcc9988024d0d1bef6"


def report(*, save=False):
    data = evaluate(read())
    require(pin(data) == PROOF, "Changed notice alignment")
    return dict(proof=preserve(OUTPUT, "notice-calendar", data, save=save), **summary(data),
                outcomes_examined=False, **dict(LOCKS, current_periodic_inputs=True))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
