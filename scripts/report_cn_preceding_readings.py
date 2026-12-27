"""Read each non-shared preceding original twice and preserve distinct layout and native-text evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_documents import EARLIER, INVENTORY, LOCATIONS, locations, manifest, verify
from scripts.cn_advanced_layout import evidence
from scripts.cn_public_reports import pin
from scripts.report_cn_advanced_layouts import summary as layouts
from scripts.report_cn_advanced_readings import reader, summary
from scripts.report_cn_prior_readings import read_files
from scripts.report_cn_statement_evidence import require


def fields(item, code, period, proof):
    """Keep a missing layout explicit on any incomplete two-reader set."""
    row = reader(set())(item, code, period, proof)
    row["physical"] = evidence(item, row) if row["complete"] else None
    return row


def measure(base, scope, cache, *, progress=False, refresh=False):
    schedule = manifest(base, scope)
    stores = locations(base, scope)
    state = verify(base, scope)
    host = "server" if scope == "server" else "quantitative"
    packet = read_files(host, cache, schedule, stores, INVENTORY[scope][-1], fields, progress, refresh)
    require(packet["records"].keys() == schedule.keys() and pin(packet["ledger"]) == state["proof"]
            and all(r["complete"] == bool(r["physical"]) for r in packet["records"].values()),
            "Changed public readings")
    return packet


def report(base, scope, cache, *, progress=False, save=False, refresh=False):
    data = measure(base, scope, cache, progress=progress, refresh=refresh)
    key = pin(data)
    if save:
        require(persist(base / EARLIER / "readings", data) == key, "Different preceding records")
    return dict(scope=scope, proof=key, ledger=pin(data["ledger"]), texts=data["texts"],
                native=summary(data["records"]), supplemental=len(data["secondary"]),
                layouts=layouts({p: r["physical"] for p, r in data["records"].items() if r["complete"]}),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(LOCATIONS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
