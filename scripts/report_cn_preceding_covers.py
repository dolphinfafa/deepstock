"""Independently verify the identity on non-shared earlier covers. No monetary fields."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_covers import INVENTORY, LOCATIONS, NAMES, ledger, locations, manifest
from scripts.cn_public_reports import pin
from scripts.report_cn_advanced_covers import read_rows
from scripts.report_cn_statement_evidence import require


def read(base, scope, *, progress=False):
    return read_rows(scope, manifest(base, scope), ledger(base, scope), locations(base, scope),
                     INVENTORY[scope][-1], progress=progress)


def report(base, scope, *, save=False, progress=False):
    data = read(base, scope, progress=progress)
    if save:
        require(persist(base / NAMES / "readings", data) == pin(data), "Different issuer readings")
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
