"""Compare existing provider coverage for a frozen set of H2 development accessions. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
import re

from deepstock.strategies.us.sec_events import rules
from scripts.capture_us_departure_sources import (
    AREA, ENDPOINTS, GUARDS, KEYS, OLD, ORDER, ROOT, load, persist, pin, read_all, require,
)
from scripts.report_sec_role_links import APPOINT, POST, PRE
from scripts.report_us_departure_sample import normalize

CAPTURE = "8b758bf149a6878793bdb9e089ff5b82614ec759bbf0fa4ff6016ce87e9d1c0d"
EXTRACTS = "37c802ca5e80352e649bf58348ac31a3167583e5c30e93aedb45401d5d23723f"
RECEIPTS = "f9e2ce9d9da0f4a97f8bffcd70d9cc0e4581baa1c149ceb633851978c1c5a47d"
FIELDS = ("primary_category", "secondary_category", "tertiary_category")
STRICT = re.compile(r"\bitem\s*5\.02\b", re.I)
RELAXED = re.compile(r"\bitem\s*5\.02(?!\d)", re.I)
MINIMUM = 32


def prefix(accession, role):
    require(role in ("section", "support") and re.fullmatch(r"[0-9]{10}-24-[0-9]{6}", accession),
            "Unregistered receipt domain")
    return sha256(("H2/2024/" + accession + "/" + role + "/").encode("ascii"))


def fingerprint(accession, role, plain):
    if len(plain) < MINIMUM:
        return None
    digest = prefix(accession, role)
    digest.update(plain.encode())
    return [len(plain), digest.hexdigest()]


def select(key, record, endpoint):
    """An existing multi-day response can include other submissions."""
    cik, acc, d = key
    require(record["path"] == endpoint and record["params"]["cik"] == cik, "Different source")
    selected = []
    outside = Counter()
    for x in record["results"]:
        if x["accession_number"] == acc:
            require(x["cik"] == cik and x["filing_date"] == d, "Issuer or date conflict on accession")
            selected.append(x)
        else:
            outside["other_accession_on_day" if x["filing_date"] == d else "other_day"] += 1
    return selected, outside


def markers(text):
    return dict(departure=bool(rules.DEPARTURE.search(text)), appointment=bool(re.search(APPOINT, text, re.I)),
                ceo=bool(rules.ROLE["ceo"].search(text)), cfo=bool(rules.ROLE["cfo"].search(text)),
                direct=bool(PRE.search(text) or POST.search(text)))


def body(rows):
    for r in rows:
        require(r["form_type"] == "8-K" and (r.get("items_text") is None or isinstance(r["items_text"], str)), "Different original form")
    value = (rows[0].get("items_text") or "") if len(rows) == 1 else ""
    section = rules.item_section(value, "5.02")
    details = dict(available=bool(rows), duplicate=len(rows) > 1, nonempty=bool(value.strip()),
                   heading=bool(STRICT.search(value)), joined=bool(RELAXED.search(value)),
                   section=bool(section), **markers(value))
    return value, section, details


def disclosure(accession, row, text, section):
    labels = [row.get(key) for key in FIELDS]
    require(all(x is None or isinstance(x, str) for x in labels) and
            (row.get("supporting_text") is None or isinstance(row.get("supporting_text"), str)),
            "Wrong disclosure format")
    raw = row.get("supporting_text") or ""
    clean = normalize(raw)
    proof = fingerprint(accession, "support", clean)
    checks = dict(empty=not clean, short=0 < len(clean) < MINIMUM, in_text=bool(clean) and clean in text,
                  in_section=bool(clean) and clean in section, **markers(raw))
    return dict(taxonomy=labels, proof=proof, checks=checks)


def compare(key, records):
    _, acc, _ = key
    category, text = ENDPOINTS
    primary, other_text = select(key, records[text, acc], text)
    labels, other_labels = select(key, records[category, acc], category)
    value, section, flags = body(primary)
    plain, item = normalize(value), normalize(section)
    notes = [disclosure(acc, r, plain, item) for r in labels]
    passages = sorted({tuple(t["proof"]) for t in notes if t["proof"]})
    # The comparison host receives no text, category or role flags.
    public = [key, fingerprint(acc, "section", item), [list(t) for t in passages]]
    return public, dict(key=key, text=flags, section=markers(section), labels=notes,
                        outside=dict(text=other_text, labels=other_labels),
                        selection=pin([primary, labels]))


def checked(records):
    summary = {k: Counter() for k in ("text", "section", "labels", "passages", "passage_filings",
                                       "other_text", "other_labels", "category_coverage")}
    taxonomy = {field: Counter() for field in FIELDS}
    category_rows = {field: Counter() for field in FIELDS}
    for item in records:
        for name in ("text", "section"):
            summary[name].update(k for k, v in item[name].items() if v)
        for name, count in item["outside"].items():
            summary["other_" + name].update(count)
        tags = item["labels"]
        paths = {tuple(t["taxonomy"]) for t in tags}
        queries = {tuple(t["proof"]) for t in tags if t["proof"]}
        summary["labels"].update(filings=int(bool(tags)), rows=len(tags), multiple=int(len(tags) > 1),
                                 repeated_paths=len(tags)-len(paths), passages=len(queries),
                                 checked=int(bool(queries)), repeated_passages=sum(bool(t["proof"]) for t in tags)-len(queries))
        for i, field in enumerate(FIELDS):
            values = [t["taxonomy"][i] for t in tags if t["taxonomy"][i]]
            category_rows[field].update(values)
            taxonomy[field].update(set(values))
            summary["category_coverage"][field] += bool(values)
        for t in tags:
            summary["passages"].update(k for k, v in t["checks"].items() if v)
        summary["passage_filings"].update({k for t in tags for k, v in t["checks"].items() if v})
    return dict(total=len(records), **summary, taxonomy=taxonomy, rows_by_category=category_rows)


def build(root):
    base = root / "artifacts/research" / AREA
    keys, old, new, size = read_all(root)
    data = old | new
    source = load(base / "receipts", CAPTURE)
    require(source == dict(host="server", old=OLD, public=KEYS, order=ORDER,
                           sources=[[p, k, pin(v)] for (p, k), v in sorted(data.items())], size=size, **GUARDS),
            "Different observations or filters")
    public, records = [], []
    for key in keys:
        receipt, record = compare(key, data)
        public.append(receipt)
        records.append(record)
    require(len(public) == len(records) == 117 and len(old) == 4 and len(new) == 230,
            "Incomplete development comparison")
    transfer = dict(host="server", source=CAPTURE, keys=KEYS, matches=public, **GUARDS)
    report = dict(host="server", source=CAPTURE, proof_set=pin(transfer), details=records,
                  counts=checked(records), **GUARDS)
    return transfer, report


def report(root=ROOT, *, save=False):
    transfer, summary = build(root)
    require(pin(transfer) == RECEIPTS and pin(summary) == EXTRACTS, "Changed original provider reading")
    if save:
        base = root / "artifacts/research" / AREA
        persist(base / "results", summary)
        persist(base / "matches", transfer)
    return dict(proof=pin(summary), public=pin(transfer), results=summary["counts"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
