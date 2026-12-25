"""Offline fiscal-period and timestamp check for the fixed SEC development sample."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import date, datetime, timedelta
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.data.store import ROOT, digest
from deepstock.research.provenance import text_sha256
from deepstock.strategies.us.sec_events import history, sessions
from scripts.build_sec_event_history import document_url
from scripts.report_sec_source_pilot import (
    DOCS, EVENTS, GUIDANCE, LAG, MARKERS, TEXT, canonical, require, select, table,
)

REVIEW = DOCS / "us-periodic-ends-20261225.csv"
MATCHES = DOCS / "us-periodic-matches-20261225.csv"
REVIEW_SHA = "1f52c32db6aa2c32d4daff40bab7e60a96094e3606ac0b1edfbfc2eb99b60b45"
MATCH_SHA = "229646823618ef3093ef9de36864ba7e407df0d4fc7b5343315f7406225cb767"
FILINGS = "25db8cd46b01c7566eeb7310869f9fd8c721e5184a9421e2682da56474ccfc91"
ARCHIVE_CHECKS = {
    "submissions-manifest.json": "3bd82a63746a6ecae070c7f34c5e3dcf1642f56ed1b6a4284aff853adf307636",
    "calibration.json": "5cafa039bd6fdc44e082c434950644a5e6510315a3d2949b55c632aab03819b8",
    "calibration-pairs.json": "eeba19cae97fc28900737009708c23ec72a04da7d8782f4829d3bb5d89a23bfb",
}
TAGS = {"period", "statement", "numeric_date", "report_reference"}
MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
          "October", "November", "December")


def period_excerpt(text, day, offset, kind):
    """Check the day at the reviewed location, including split financial table headings."""
    d = date.fromisoformat(day)
    require(0 <= offset < len(text) and kind in TAGS, "Missing reviewed date")
    month = MONTHS[d.month - 1]
    tail = text[offset:offset + 150]
    if kind == "numeric_date":
        numeric = rf"{d.month}/{d.day}/(?:{d.year}|{d.year % 100:02})(?!\d)"
        require(re.match(numeric, tail), "Numeric end changed")
    else:
        name = month[:3] + r"(?:t)?" if month == "September" else month[:3]
        hit = re.match(rf"(?:{month}|{name})\.?\s+0?{d.day}(?!\d)", tail, re.I)
        require(hit, "Wrong period end")
        rest = tail[hit.end():]
        if kind == "statement":
            require(re.search(rf"\b{d.year}\b", rest[:110]), "Missing year in statement")
        else:
            require(re.match(rf"(?:st|nd|rd|th)?(?:,\s*|\s+){d.year}\b", rest, re.I), "Wrong period year")
    return sha256(text[max(0, offset - 96):offset + 384].encode("utf-8")).hexdigest()


def submission_rows(root, ciks):
    """Read only the named CIKs. Retain 2024 original submission metadata."""
    meta = []
    for name, expected in ARCHIVE_CHECKS.items():
        file = root / name
        require(digest(file) == expected, "Changed SEC clock or submissions evidence")
        meta.append(json.loads(file.read_bytes()))
    manifest, calibration, pairs = meta
    derived = history.calibrate_acceptance(pairs)
    require(manifest["complete"] and calibration["complete"] and derived["accepted"] and derived["pairs"] == 500
            and all(calibration[k] == v for k, v in derived.items() if k != "acceptance_mismatches"),
            "Unverified clock calibration")
    # The initial run took its first 50 counterexamples from an unordered set.
    for mode, examples in calibration["acceptance_mismatches"].items():
        bad = {p["accession"] for p in pairs if history.bulk_acceptance_to_utc(p["acceptance_bulk"], mode)
               != sessions.parse_acceptance(p["acceptance_raw"])}
        require(len(examples) == len(derived["acceptance_mismatches"][mode]) and set(examples) <= bad,
                "Invalid counterexample in the clock check")
    filings = {}
    for cik in sorted(ciks):
        data = json.loads((root / "submissions" / f"{cik}.json").read_bytes())
        require(int(data["cik"]) == cik, "Wrong issuer archive")
        records = []
        for row in data["rows"]:
            if row["form"] not in {"8-K", "10-Q", "10-K"} or not row["filing_date"].startswith("2024-"):
                continue
            require(int(row["cik"]) == cik and history.ACCESSION.fullmatch(row["accession"]), "Wrong filing identity")
            accepted = history.bulk_acceptance_to_utc(row["acceptance_bulk"], derived["mode"])
            filing = {k: row[k] for k in ("form", "accession", "report_date", "filing_date", "primary_document")}
            records.append(dict(filing, cik=cik, accepted=accepted.isoformat()))
        require(len({r["accession"] for r in records}) == len(records), "Duplicate SEC accession for issuer")
        filings[cik] = sorted(records, key=lambda r: r["accession"])
    return filings


def link_candidates(event, rows, period):
    """Require the original results filing and a unique issuer and fiscal end."""
    key, cik = event["accession"], event["cik"]
    matched = [r for r in rows if r["accession"] == key and r["cik"] == cik]
    require(len(matched) == 1, "Missing or repeated results filing")
    source = matched[0]
    require(source["form"] == event["form"] == "8-K"
            and event["filing_date"] == source["filing_date"]
            and event["primary_document"] == source["primary_document"]
            and datetime.fromisoformat(source["accepted"]) == datetime.fromisoformat(event["acceptance_at"]),
            "Different original SEC event")
    if not period:
        return []
    return [r for r in rows if r["cik"] == cik and r["form"] in {"10-Q", "10-K"}
            and r["filing_date"].startswith("2024-") and r["report_date"] == period]


def public_match(i, event, filings, period):
    rows = link_candidates(event, filings, period)
    selected = rows[0] if len(rows) == 1 else {}
    url = document_url(event["cik"], selected["accession"], selected["primary_document"]) if selected else ""
    return [i, event["accession"], event["cik"], event["acceptance_at"], event["session"], len(rows),
            *(selected.get(k, "") for k in ("form", "accession", "filing_date", "accepted")), url]


def timing(accepted, filed, session, original):
    """Return necessary timing conditions only. No receipt or XBRL availability is imputed."""
    require(accepted.utcoffset() == original.utcoffset() == timedelta(0), "Expected UTC times")
    local = accepted.astimezone(sessions.NEW_YORK).date()
    require(filed.year == session.year == 2024 and filed >= local and sessions.is_xnys_session(session),
            "Invalid filing or decision date")
    cutoff = sessions.decision_cutoff(session)
    if filed > session:
        category = "later_day"
    elif accepted + LAG >= cutoff:
        category = "missed_clock"
    elif filed == session:
        category = "same_day_possible"
    else:
        category = "earlier_date_possible"
    return category, local < filed, "before" if accepted < original else "equal" if accepted == original else "after"


def read_tables(review=REVIEW, matches=MATCHES):
    markers = table(MARKERS, range(200))
    require(text_sha256(review) == REVIEW_SHA and text_sha256(matches) == MATCH_SHA, "Changed periodic review")
    with review.open(encoding="ascii", newline="") as source:
        periods = list(csv.DictReader(source))
    with matches.open(encoding="ascii", newline="") as source:
        reports = list(csv.DictReader(source))
    require(len(periods) == len(reports) == len(markers), "Incomplete periodic audit")
    for i, (r, m) in enumerate(zip(periods, reports, strict=True)):
        require(r["index"] == m["index"] == str(i) and r["accession"] == m["accession"] == markers[i]["accession"],
                "Different event or order")
        require(bool(r["period"]) == (r["review"] in TAGS) == bool(r["offset"]) == bool(r["excerpt_sha256"]),
                "Inconsistent period evidence")
        require(r["source"] == document_url(int(m["cik"]), r["accession"], r["source"].split("/")[-1]),
                "Wrong release document")
        count = int(m["matches"])
        if r["period"]:
            require(date.fromisoformat(r["period"]) < date.fromisoformat(m["session"]), "Unfinished period")
        else:
            require(count == 0, "Unreviewed fiscal period")
        if count == 1:
            url = document_url(int(m["cik"]), m["report_accession"], m["source"].split("/")[-1])
            require(m["form"] in {"10-Q", "10-K"} and m["source"] == url, "Wrong periodic report")
        else:
            require(count >= 0 and not any(m[k] for k in ("form", "report_accession", "source", "filed", "accepted_utc")),
                    "Selected from unresolved candidates")
    return periods, reports


def verify_archive(root, archive, periods, reports):
    selected = select(root / EVENTS)
    filings = submission_rows(root, {e["cik"] for e in selected})
    require(sha256(canonical(filings)).hexdigest() == FILINGS, "Different submission evidence")
    items = json.loads(gzip.decompress((archive / "text-01.json.gz").read_bytes()))
    require(sha256(canonical(items)).hexdigest() == TEXT, "Different exhibit text")
    for i, (event, item, r, m) in enumerate(zip(selected, items, periods, reports, strict=True)):
        cik = event["cik"]
        require(item["n"] == i and item["accession"] == event["accession"] and item["cik"] == cik,
                "Wrong selected exhibit")
        require(sessions.decision_cutoff(date.fromisoformat(event["session"]))
                == datetime.fromisoformat(event["decision_cutoff"]), "Changed cutoff")
        name = item["exhibit"] if item["exhibits"] else event["primary_document"]
        require(document_url(cik, event["accession"], name) == r["source"]
                and bool(item["exhibits"]) == (r["review"] != "no_exhibit"), "Wrong source document")
        if r["period"]:
            check = period_excerpt(item["text"], r["period"], int(r["offset"]), r["review"])
            require(check == r["excerpt_sha256"], "Period fingerprint changed")
        linked = public_match(i, event, filings[cik], r["period"])
        require(list(m.values()) == [str(v) for v in linked], "Different report or decision date")
    return {"issuers": len(filings), "pairs": 500, "events": len(selected), "filings": sum(map(len, filings.values()))}


def summarize(pairs):
    reasons, forms, clocks, sequence, possible = (Counter() for _ in range(5))
    different_day = passed_later_date = 0
    for r, m in pairs:
        if not r["period"]:
            reasons[r["review"]] += 1
            continue
        if int(m["matches"]) != 1:
            reasons["ambiguous" if int(m["matches"]) else "missing"] += 1
            continue
        status, moved, order = timing(datetime.fromisoformat(m["accepted_utc"]), date.fromisoformat(m["filed"]),
                                      date.fromisoformat(m["session"]), datetime.fromisoformat(m["results_accepted_utc"]))
        forms[m["form"]] += 1
        sequence[order] += 1
        clocks[status] += 1
        different_day += moved
        if status in {"same_day_possible", "earlier_date_possible"}:
            possible[m["form"]] += 1
            passed_later_date += moved
    require(sum(forms.values()) + sum(reasons.values()) == len(pairs), "Lost an event")
    return {"events": len(pairs), "unresolved": dict(reasons), "matched": dict(forms), "timing": dict(clocks),
            "possible": dict(possible), "acceptance_vs_results": dict(sequence), "later_filing_date": different_day,
            "later_filing_date_possible": passed_later_date}


def report(root=None, archive=None):
    periods, reports = read_tables()
    pairs = list(zip(periods, reports, strict=True))
    result = {"all": summarize(pairs), "guidance": summarize([pairs[i] for i in sorted(GUIDANCE)]),
              "quarters": [summarize(pairs[n:n + 50]) for n in range(0, len(pairs), 50)],
              "historical_delivery_verified": False, "trials_run": 0, "orders_authorized": False}
    if root is not None or archive is not None:
        require(root is not None and archive is not None, "Both native archives required")
        result["native"] = verify_archive(root, archive, periods, reports)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", action="store_true", help="Verify local SEC documents and submission metadata")
    args = parser.parse_args()
    base = ROOT / "artifacts/research"
    data = report(base / "us_sec_event_history", base / "sec-news-20261225") if args.native else report()
    print(json.dumps(data, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
