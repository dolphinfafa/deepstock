"""Measure wording in retained H2 sections without reading returns or changing the event sample."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
import gzip
from hashlib import sha256
import json
import re

import pandas as pd

from deepstock.data.store import DataStore, DataQualityError, ROOT, digest
from deepstock.strategies.us.sec_events import rules
from deepstock.strategies.us.sec_events.history import ACCESSION, parse_items
from scripts.audit_sec_event_calendar import EVENTS, LEDGER, PINS, RUN
from scripts.build_sec_event_history import document_url

RESULTS = RUN + "/H2-v1_horizon-events.csv.gz"
REPORT_SHA = "de4d88f536189c0dc82b11b3596f830035dfe6103186132295944d8c604c531b"
DOCUMENTS_SHA = "433577f6041af8980c28472956ba425ed2ee6e609f94c5ae1f040063e6474dd7"
RECEIPTS = "af80e6688a81eae9ae8cf759ded702e97c754e20e4a748f6a7e66986b354a48b"
RULE_COLUMNS = ("section_found", "roles", "officer_departure", "abrupt_markers", "planned", "abrupt", "section_chars")
USECOLS = ["accession", "cik", "form", "session", "filing_date", "primary_document",
           *("rule_" + k for k in RULE_COLUMNS)]


def require(valid, message):
    if not valid:
        raise DataQualityError(message)


def selected_records(base):
    require(all(digest(base / name) == PINS[name] for name in (EVENTS, RESULTS, LEDGER)), "Different H2 evidence")
    path = base / RUN / "report.json"
    manifest = base / "documents-manifest.json"
    require(digest(path) == REPORT_SHA and digest(manifest) == DOCUMENTS_SHA
            and json.loads(manifest.read_bytes())["complete"], "Different selection or capture manifest")
    info = json.loads(path.read_bytes())["selection"]["H2"]
    require((info["selected"], info["dropped_outside_window"]) == (1283, 3), "Unexpected selection counts")
    records = pd.read_csv(base / RESULTS, usecols=USECOLS, dtype=str, keep_default_na=False).to_dict("records")
    keys = {r["accession"] for r in records}
    require(len(records) == len(keys) == info["selected"] - info["dropped_outside_window"]
            and len({r["cik"] for r in records}) == 446, "Changed H2 file scope")
    return records


def submission(base, cik, accession):
    """Look up the original 8-K only, without copying other company filings."""
    archive = json.loads((base / "submissions" / f"{cik}.json").read_bytes())
    require(int(archive["cik"]) == cik, "Wrong issuer archive")
    candidate = [r for r in archive["rows"] if r["accession"] == accession and r["form"] == "8-K"
                 and int(r["cik"]) == cik and r["filing_date"] <= "2024-12-31"]
    require(len(candidate) == 1, "Missing or ambiguous SEC submission")
    rec = candidate[0]
    require("5.02" in parse_items(rec["items_raw"])[0], "Issuer not linked to the item")
    return [rec[k] for k in ("primary_document", "filing_date", "acceptance_bulk", "report_date")]


def check_identity(base, row, saved):
    acc, cik = row["accession"], int(row["cik"])
    archive_cik = int(saved["cik"])
    # The original document stage sorts by accession and CIK and retains the first path.
    require(0 < archive_cik <= cik, "Unexpected primary filing path")
    require(saved["accession"] == acc and "5.02" in saved["items"], "Mismatched primary filing")
    link = submission(base, cik, acc)
    require(link[:2] == [row["primary_document"], row["filing_date"]], "Different issuer filing")
    if archive_cik != cik:
        require(submission(base, archive_cik, acc) == link, "Different shared submission")
    require(document_url(archive_cik, acc, row["primary_document"]) == saved["url"], "Wrong document URL")
    return (cik, archive_cik, *link)


def original_text(base, store, row):
    acc = row["accession"]
    require(ACCESSION.fullmatch(acc) and row["form"] == "8-K"
            and "2015-01-01" <= row["session"] <= "2024-12-31", "Outside retained development sample")
    path = base / "documents" / acc[:10] / (acc + ".json.gz")
    saved_bytes = gzip.decompress(path.read_bytes())
    saved = json.loads(saved_bytes)
    identity = check_identity(base, row, saved)
    url = saved["url"]
    version = saved["capture_version"]
    manifest = store.get(version)
    contract = manifest["contract"]
    require(manifest["id"] == version and manifest["provider"] == contract["provider"] == "SEC"
            and contract["endpoint"] == "filing-primary-document" and manifest["origin"] == "provider_response",
            "Wrong primary receipt")
    raw = json.loads(store.verified_path(manifest, "raw").read_bytes())
    require(raw["http_status"] == 200 and raw["url"] == url
            and datetime.fromisoformat(raw["observed_at"]) == datetime.fromisoformat(saved["observed_at"])
            and rules.html_to_text(raw["body"]) == saved["text"], "Changed primary response or text")
    receipt = (acc, identity, version, manifest["raw_sha256"], sha256(saved_bytes).hexdigest())
    return saved["text"], receipt


def checked_section(text, row):
    computed = rules.departure_rule(text)
    require(computed["abrupt"] is True and all(str(computed[k]) == row["rule_" + k] for k in RULE_COLUMNS),
            "Current and retained text-rule fields disagree")
    return rules.item_section(text, "5.02")


NEGATION = re.compile(r"\b(?:no|not|never|without)(?:\s+[a-z]+){0,9}\s+\Z", re.I | re.ASCII)
CONTINGENCY = re.compile(r"\b(?:if|would|could|may|might|should|unless|without|in\s+the\s+event)"
                         r"(?:\s+[a-z]+){0,12}\s+\Z", re.I | re.ASCII)


def context(section):
    """Count surface wording only. No adjustment to the saved classification."""
    hits = list(rules.ABRUPT.finditer(section))
    terms = {" ".join(m[0].lower().split()) for m in hits}
    roles = {name for name, pattern in rules.ROLE.items() if pattern.search(section)}
    require(terms and roles and rules.DEPARTURE.search(section), "Missing saved rule evidence")
    same_line = any(rules.DEPARTURE.search(line) and rules.ABRUPT.search(line)
                    and any(pattern.search(line) for pattern in rules.ROLE.values()) for line in section.splitlines())
    result = Counter(records=1, both_roles=int(len(roles) == 2), same_line=int(same_line))
    if terms == {"disagreement"}:
        checks = [bool(NEGATION.search(section, 0, m.start())) for m in hits]
        result.update(only_disagreement=1, negative_any=int(any(checks)), negative_all=int(all(checks)))
    if terms <= {"terminated", "for cause"}:
        checks = [bool(CONTINGENCY.search(section, 0, m.start())) for m in hits]
        result.update(only_termination=1, conditional_any=int(any(checks)), conditional_all=int(all(checks)))
    return result, terms


def measure(root, store):
    records = selected_records(root)
    receipts = []
    total, markers = Counter(), Counter()
    years = defaultdict(Counter)
    for row in records:
        text, receipt = original_text(root, store, row)
        section = checked_section(text, row)
        counts, terms = context(section)
        total.update(counts)
        years[row["session"][:4]].update(counts)
        markers.update(terms)
        receipts.append(receipt)
    other_path = sum(r[1][1] != r[1][0] for r in receipts)
    evidence = sha256(json.dumps(sorted(receipts), separators=(",", ":")).encode()).hexdigest()
    require(evidence == RECEIPTS and digest(root / LEDGER) == PINS[LEDGER], "Primary evidence or ledger changed")
    return {"before_window_check": 1283, "outside_window": 3, "distinct_accessions": len({r[0] for r in receipts}),
            "issuers": len({r["cik"] for r in records}), "receipt_index": evidence, "shared_path": other_path,
            "totals": dict(total), "by_year": dict(sorted(years.items())), "by_marker": dict(sorted(markers.items())),
            "trials_run": 0, "selection_changed": False, "returns_evaluated": False, "holdout_locked": True,
            "orders_authorized": False}


if __name__ == "__main__":
    root = ROOT / "artifacts/research/us_sec_event_history"
    print(json.dumps(measure(root, DataStore(ROOT)), sort_keys=True, allow_nan=False))
