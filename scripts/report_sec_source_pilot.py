"""Check public clocks and the fixed guidance pilot. Offline only, with optional native evidence."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

from deepstock.data.store import ROOT, DataQualityError, digest
from deepstock.research.provenance import text_sha256
from deepstock.strategies.us.sec_events import sessions
from deepstock.strategies.us.sec_events.rules import html_to_text
from scripts.audit_sec_event_calendar import EVENTS, PINS
from scripts.build_sec_event_history import document_url

DOCS = ROOT / "docs/research"
CLOCKS = "us-issuer-clocks-20261225.csv"
READING = "us-guidance-reading-20261225.csv"
WIRES = "us-news-releases-20261225.csv"
MATCHES = {1, 6, 10, 16, 20, 25, 27, 33, 50, 55, 56, 64, 84, 86, 91}
FILING_SEARCH = "33efa2b0de3ad6f82cef1085c6adc165b248a3f6f89aa802143b4d6d65a38796"
MARKERS = "us-filing-markers-20261225.csv"
CALLS = "us-call-materials-20261225.csv"
FILES = {
    CALLS: "433ddeb1f984f2f0729f798967adf4470d13be7525d5b744158eb732cc5858c9",
    MARKERS: "634fda043a9e7d2434d1458362030f50f4c54a64cc818738b16f415dff2e78fb",
    WIRES: "b5f2be94d55b36d2147c3e0c6ff0c718690b5cc1914764504d22ad983f75b0e3",
    CLOCKS: "e22e2d037afd802a48213666cab092384fcd228dbb1719df396c2a054248f338",
    READING: "06eaa6b1d171487ee7db38d35d3704a5c4f32b57917ae97c7c8558f5cfcc51b8",
}
SAMPLE = "b54ba998914848831eb176c60647f96030061286602d436234f74805aa00ad56"
COVER = "699db68951565aedbe79d08581ea5b71cc7132fe9b05bfd6da1f835e9310b45d"
TEXT = "f7de1e52f7c5068ad6ce9421096d45c08b855197dd8a4c0beccd613ec932d2a6"
GUIDANCE = {q * 50 + j for q in range(4) for j in range(8)}
LATE = {69, 100, 102, 118, 126, 169, 181}
CHANGES = {"up", "down", "narrowed", "mixed", "withdrawn", "maintained"}
PHRASE = re.compile(
    r"\b(?:raise(?:s|d)?|increase(?:s|d)?|lower(?:s|ed)?|decrease(?:s|d)?|reaffirm(?:s|ed)?|"
    r"reiterate(?:s|d)?|maintain(?:s|ed)?|narrow(?:s|ed)?|withdraw(?:s|n)?)"
    r"\s+(?:[\w-]+\s+){0,4}(?:guidance|outlook)\b", re.I)
LAG = timedelta(minutes=30)


def require(ok, label):
    if not ok:
        raise DataQualityError(label)


def canonical(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=True, separators=(",", ":")) + "\n").encode()


def table(name, expected, docs=DOCS):
    path = docs / name
    require(text_sha256(path) == FILES[name], "Changed source review table")
    with path.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    require([int(r["index"]) for r in rows] == sorted(expected) and
            len({r["accession"] for r in rows}) == len(rows), "Sample coverage mismatch")
    return {int(row["index"]): row for row in rows}


def phrase_hits(text):
    return " ".join(m.group().split()[0].lower() for m in PHRASE.finditer(text))


def compare_reading(rows):
    counts, agreement = Counter(), Counter()
    for r in rows:
        label = r["label"]
        require(label in CHANGES | {"absent", "stated", "ambiguous"}, "Unknown guidance state")
        counts[label] += 1
        if label == "ambiguous":
            continue
        hit = bool(r["rule_hits"])
        if label in CHANGES:
            agreement["both" if hit else "reading_only"] += 1
        else:
            agreement["phrase_only" if hit else "neither"] += 1
    return {"states": dict(counts), "agreement": {s: agreement[s] for s in
            ("both", "reading_only", "phrase_only", "neither")}, "unscored": counts["ambiguous"]}


def check_clock(row):
    """Only compare public clocks. Never impute a missing time or a historical vendor delivery."""
    accepted = datetime.fromisoformat(row["acceptance_utc"])
    require(accepted.utcoffset() == timedelta(0) and accepted.year == 2024, "Expected 2024 UTC acceptance")
    baseline = max(sessions.sec_public_at(accepted, "8-K"), accepted + LAG)
    original = sessions.assign_session(baseline)[0]
    require(original.isoformat() == row["recorded_session"], "Different recorded decision date")
    if row["kind"] in ("date_only", "conference_schedule"):
        require(not row["clock_et"], "Unverified publication clock")
        return {"relation": "unknown", "decision": "unknown"}
    require(row["kind"] in ("wire", "syndicated") and
            re.fullmatch(r"2024-\d\d-\d\d \d\d:\d\d", row["publication_day"] + " " + row["clock_et"]),
            "Missing minute evidence")
    t = datetime.strptime(row["publication_day"] + row["clock_et"], "%Y-%m-%d%H:%M")
    stamp = t.replace(tzinfo=sessions.NEW_YORK).astimezone(timezone.utc)
    # One-minute resolution. Never infer ordering within the same displayed minute.
    if stamp <= accepted < stamp + timedelta(minutes=1):
        relation = "same_minute"
    else:
        relation = "earlier" if stamp < accepted else "later"
    day = sessions.assign_session(stamp + LAG)[0]
    return {"relation": relation, "decision": "earlier" if day < original else "same" if day == original else "later",
            "candidate_session": day.isoformat()}


def clock_counts(rows):
    results = {n: check_clock(row) for n, row in rows.items()}
    require({k for k, row in rows.items() if
             datetime.fromisoformat(row["acceptance_utc"]).astimezone(sessions.NEW_YORK).strftime(
                 "%H:%M") < "16:00" and
             datetime.fromisoformat(row["acceptance_utc"]).astimezone(sessions.NEW_YORK).date().isoformat()
             < row["recorded_session"]} == LATE, "Time-sensitive sample changed")
    return {"sources": dict(Counter(r["kind"] for r in rows.values())),
            "relative_to_acceptance": dict(Counter(r["relation"] for r in results.values())),
            "relative_to_session": dict(Counter(r["decision"] for r in results.values())),
            "earlier": {str(i): row["candidate_session"] for i, row in results.items()
                        if row["decision"] == "earlier"}}


def select(events):
    """Rebuild the locked 200 using identifiers and dates from the development file only."""
    require(digest(events) == PINS[EVENTS], "Different SEC development file")
    pools = defaultdict(dict)
    fields = ("accession", "form", "primary_document", "session", "filing_date",
              "acceptance_at", "hist_available_at", "decision_cutoff")
    with gzip.open(events, "rt", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            if (row["event_type"] != "results_of_operations" or row["form"] != "8-K"
                    or not row["session"].startswith("2024-") or not row["filing_date"].startswith("2024-")):
                continue
            q = (int(row["session"][5:7]) - 1) // 3 + 1
            record = dict({key: row[key] for key in fields}, cik=int(row["cik"]), q=q)
            k = record["cik"], record["accession"]
            require(pools[q].setdefault(k, record) == record, "Conflicting issuer and accession")
    chosen = []
    for q, target in enumerate((533, 514, 505, 510), 1):
        require(len(pools[q]) == target, "Different development candidates")
        ordered = sorted(pools[q].values(),
                         key=lambda e: sha256(("sec-news-20261225/" + e["accession"]).encode()).hexdigest())
        seen = set()
        for r in ordered:
            if r["cik"] in seen:
                continue
            chosen.append(r)
            seen.add(r["cik"])
            if len(seen) == 50:
                break
    require(sha256(canonical(chosen)).hexdigest() == SAMPLE, "Different selected filings")
    return chosen


def local_document(root, version, record, name):
    require(re.fullmatch("[0-9a-f]{64}", version), "Invalid evidence identifier")
    raw = gzip.decompress((root / "raw" / (version + ".json.gz")).read_bytes())
    require(sha256(raw).hexdigest() == version, "Changed archived response")
    response = json.loads(raw)
    require(response["http_status"] == 200 and response["url"] == document_url(
        record["cik"], record["accession"], name), "Different SEC document")
    return " ".join(html_to_text(response["body"]).split())


def matched_clocks(wires, clocks):
    """Count once per confirmed issuer release. The targeted public review has overlapping names."""
    overlap = wires.keys() & clocks.keys()
    fields = ("accession", "publication_day", "clock_et", "recorded_session", "acceptance_utc")
    require(all(wires[n][f] == clocks[n][f] for n in overlap for f in fields),
            "Overlapping public clocks differ")
    result = [check_clock(row) for row in wires.values()]
    return {"matches": len(result), "also_in_targeted_review": len(overlap),
            "relative_to_acceptance": dict(Counter(r["relation"] for r in result)),
            "relative_to_session": dict(Counter(r["decision"] for r in result))}


ITEM_202 = re.compile(r"\bitem\s*2\.02\b", re.I)


def document_markers(n, record, primary, release):
    """Only public filing identifiers and same-text rule flags leave this reader."""
    return {"index": n, "accession": record["accession"], "item_heading": int(bool(ITEM_202.search(primary))),
            "primary_rule": int(bool(phrase_hits(primary))), "has_exhibit": int(bool(release)),
            "exhibit_rule": int(bool(phrase_hits(release)))}


def call_bounds(calls, clocks):
    """A scheduled start gives an optimistic lower bound. It is never a text receipt."""
    status = Counter()
    timing, complete, after_wire = Counter(), Counter(), Counter()
    for n, r in calls.items():
        base = clocks[n]
        state = r["coverage"]
        require(state in {"qa", "indexed_qa", "prepared", "schedule", "different_event"}
                and r["accession"] == base["accession"] and r["schedule"].startswith("https://")
                and r["source"].startswith("https://"), "Incorrect call material")
        require((state in {"qa", "indexed_qa", "prepared"}) == bool(r["evidence_page"]),
                "Missing or unexpected page")
        status[state] += 1
        if state == "different_event":
            continue
        start = datetime.strptime(r["call_day"] + r["clock_et"], "%Y-%m-%d%H:%M").replace(tzinfo=sessions.NEW_YORK)
        earliest = sessions.assign_session(start + LAG)[0].isoformat()
        decision = base["recorded_session"]
        require(start.year == 2024 and r["call_day"] >= base["publication_day"], "Wrong call date")
        possible = earliest <= decision
        timing["start_possible" if possible else "start_too_late"] += 1
        if state not in {"qa", "indexed_qa"}:
            continue
        complete["start_possible" if possible else "start_too_late"] += 1
        if r["scheduled_end_et"]:
            end = datetime.strptime(r["call_day"] + r["scheduled_end_et"], "%Y-%m-%d%H:%M").replace(
                tzinfo=sessions.NEW_YORK)
            require(end > start, "Invalid scheduled end")
            possible = sessions.assign_session(end + LAG)[0].isoformat() <= decision
        complete["not_ruled_out" if possible else "ruled_out"] += 1
        check = check_clock(base)
        if check["decision"] == "earlier":
            after_wire["start_possible" if earliest <= check["candidate_session"] else "start_too_late"] += 1
    return {"material": dict(status), "start_only": dict(timing), "with_questions": dict(complete),
            "also_earlier_wire": dict(after_wire), "historical_receipt_verified": False}


def verify_archive(root, history, reading, clocks, wires, markers, calls):
    selected = select(history / EVENTS)
    inputs = [[i, r["cik"], r["accession"], r["filing_date"]] for i, r in enumerate(selected)]
    require(sha256(canonical(inputs)).hexdigest() == FILING_SEARCH, "Changed filing search inputs")
    require((root / "sample.json").read_bytes() == canonical(selected) and
            digest(root / "public-search.json") == COVER, "Different search or sampling evidence")
    decoded = json.loads(gzip.decompress((root / "text-01.json.gz").read_bytes()))
    require(len(decoded) == 200 and sha256(canonical(decoded)).hexdigest() == TEXT, "Changed text")
    exhibits = missing = 0
    late = set()
    for n, (record, item) in enumerate(zip(selected, decoded, strict=True)):
        acc = record["accession"]
        require((item["n"], item["accession"], item["cik"]) == (n, acc, record["cik"]), "Reordered exhibit")
        accepted = datetime.fromisoformat(record["acceptance_at"])
        local = accepted.astimezone(sessions.NEW_YORK)
        available = max(sessions.sec_public_at(accepted, "8-K"), accepted + LAG)
        require(available == datetime.fromisoformat(record["hist_available_at"]) and
                sessions.assign_session(available)[0].isoformat() == record["session"], "Original clock changed")
        if local.hour < 16 and local.date().isoformat() < record["session"]:
            late.add(n)
        receipt = json.loads((root / "receipts" / (acc + ".json")).read_bytes())
        primary = local_document(root, receipt["primary"], record, record["primary_document"])
        files = receipt["exhibits"]
        extra = root / "extra" / (acc + ".json")
        if extra.exists():
            additional = json.loads(extra.read_bytes())
            require(not files.keys() & additional.keys(), "Overlapping exhibit receipts")
            files.update(additional)
        texts = {k: local_document(root, v, record, k) for k, v in files.items()}
        require(item["exhibits"] == len(texts) and
                item["text"] == (texts[item["exhibit"]] if texts else ""), "Different selected exhibit")
        marks = document_markers(n, record, primary, item["text"])
        require({k: str(v) for k, v in marks.items()} == markers[n], "Incorrect primary or exhibit evidence")
        exhibits += len(files)
        missing += int(not files)
        if n in wires:
            w = wires[n]
            require(w["accession"] == acc and w["recorded_session"] == record["session"] and
                    w["filed"] == record["filing_date"] and datetime.fromisoformat(w["acceptance_utc"]) == accepted
                    and w["filing_source"] == document_url(record["cik"], acc, item["exhibit"]),
                    "Mismatched issuer release")
        if n in clocks:
            r = clocks[n]
            require(r["accession"] == acc and r["recorded_session"] == record["session"] and
                    r["filed"] == record["filing_date"] and datetime.fromisoformat(r["acceptance_utc"]) == accepted
                    and r["filing_source"] == document_url(record["cik"], acc, record["primary_document"]),
                    "Public clock and SEC evidence disagree")
        if n in calls and calls[n]["schedule"].startswith("https://www.sec.gov/"):
            require(calls[n]["schedule"] == document_url(record["cik"], acc, item["exhibit"]),
                    "Wrong call announcement")
        if n in reading:
            r = reading[n]
            require(r["accession"] == acc and r["exhibit"] == item["exhibit"] and
                    r["rule_hits"] == phrase_hits(item["text"]), "Different guidance inputs")
            name = r["source"].rsplit("/", 1)[-1]
            require(r["source"] == document_url(record["cik"], acc, name), "Different guidance source")
            offset = int(r["offset"])
            passage = texts[name][max(0, offset - 96):offset + 384]
            require(sha256(passage.encode()).hexdigest() == r["excerpt_sha256"], "Different review passage")
    require(late == LATE and exhibits == 263 and missing == 2, "Unexpected native sample composition")
    return {"primary": len(selected), "exhibits": exhibits, "without_exhibit": missing, "issuers": len(
        {r["cik"] for r in selected})}


def report(archive=None, history=None):
    clocks, reading = table(CLOCKS, GUIDANCE | LATE), table(READING, GUIDANCE)
    require(all(clocks[i]["accession"] == r["accession"] for i, r in reading.items()), "Different review keys")
    wires = table(WIRES, MATCHES)
    markers = table(MARKERS, range(200))
    calls = table(CALLS, GUIDANCE)
    results = {"clocks": clock_counts(clocks), "guidance": compare_reading(reading.values()),
               "matched_wires": matched_clocks(wires, clocks), "calls": call_bounds(calls, clocks),
               "document_markers": {k: sum(int(r[k]) for r in markers.values()) for k in
                                    ("item_heading", "primary_rule", "has_exhibit", "exhibit_rule")},
               "historical_delivery_verified": False, "trials_run": 0, "orders_authorized": False}
    if archive is not None:
        results["native"] = verify_archive(archive, history, reading, clocks, wires, markers, calls)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Optional local SEC document archive")
    parser.add_argument("--history", type=Path, default=ROOT / "artifacts/research/us_sec_event_history")
    args = parser.parse_args()
    print(json.dumps(report(args.archive, args.history), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
