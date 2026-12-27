"""Four independently registered candidates. Keep the initial comparative plans and receipts sealed."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import fixed_ledger, validate_manifest
from scripts.capture_cn_comparative_documents import INVENTORY, ROOT, locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_gaps import ADDITIONS, CANDIDATES, LOCKS, PLAN, REGISTER, pin, require
from scripts.cn_public_reports import resolve
from scripts.report_cn_preceding_readings import fields
from scripts.report_cn_prior_readings import expanded, read_files


EXTRA = "title-supplement"
MAXIMUM = 12 * 2**20
LIMIT = 24 * 2**20


def prerequisite(base):
    require(all(not (locations(base, k)[0] / "refused.json").exists() for k in ("additional", "large")),
            "Earlier public request refused")
    register = {}
    for key in ("additional", "large"):
        root = locations(base, key)[0]
        path = root / "additional-receipts.json"
        require(path.is_file(), "Original collection has not completed")
        rows = json.loads(path.read_bytes())
        spec = json.loads((base / ROOT / (key + ".json")).read_bytes())
        require(rows.keys() == spec.keys() and pin(spec) == INVENTORY[key][2] and not rows.keys() & ADDITIONS.keys(),
                "Different prior register or overlapping supplemental path")
        register[key] = pin(rows)
    return register


def budget(rows, present):
    require(rows == ADDITIONS and present.keys() <= rows.keys(), "Different supplemental request")
    return LIMIT


def ledger(base, *, fetch=False):
    validate_manifest(ADDITIONS, PLAN)
    original = base / ROOT
    target = original / EXTRA
    directories = {"server": [], "previous": [d.parent for d in base.glob("cn-*/pdf")] + locations(base, "large")}
    require(not (target / "refused.json").exists(), "Review prior refusal")

    def read():
        prior = prerequisite(base)
        if fetch:
            require(shutil.disk_usage(base).free > 12 * 2**30 + LIMIT + 2**22, "Insufficient reserve")
            target.mkdir(exist_ok=True)
            require(all(resolve(path, directories["previous"]) is None for path in ADDITIONS),
                    "Supplemental paper already held")
        refs = fixed_ledger(target, "additional", ADDITIONS, directories, {}, budget, MAXIMUM, fetch=fetch)
        require(prerequisite(base) == prior and refs.keys() == ADDITIONS.keys(), "Changed original capture")
        return refs, prior

    if not fetch:
        return read()
    with _command_lock(original, "public") as obtained:
        require(obtained, "Another comparative acquisition is active")
        return read()


def report(base, *, fetch=False, cache=None, save=False):
    require(not fetch or (not cache and not save), "Freeze new receipts before reading")
    refs, prior = ledger(base, fetch=fetch)
    if cache is None:
        require(not save, "Specify the native reader cache")
        return dict(proof=pin(refs), prior=prior, files=len(refs), bytes=sum(r[2] for r in refs.values()), **LOCKS)
    packet = read_files("quantitative", cache, ADDITIONS, [base / ROOT / EXTRA], PLAN[2], fields, False, False)
    records = expanded(packet)
    require(packet["ledger"] == refs and records.keys() == ADDITIONS.keys() and
            all([r["period"], r["code"]] == ADDITIONS[p][:2] and r["source"] == refs[p][0]
                and r["complete"] == bool(r["physical"]) for p, r in records.items()),
            "Different receipt, subject or filing")
    packet.update(candidates=CANDIDATES, missing=REGISTER, previous=prior)
    key = pin(packet)
    if save:
        require(persist(base / ROOT / "readings", packet) == key, "Changed supplemental readings")
    return dict(proof=key, ledger=pin(refs), pages=sum(v["pages"] for v in records.values()),
                identities=Counter(v["status"] for v in records.values()),
                complete=sum(v["complete"] for v in records.values()), shared=sum(bool(v["physical"] and
                v["physical"]["common"]) for v in records.values()), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--cache", type=Path)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
