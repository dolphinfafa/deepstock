"""Read the first ten pages of fixed dated issuer documents on the host holding the original PDFs."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import fixed_ledger
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_issuer import AREA
from scripts.prepare_cn_issuer_covers import inventory, roots
from scripts.report_cn_advanced_covers import read_rows


MANIFESTS = {
    "shared": [145, 193164, "bcb5105779735baafb4f7ee535b0b2d288f2388645ee73dd8d590ee575a88974"],
    "server": [25, 46778, "8b5803ad3800379809c55b71ae57e11184d121a4b517413e8b71b13f95a35f40"],
    "previous": [201, 398240, "fc521f009e597157a126db2ff7307416d6e9bbc3016bf178967d398bc76a06c8"],
    "additional": [1729, 1985274, "bfb0aa7bfbbe260fddbf5fcf9189e0727f11aee378534a3b9dba325520cbf289"],
}
HELD = {
    "server": "284bb37d5de7a1bdcd7aa7e3f814e2d0fd8798b6df0aeb0e9ac7696e2327f642",
    "previous": "2940bcc592d37c64f167725a7e77dbe6efc2e9a158177f65049c22d839880817",
}
LIMIT = 32 * 2**20
BUDGET = 3072 * 2**20
GROUPS = ("server", "previous", "additional")


def manifest(base, group):
    require(group in GROUPS, "A new reading cannot include an earlier shared cover")
    rows = json.loads((base / AREA / (group + ".json")).read_bytes())
    require(inventory(rows) == MANIFESTS[group], "Unregistered public path list")
    return rows


def allowance(rows, existing):
    require(inventory(rows) == MANIFESTS["additional"] and existing.keys() <= rows.keys(), "Unregistered archive")
    return BUDGET


def ledger(base, group, *, fetch=False, progress=False):
    require(not fetch or group == "additional", "Refuse a new request for a retained original")
    rows = manifest(base, group)
    stores = {k: roots(base, k) for k in GROUPS}
    top = base / AREA
    if not fetch:
        return fixed_ledger(top, group, rows, stores, HELD, allowance, LIMIT, progress=progress)
    with _command_lock(top, "public") as acquired:
        require(acquired and not (top / "refused.json").exists(), "Check active acquisition or previous refusal")
        require(shutil.disk_usage(base).free > 28 * 2**30 + BUDGET, "Insufficient collecting space")
        names = {Path(p).name.lower() for p in rows}
        for d in (set(base.glob("cn-*/pdf")) | {r / "pdf" for r in stores["previous"]}) - {top / "pdf"}:
            require(not any(f.name.lower() in names for f in d.glob("*.pdf")), "Earlier public archive overlap")
        return fixed_ledger(top, group, rows, stores, HELD, allowance, LIMIT, fetch=True, progress=progress)


def report(base, group, *, fetch=False, read=False, save=False, progress=False):
    require(not save or read, "Specify --read when saving new readings")
    receipts = ledger(base, group, fetch=fetch, progress=progress)
    stats = dict(group=group, files=len(receipts), bytes=sum(r[2] for r in receipts.values()), receipts=pin(receipts),
                 provider_values_used=False, **LOCKS)
    if not read:
        return dict(proof=pin(receipts), **stats)
    obj = read_rows(group, manifest(base, group), receipts, roots(base, group), MANIFESTS[group][2],
                    progress=progress)
    obj.update(group=group, provider_values_used=False, **LOCKS)
    key = pin(obj)
    dest = base / AREA / "readings"
    if save:
        require(persist(dest, obj) == key and load(dest, key) == obj, "Different cover reading")
    entries = list(obj["records"].values())
    return dict(proof=key, status=Counter(r["status"] for r in entries), forms=Counter(r["form"] for r in entries),
                pages=sum(r["pages"][0] for r in entries), explicit=sum(r["printed"] and r["complete"] for r in entries),
                **stats)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=GROUPS)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--read", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
