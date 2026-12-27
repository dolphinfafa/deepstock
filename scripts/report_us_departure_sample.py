"""Verify only the retained 2024 H2 development cohort, without outcomes."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import unicodedata

from scripts.report_sec_departure_context import (
    ACCESSION, LEDGER, PINS, RESULTS, DataStore, ROOT, checked_section, context, digest, original_text,
    require, selected_records,
)
from scripts.report_sec_role_links import links
from scripts.audit_cn_statement_timeline import persist, pin

AREA = "us-h2-sources-20261228"
GUARDS = dict(holdout_locked=True, outcomes_examined=False, returns_evaluated=False, strategy_input_approved=False,
              trials_run=0, selection_changed=False, orders_authorized=False, input_changes=0)
KEYS = "825fdf205937feab56d4b523a3de26f10f7780c87804c796ff690f9465e7023b"
NATIVE = "41413c139f5a734d416b3e67bc954c370752d848c254522bfc27bca81a463805"


def normalize(text):
    """Keep letters and digits only, for layout-insensitive comparisons on local evidence."""
    return "".join(c for c in unicodedata.normalize("NFKC", text).casefold() if c.isalnum())


def public_key(row):
    cik, accession, day = int(row["cik"]), row["accession"], row["filing_date"]
    require(0 < cik < 10**10 and ACCESSION.fullmatch(accession) and row["form"] == "8-K"
            and "2024-01-01" <= row["session"] <= "2024-12-31"
            and "2023-12-01" <= day <= row["session"] and date.fromisoformat(day).isoformat() == day,
            "Outside 2024 development records")
    return [str(cik).zfill(10), accession, day]


def descriptors(row, text, receipt):
    key = public_key(row)
    section = checked_section(text, row)
    flags, _ = context(section)
    direct = links(section)
    require(int(key[0]) == receipt[1][0] and receipt[0] == key[1] and receipt[1][3] == key[2],
            "Wrong SEC issuer record")
    return dict(filing=key, receipt=pin(receipt), body=pin(normalize(text)), section=pin(normalize(section)),
                shared=receipt[1][1] != receipt[1][0], direct=bool(direct["explicit_officer"]),
                negated=bool(flags["negative_all"]), conditional=bool(flags["conditional_all"]),
                board=bool(direct["director_only"]), appointment=bool(direct["appointment"]))


def cohort(base):
    records = [r for r in selected_records(base) if r["session"].startswith("2024-")]
    records.sort(key=public_key)
    keys = [public_key(row) for row in records]
    require(len(keys) == len({k[1] for k in keys}) == 117, "Different 2024 retained population")
    return records, keys


def source(root, *, include_text=False):
    base = root / "artifacts/research/us_sec_event_history"
    selected, keys = cohort(base)
    store = DataStore(root)
    items, local = [], {}
    for r in selected:
        text, receipt = original_text(base, store, r)
        items.append(descriptors(r, text, receipt))
        if include_text:
            local[r["accession"]] = (normalize(checked_section(text, r)), normalize(text))
    require(digest(base / LEDGER) == PINS[LEDGER], "Changed original trials")
    native = dict(source=PINS[RESULTS], ledger=PINS[LEDGER], records=items, **GUARDS)
    public = dict(host="quantitative", filings=keys, **GUARDS)
    return native, public, local


def stats(native, public):
    keys = public["filings"]
    rows = native["records"]
    require([r["filing"] for r in rows] == keys, "Mismatched public identity")
    return dict(proof=pin(native), request=pin(public), size=len(keys), issuers=len({k[0] for k in keys}),
                years=Counter(k[2][:4] for k in keys),
                counts={k: sum(r[k] for r in rows) for k in ("shared", "direct", "negated", "conditional", "board",
                                                               "appointment")}, **GUARDS)


def report(root=ROOT, *, save=False):
    native, public, _ = source(root)
    require(pin(native) == NATIVE and pin(public) == KEYS, "Different original H2 evidence")
    result = stats(native, public)
    if save:
        dest = root / "artifacts/research" / AREA
        persist(dest / "native", native)
        persist(dest / "public", public)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
