"""Keep annual extraction on each collection host. Save only public positions and typed digests."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import Y_ADDITIONAL, Y_EXISTING, YEARS, check_inputs, descriptions, verify
from scripts.cn_prior_annual_fields import count, document
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_readings import expanded, read_files
from scripts.report_cn_statement_evidence import require


def report(base, host, cache, *, save=False, progress=False, refresh=False):
    root = base / YEARS
    if host == "server":
        from scripts.report_cn_prior_inventory import retained
        version = Y_EXISTING
        files = json.loads((root / "manifests" / (version + ".json")).read_bytes())
        check_inputs(files, version)
        locations = retained(base)
    else:
        require(host == "quantitative", "Choose the source host")
        verify(root, annual=True)
        files = descriptions(root, annual=True)
        locations, version = [root], Y_ADDITIONAL
    data = read_files(host, cache, files, locations, version, document, progress, refresh)
    if save:
        persist(root / "readings", data)
    return dict(original=count(data["records"]), supplemental=count(expanded(data)),
                statuses=Counter(r["outcome"] for r in data["secondary"].values()),
                receipts=pin(data["ledger"]), evidence=pin(data), texts=data["texts"],
                holdout_locked=True, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--host", choices=("server", "quantitative"), required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.host, args.cache, save=args.save, progress=args.progress,
                            refresh=args.refresh), sort_keys=True))
