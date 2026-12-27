"""Preserve the native and physical annual readings before checking the provider's first subsequent month."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import SERVER
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_missing_earnings import DOCUMENTS, LEDGER, MISSING, inventory, pin, require
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_late_cutoffs import YEAR
from scripts.report_cn_preceding_readings import fields
from scripts.report_cn_prior_readings import read_files


READING = "38f8944fa182127ab49739f99df32e32159cec05ad019eb28d60f18af7d07c88"


def report(base, cache, *, save=False, progress=False, refresh=False):
    _, _, _, titles, ledger = inventory(base)
    schedule = {p: [YEAR, r[0], (ledger[p][-1] + 1023) // 1024] for p, r in titles.items()}
    stores = [base / name for name in SERVER]
    packet = read_files("server", cache, schedule, stores, DOCUMENTS, fields, progress, refresh)
    data = packet["records"]
    require(packet["ledger"] == ledger and pin(ledger) == LEDGER and data.keys() == titles.keys()
            and all(r["source"] == ledger[p][0] and r["period"] == YEAR and r["code"] == titles[p][0]
                    and r["complete"] == bool(r["physical"]) for p, r in data.items()),
            "Wrong source, period or receipt")
    key = pin(packet)
    require(key == READING, "Different annual readings")
    if save:
        require(persist(base / MISSING / "annual", packet) == key, "Different later annual readings")
    return dict(proof=key, titles=DOCUMENTS, texts=packet["texts"], documents=len(data),
                pages=sum(r["pages"] for r in data.values()), incomplete=sum(not r["complete"] for r in data.values()),
                secondary=len(packet["secondary"]), identity=Counter(r["status"] for r in data.values()),
                native=sum(bool(r["common"]) for r in data.values()),
                repeated=sum(bool(r["physical"] and len({v[0] for v in r["physical"]["common"]}) > 1)
                             for r in data.values()),
                checked=sum(bool(r.get("checked_sum")) for r in data.values()),
                balanced=sum(bool(r.get("balanced")) for r in data.values()), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
