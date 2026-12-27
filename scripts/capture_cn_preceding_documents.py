"""Verify the retained earlier reports and optionally collect only the fixed missing originals."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_advanced_documents import (
    FOLDER, PRIOR, SERVER, fixed_ledger, validate_manifest,
)
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_directory import FOLDER as PREVIOUS
from scripts.cn_public_reports import pin
from scripts.report_cn_statement_evidence import require

EARLIER = "cn-advanced-preceding-20261227"
BUDGET = 5 * 2**29
MAXIMUM = 40 * 2**20
INVENTORY = {
    "shared": (448, 1145207, "893e81d3844e6adc54ad18428ac5649f80f5040a083a1d8784ae83acdff02c60"),
    "server": (310, 231197, "cf9ea28de8e5a78057bff2a99e2bd5cf1e675a3a8bd69ef66d0e2c6f1ae2c639"),
    "previous": (12, 11292, "f721b4cfdf304412e4d513ebd3f432a81a013abdee6aa2f3b4fdab30680e126d"),
    "additional": (936, 1335310, "c903b7a774660516bbb995d7be6c0fac52a102254ee762117211a5f83c44e2ef"),
}
HELD = {
    "server": "173ba40b5eafb773ca2397644bcfe4cc3f15e8ca4636ed4900bfc38be8a4ff47",
    "previous": "9dd75ce80347c8aaf3104299bc9c99d6725c6a4dd822a1e0702a3b8f3d4ed545",
}
LOCATIONS = {"server": (*SERVER, PREVIOUS), "previous": (*PRIOR, FOLDER), "additional": (EARLIER,)}


def manifest(base, scope):
    require(scope in LOCATIONS, "Read only the selected historical documents")
    rows = json.loads((base / EARLIER / (scope + ".json")).read_bytes())
    validate_manifest(rows, INVENTORY[scope])
    return rows


def locations(base, scope):
    return [base / folder for folder in LOCATIONS[scope]]


def provision(schedule, present):
    validate_manifest(schedule, INVENTORY["additional"])
    return BUDGET


def ledger(base, scope, *, fetch=False, progress=False):
    require(not fetch or scope == "additional", "No requests for retained documents")
    rows = manifest(base, scope)
    archives = {key: locations(base, key) for key in LOCATIONS}
    return fixed_ledger(base / EARLIER, scope, rows, archives, HELD, provision, MAXIMUM,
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
