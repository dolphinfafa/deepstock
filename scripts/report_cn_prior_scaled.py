"""Read the fixed issuer comparisons at the published precision. Never add these amounts to the fen register."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import PAPERS, YEARS, descriptions
from scripts.cn_prior_scaled import CODES, document, extra_page
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

REGISTER = "9d5a3f2bb54b40605e644fe0a0a3b0bcbb82b23ad24093248a75d230a7c9fb75"
LEDGERS = {PAPERS: "4e163be3df33c2c802ebff9c796549abac78a970bbb91babeb82ebd344bf0462",
           YEARS: "3f300448ecdebb6e236ffcdcb9bf938acd5b9363b6e656104bed5446f23af1de"}


def archive(base, folder, yearly, *, supplement=False):
    require(not supplement or yearly, "Choose annuals for the additional layouts")
    name = YEARS if yearly else PAPERS
    root = base / name
    manifest = json.loads((root / "manifests" / "additional.json").read_bytes())
    index = descriptions(root, annual=yearly)
    require(pin(manifest["records"]) == manifest["sha256"] == LEDGERS[name]
            and pin(index) == manifest["descriptions"], "Different original inventory")
    records, geometry = {}, {}
    for path, (period, code, _) in sorted(index.items()):
        if code not in CODES:
            continue
        file, version = resolve(path, [root])
        require(version == manifest["records"][path][0], "Different scaled original")
        data, proof = cached(file, version, folder)
        value = document(data, code, period, proof, annual_supplement=supplement)
        records[path] = value
        if path.endswith("/1208637839.PDF"):
            geometry[path] = extra_page(file, value)
    if not yearly:
        require(pin(records) == REGISTER and len(records) == 37 and len(geometry) == 1, "Changed interim checks")
    else:
        require(len(records) == 10 and not geometry, "Changed annual checks")
    return dict(records=records, geometry=geometry, ledger=LEDGERS[name],
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


def report(base, folder, *, yearly=False, save=False, supplement=False):
    data = archive(base, folder, yearly, supplement=supplement)
    if save:
        persist(base / PAPERS / "scaled", data)
    records = list(data["records"].values())
    paired = [r["common"] for r in records if r["common"]]
    return dict(proof=pin(data), roles=pin(data["records"]), papers=len(records), common=len(paired),
                pages=sum(bool(v) for v in data["geometry"].values()),
                printed=Counter(r["identity"] for r in records),
                balances={role: Counter(str(p[role]["balanced"]) for p in paired) for role in ("current", "previous")},
                holdout_locked=True, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--annual", action="store_true")
    cli.add_argument("--supplement", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, yearly=args.annual, save=args.save,
                            supplement=args.supplement), sort_keys=True))
