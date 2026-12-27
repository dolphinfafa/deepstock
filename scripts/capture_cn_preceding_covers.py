"""Read only the predeclared earlier identity covers. Acquire missing summaries only by explicit request."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_advanced_documents import (
    FOLDER, PRIOR, SERVER, fixed_ledger, validate_manifest,
)
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_directory import FOLDER as PREVIOUS
from scripts.capture_cn_preceding_documents import EARLIER
from scripts.capture_cn_advanced_identity import COVERS
from scripts.cn_public_reports import pin
from scripts.report_cn_statement_evidence import require

NAMES = "cn-preceding-identity-20261227"
MAXIMUM = 8 * 2**20
BUDGET = 384 * 2**20
INVENTORY = {
    "shared": (162, 149635, "4836f1de65411551e921470fc03d49b985c95c9769aec1c7e2d27c0404d15506"),
    "server": (282, 459558, "ddc7cb25807d2782b592d6da9c4bbc8874d2eb40d1e121bbf1553443d4455a05"),
    "previous": (173, 408627, "997956d8ffa4a40532b64eb7c35ad2b97131fd654265f7e7a4b13f13bd16089f"),
    "additional": (531, 174894, "baa0dc5e5a7b9b6c52a52bc7dec81bbf04a43044fd6e66ae9d3b2e49568e14cd"),
    "unheld": (351, 807303, "d8894c24c12b35e0786c25e06cae4fbc6cba0cc2b36bd39a85485482d33d855b"),
}
HELD = {
    "server": "db212e4d0f8bbab1b3a13771c68d174310860d8282e3ddab7aa0c1e817ea195d",
    "previous": "91f1cb327e670c022e75e8bd1311c44050b66e45a8dcc70d115e1ff5dcfb1c49",
}
LOCATIONS = {"server": (*SERVER, PREVIOUS), "previous": (*PRIOR, FOLDER, EARLIER, COVERS), "additional": (NAMES,)}


def manifest(base, scope):
    require(scope in LOCATIONS, "Read only the selected historical documents")
    rows = json.loads((base / NAMES / (scope + ".json")).read_bytes())
    # Earlier fiscal years are allowed only on their actual in-scope disclosure dates.
    validate_manifest(rows, INVENTORY[scope], earliest="20091231")
    require(all(v[0][4:] in {"1231", "0630"} for v in rows.values()), "Annual or half-year covers only")
    return rows


def locations(base, scope):
    return [base / folder for folder in LOCATIONS[scope]]


def provision(schedule, present):
    validate_manifest(schedule, INVENTORY["additional"], earliest="20091231")
    return BUDGET


def ledger(base, scope, *, fetch=False, progress=False):
    require(not fetch or scope == "additional", "No requests for retained documents")
    rows = manifest(base, scope)
    archives = {key: locations(base, key) for key in LOCATIONS}
    return fixed_ledger(base / NAMES, scope, rows, archives, HELD, provision, MAXIMUM,
                        fetch=fetch, progress=progress)


def verify(base, scope, *, fetch=False, progress=False):
    data = ledger(base, scope, fetch=fetch, progress=progress)
    return dict(scope=scope, manifest=INVENTORY[scope][-1], number=len(data),
                bytes=sum(v[-1] for v in data.values()), proof=pin(data),
                strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(LOCATIONS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(verify(**vars(cli.parse_args())), sort_keys=True))
