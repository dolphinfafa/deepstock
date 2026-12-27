"""Recheck retained covers and optionally collect only the fixed missing public summaries."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_advanced_documents import (
    FOLDER, PRIOR, SERVER, fixed_ledger, validate_manifest,
)
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_directory import FOLDER as PREVIOUS
from scripts.cn_public_reports import pin, resolve as resolve
from scripts.report_cn_statement_evidence import require

COVERS = "cn-advanced-identity-20261227"
BUDGET = 320 * 2**20
MAXIMUM = 8 * 2**20
INVENTORY = {
    "server": (52, 117390, "295fb2aff6b497ed59e6a227c4d413c2bcab993e16a6ed32c09922a75ebd0de4"),
    "previous": (155, 399061, "601f112e8190d797d348be662f3286724dbdae94d0bc102ff56f976a96448190"),
    "additional": (465, 142676, "e56687526c467e87b268110b94f3a63b99fd4550efe1051ef9d95b877acda355"),
    "unheld": (260, 660674, "55a8967f856dc0cf3d368516e1e6ab41aa2522b83d0a1a8072fe31748bfe11ab"),
}
HELD = {
    "server": "715fdabb43af72ab4f10797dbf54ada698b6ae675ba821ff1c89d60992cb149f",
    "previous": "953f6841f32367eaf3646417a32545557f26a6aa9254168f4d2ed2bb4561e07e",
}
LOCATIONS = {"server": (*SERVER, PREVIOUS), "previous": (*PRIOR, FOLDER), "additional": (COVERS,)}


def manifest(base, scope):
    require(scope in LOCATIONS, "Read only the selected historical documents")
    rows = json.loads((base / COVERS / (scope + ".json")).read_bytes())
    # Six FY2009 summaries released in 2010 are eligible as cover evidence only.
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
    return fixed_ledger(base / COVERS, scope, rows, archives, HELD, provision, MAXIMUM,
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
