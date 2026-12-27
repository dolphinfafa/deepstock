"""Verify the fixed public company-report manifests. Use the original collecting hosts only."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import FOLDER, PRIOR, SERVER, fixed_ledger, validate_manifest
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_comparative_cover import FOLDER as REVIEWED
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_covers import NAMES
from scripts.capture_cn_preceding_documents import EARLIER, PREVIOUS
from scripts.cn_public_reports import pin
from scripts.report_cn_statement_evidence import require

ROOT = "cn-comparative-periods-20261227"
INVENTORY = {
    "server": [524, 858174, "e5ea2bac2c03be106054aacccec008d3e370cb5b9f805f81deade3c57dc93d09"],
    "previous": [583, 1006295, "7f64346ab4fac46c8eb432d4fc4133294cff2f97d22a420a32e18acd2c5c6fc8"],
    "additional": [11032, 17991988, "b23b9364c47a2834cc5c2ca791ea2d4f09032ae9552a0874dd864ea483599122"],
    "large": [2, 110386, "209d1d138a7433e74bbcf340ebd2f041820ef32722dad8e9cf8d5afd90260aaf"],
}
HELD = {
    "server": "b918713350a924c9bdccade04fbdddcf831b27b3ed8897f37278ce17fe9c9ed1",
    "previous": "066af8e6dce858d08de2ec83614e6645dd9fc848f1a0ce55740bc44140c782b1",
}
DATES = "fe42b3b83ea36f4c7968d82b40cb42240f65a519e5f267e520bbf8da3b2c89df"
LARGE = {
    "finalpage/2014-08-22/1200149269.PDF": ["20140630", "601117", 53559],
    "finalpage/2019-03-30/1205969594.PDF": ["20181231", "601860", 56827],
}
LOCATIONS = {
    "server": (*SERVER, PREVIOUS, "cn-former-reports-20261226", "cn-earlier-reports-20261227",
               "cn-halt-evidence-20261226", "cn-halt-special-20261226", "cn-turnover-evidence-20261227"),
    "previous": (*PRIOR, FOLDER, EARLIER, COVERS, NAMES, REVIEWED),
    "additional": (ROOT,),
    "large": (ROOT + "/large",),
}
BUDGET = {"additional": 26 * 2**30, "large": 144 * 2**20}
CEILING = {"additional": 40 * 2**20, "large": 72 * 2**20}


def check(schedule, scope):
    require(scope in INVENTORY, "Unregistered public collection")
    if scope == "large":
        require(schedule == LARGE and len(schedule) == 2 and pin(schedule) == INVENTORY[scope][2]
                and sum(v[2] for v in schedule.values()) == INVENTORY[scope][1], "Changed large documents")
    else:
        validate_manifest(schedule, INVENTORY[scope])
        require(not schedule.keys() & LARGE.keys(), "Large document in standard requests")


def manifest(base, scope):
    require(scope in INVENTORY, "Unknown scope")
    schedule = json.loads((base / ROOT / (scope + ".json")).read_bytes())
    check(schedule, scope)
    return schedule


def locations(base, scope):
    return [base / name for name in LOCATIONS[scope]]


def verify_spare(base, scope, rows):
    """Keep at least the initial complete budget and a reserve for native text before the first transfer."""
    root = locations(base, scope)[0]
    require(scope in BUDGET and all(not (locations(base, k)[0] / "refused.json").exists() for k in BUDGET),
            "Check the HTTP refusal before further public requests")
    require(shutil.disk_usage(base).free >= sum(BUDGET.values()) + 28 * 2**30, "Insufficient collection capacity")
    others = [d.parent for d in base.glob("cn-*/pdf") if d.parent != root]
    filenames = {p.split("/")[-1].lower() for p in rows}
    for d in others:
        require(not any(p.name.lower() in filenames for p in (d / "pdf").glob("*.pdf")), "Prior archive overlap")


def ledger(base, scope, *, fetch=False, progress=False):
    require(not fetch or scope in BUDGET, "No online requests on retained scopes")
    rows = manifest(base, scope)
    roots = {k: locations(base, k) for k in INVENTORY}
    root = roots[scope][0]
    mode = scope if scope in HELD else "additional"

    def allowance(schedule, present):
        check(schedule, scope)
        return BUDGET[scope]

    def verify():
        return fixed_ledger(root, mode, rows, roots, HELD, allowance, CEILING.get(scope, 0),
                            fetch=fetch, progress=progress)

    if not fetch:
        return verify()
    with _command_lock(base / ROOT, "public") as acquired:
        require(acquired, "Concurrent CNINFO request")
        verify_spare(base, scope, rows)
        return verify()


def report(base, scope, *, fetch=False, progress=False):
    data = ledger(base, scope, fetch=fetch, progress=progress)
    return dict(scope=scope, manifest=INVENTORY[scope][-1], proof=pin(data), files=len(data),
                bytes=sum(r[2] for r in data.values()), holdout_locked=True, outcomes_examined=False,
                strategy_input_approved=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(INVENTORY))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
