"""Freeze both native and physical readings, retaining unconfirmed values and every prior-column conflict."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import INVENTORY, ROOT, ledger, locations, manifest
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import pin
from scripts.report_cn_advanced_layouts import summary as layouts
from scripts.report_cn_advanced_readings import summary
from scripts.report_cn_preceding_readings import fields
from scripts.report_cn_prior_readings import expanded, read_files
from scripts.report_cn_statement_evidence import require


def measure(base, scope, cache, *, progress=False, refresh=False):
    schedule = manifest(base, scope)
    receipts = ledger(base, scope)
    stores = locations(base, scope)
    host = "server" if scope == "server" else "quantitative"
    packet = read_files(host, cache, schedule, stores, INVENTORY[scope][2], fields, progress, refresh)
    records = packet["records"]
    require(packet["ledger"] == receipts and records.keys() == schedule.keys() == receipts.keys()
            and all([x["period"], x["code"]] == schedule[p][:2] and x["source"] == receipts[p][0]
                    and x["complete"] == bool(x["physical"]) and x["status"] != "notice"
                    for p, x in records.items()), "Different comparative source or incomplete receipt")
    for p, row in expanded(packet).items():
        require(row["complete"] == bool(row["physical"]) and (not row["physical"] or
                row["proof"] == row["physical"]["proof"] and row["source"] == row["physical"]["source"]),
                "Unconfirmed supplemental location")
    return packet


def report(base, scope, cache, *, save=False, progress=False, refresh=False):
    packet = measure(base, scope, cache, progress=progress, refresh=refresh)
    key = pin(packet)
    if save:
        require(persist(base / ROOT / "readings", packet) == key, "Different comparative readings")
    checked = expanded(packet)
    return dict(proof=key, scope=scope, texts=packet["texts"], ledger=pin(packet["ledger"]),
                native=summary(packet["records"]), retained=summary(checked),
                supplements=Counter(v["outcome"] for v in packet["secondary"].values()),
                physical=layouts({p: r["physical"] for p, r in checked.items() if r["complete"]}),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(INVENTORY))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
