"""Freeze the complete C1 source register before the dated monthly comparison. No provider values are supplied."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts import cn_comparative_adjustments as adjustments
from scripts import cn_comparative_repetition as repeats
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, INVENTORY, ROOT, manifest
from scripts.cn_comparative_fields import (
    HELD_POSITIONS, HELD_SOURCES, amounts, cells, compile_set, counts, expanded, held, open_register, quarter,
)
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_comparative_segments import HOST, SCOPE, pieces, validate
from scripts.report_cn_dated_repairs import load, pin, require


def check_segments(whole, schedule, result, boundaries):
    """Rebuild the ordered proof of each segment directly from the independently saved full packet."""
    validate(whole, schedule)
    require(result["compared_to_full"] and result["reading"] == pin(whole) and whole["host"] == HOST
            and result["count"] == len(schedule) and result["source"] == pin(schedule)
            and not result["provider_values_used"] and not result["input_changes"], "Different reading control")
    history = []
    for first, subset in pieces(schedule, 0, len(schedule)):
        fields = {k: {p: whole[k][p] for p in subset if p in whole[k]} for k in ("records", "ledger", "secondary")}
        copy = dict(whole, **fields)
        copy.update(source=pin(subset), texts=pin({p: v["proof"] for p, v in fields["records"].items()}))
        history.append([first, len(subset), pin(copy)])
    require(result["segments"] == history and pin(history) == boundaries, "Changed segment content or boundary")
    raw = expanded(whole)
    positions = Counter()
    for r in raw.values():
        values = amounts(cells(r, include_layout=True))
        for label in ("current", "compared", "before", "conflicting"):
            positions[label] += int(bool(values[label]))
    require(result["pages"] == sum(v["pages"] for v in raw.values())
            and result["quarterly"] == Counter(quarter(v) for v in raw.values()) and result["positions"] == positions
            and result["errors"] == {p: v["errors"] for p, v in raw.items() if not v["complete"]},
            "Changed signed positions, quarterly control or reading errors")


def originals(base, reading, ledger, positions, segments, boundaries):
    require(all(DIGEST.fullmatch(k) for k in (reading, ledger, positions, segments, boundaries)),
            "Unverified digest in field inventory")
    root = base / ROOT
    original = open_register(root / "readings", reading)
    schedule = manifest(base, SCOPE)
    require(len(schedule) == INVENTORY[SCOPE][0] and pin(original["ledger"]) == ledger, "Different receipt archive")
    check_segments(original, schedule, load(root / "segments", segments), boundaries)
    earlier = held(base)
    sources = {**HELD_SOURCES, SCOPE: [reading, ledger]}
    keys = {**HELD_POSITIONS, SCOPE: positions}
    require(keys.keys() == sources.keys() == INVENTORY.keys(), "Incomplete collecting hosts")
    fields = compile_set(base, sources, keys)
    require(len(fields["records"]) == 12141, "Wrong number of C1 reports")
    fields.update(segments=segments, boundaries=boundaries, held=earlier["proof"])
    return fields


def controls(base, fields):
    earlier = adjustments.inspect(base, fields)
    annual = repeats.inspect(base, fields)
    require(earlier["fields"] == annual["fields"] == pin(fields)
            and earlier["examined"] == annual["examined"] == len(fields["records"]), "Missing secondary evidence")
    return dict(fields=fields, adjustments=earlier, repetition=annual)


def validated(base, keys):
    require(set(keys) == {"fields", "adjustments", "repetition"} and all(DIGEST.fullmatch(k) for k in keys.values()),
            "Unknown source register")
    group = {k: load(base / ROOT / k, v) for k, v in keys.items()}
    fields = group["fields"]
    require(fields["sources"].keys() == fields["positions"].keys() == INVENTORY.keys()
            and len(fields["records"]) == 12141 and all(not t["provider_values_used"] and not t["input_changes"]
                                                        for t in group.values()),
            "Incomplete source evidence")
    require(all(v["fields"] == keys["fields"] and v["examined"] == 12141
                for name, v in group.items() if name != "fields"), "Different dated adjustment population")
    return group


def report(base, reading, ledger, positions, segments, boundaries, *, save=False):
    fields = originals(base, reading, ledger, positions, segments, boundaries)
    packet = controls(base, fields)
    keys = {k: pin(v) for k, v in packet.items()}
    if save:
        for folder, contents in packet.items():
            require(persist(base / ROOT / folder, contents) == keys[folder], "Different frozen columns")
        require(validated(base, keys) == packet, "Unstable field register")
    return dict(proof=pin(keys), keys=keys, **counts(fields["records"]),
                supplemental=Counter(fields["supplemental"].values()),
                adjustment=adjustments.summarize(packet["adjustments"]),
                repetition=repeats.summarize(packet["repetition"]["records"]),
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    for name in ("reading", "ledger", "positions", "segments", "boundaries"):
        cli.add_argument("--" + name, required=True)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
