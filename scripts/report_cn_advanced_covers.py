"""Independent host-side cover evidence for earlier fiscal issuers. No statement or return comparison."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_identity import COVERS, INVENTORY, LOCATIONS, ledger, locations, manifest
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_text import VERSIONS, extract
from scripts.cn_public_reports import pin, resolve
from scripts.report_cn_prior_covers import inspect
from scripts.report_cn_statement_evidence import require


def read(base, scope, *, progress=False):
    rows = manifest(base, scope)
    receipts = ledger(base, scope)
    roots = locations(base, scope)
    return read_rows(scope, rows, receipts, roots, INVENTORY[scope][-1], progress=progress)


def read_rows(scope, rows, receipts, roots, proof, *, progress=False):
    require(scope in LOCATIONS and receipts.keys() == rows.keys() and pin(rows) == proof, "Different cover scope")
    host = "server" if scope == "server" else "quantitative"
    evidence = {}
    for i, (p, (period, code, _)) in enumerate(sorted(rows.items()), 1):
        entry = resolve(p, roots)
        require(entry and entry[1] == receipts[p][0], "Changed identity receipt")
        file, sha = entry
        data = extract(file, limit=10)
        require(digest(file) == sha and file.stat().st_size == receipts[p][-1], "Changed cover during reading")
        evidence[p] = inspect(data, code, period)
        if progress and (i == 1 or i % 50 == 0 or i == len(rows)):
            print(json.dumps(dict(processed=i, total=len(rows))), flush=True)
    return dict(ledger=receipts, records=evidence, secondary={}, host=host, source=proof,
                versions=VERSIONS, texts=pin({p: a["proof"] for p, a in evidence.items()}),
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


def report(base, scope, *, save=False, progress=False):
    data = read(base, scope, progress=progress)
    if save:
        persist(base / COVERS / "readings", data)
    records = list(data["records"].values())
    return dict(evidence=pin(data), receipts=pin(data["ledger"]), files=len(records),
                pages=sum(v["pages"][0] for v in records),
                explicit=sum(v["printed"] and v["complete"] for v in records),
                forms=Counter(v["form"] for v in records), status=Counter(v["status"] for v in records),
                holdout_locked=True, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("scope", choices=sorted(LOCATIONS))
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
