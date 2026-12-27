"""Compare every bounded reading to the later independent full-register replay. No document downloads."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import observation
from scripts.capture_cn_comparative_documents import DEFAULT, INVENTORY, ROOT, ledger, locations, manifest
from scripts.cn_comparative_fields import amounts, cells, quarter
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_preceding_readings import fields
from scripts.report_cn_prior_readings import expanded, read_files


SIZE = 256
SCOPE = "additional"
HOST = "quantitative"


def pieces(schedule, start, stop):
    keys = sorted(schedule)
    require(0 <= start < stop <= len(keys) and start % SIZE == 0
            and (stop % SIZE == 0 or stop == len(keys)), "Missing or partial segment")
    for first in range(start, stop, SIZE):
        yield first, {p: schedule[p] for p in keys[first:first + SIZE]}


def validate(packet, group):
    entries = packet["records"]
    require(packet["source"] == pin(group) and packet["host"] == HOST and packet["versions"] == VERSIONS
            and entries.keys() == group.keys() == packet["ledger"].keys() and packet["secondary"].keys() <= group.keys()
            and packet["texts"] == pin({p: v["proof"] for p, v in entries.items()})
            and packet["holdout_locked"] and not packet["strategy_input_approved"] and not packet["returns_examined"],
            "Different source, readers or coverage")
    for path, row in entries.items():
        source, _, size = packet["ledger"][path]
        require(DIGEST.fullmatch(source) and row["source"] == source and size > 0
                and [row["period"], row["code"]] == group[path][:2] and DIGEST.fullmatch(row["proof"])
                and bool(row["physical"]) == row["complete"], "Changed daily report or reader digest")


def partial(base, folder, cache, first, group):
    """Check availability and PDF identity before using the existing two-reader transcript cache."""
    target = folder / (str(first) + "-" + pin(group))
    stores = locations(base, SCOPE)
    receipts = {p: observation(*resolve(p, stores)) for p in group}
    require(all((cache / (r[0] + ".json.gz")).is_file() for r in receipts.values()), "Native transcript missing")
    data = read_files(HOST, cache, group, stores, pin(group), fields, False, False)
    validate(data, group)
    require(data["ledger"] == receipts, "Changed source PDF receipt")
    prior = list(target.glob("*.json.gz"))
    require(not list(target.glob("*.temp")) and (not prior or prior == [target / (pin(data) + ".json.gz")]),
            "Unexpected segment or partial write")
    return persist(target, data)


def frozen(folder, first, group):
    target = folder / (str(first) + "-" + pin(group))
    copies = sorted(target.glob("*.json.gz"))
    require(len(copies) == 1 and not list(target.glob("*.temp")), "Missing or duplicate segment")
    key = copies[0].name.removesuffix(".json.gz")
    require(DIGEST.fullmatch(key), "Unrecognized segment filename")
    packet = open_register(target, key)
    validate(packet, group)
    return key, packet


def identical(packet, parent):
    paths = packet["records"].keys()
    for name in ("records", "ledger", "secondary"):
        require(packet[name] == {p: parent[name][p] for p in paths if p in parent[name]},
                "Changed reading, secondary check or receipt")


def verify(folder, schedule, parent=None, *, stop=None):
    """Bind the ordered boundaries and proofs. Never infer an absent observed record by subtraction."""
    keys, tested, errors = [], set(), {}
    pages = 0
    quarterly, current = Counter(), Counter()
    if parent is not None:
        require(stop is None, "Cannot verify full replay against a subset")
        validate(parent, schedule)
    for first, subset in pieces(schedule, 0, stop if stop is not None else len(schedule)):
        key, data = frozen(folder, first, subset)
        require(not tested.intersection(subset), "Overlapping segments")
        tested.update(subset)
        keys.append([first, len(subset), key])
        if parent is not None:
            identical(data, parent)
        for path, row in expanded(data).items():
            if not row["complete"]:
                errors[path] = row["errors"]
            pages += row["pages"]
            quarterly[quarter(row)] += 1
            result = amounts(cells(row, include_layout=True))
            for field in ("current", "compared", "before", "conflicting"):
                current[field] += int(bool(result[field]))
    require(tested == set(sorted(schedule)[:stop]) and sum(quarterly.values()) == len(tested), "Lost segment")
    return dict(segments=keys, errors=errors, count=len(tested), pages=pages, quarterly=quarterly, positions=current,
                compared_to_full=parent is not None, source=pin(schedule), provider_values_used=False, **LOCKS)


def report(base, folder, archive, *, save=False):
    group = manifest(base, SCOPE)
    require(DIGEST.fullmatch(archive) and pin(group) == INVENTORY[SCOPE][2], "Unknown full reading")
    parent = open_register(base / ROOT / "readings", archive)
    require(ledger(base, SCOPE) == parent["ledger"], "Changed original ledgers")
    result = verify(folder, group, parent)
    result["reading"] = archive
    proof = pin(result)
    if save:
        require(persist(base / ROOT / "segments", result) == proof, "Different segment comparison")
    return dict(proof=proof, boundaries=pin(result["segments"]), segments=len(result["segments"]),
                count=result["count"], pages=result["pages"], incomplete=len(result["errors"]),
                quarters=result["quarterly"], positions=result["positions"], compared_to_full=True,
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--archive", required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
