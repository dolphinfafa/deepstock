"""Compare unchanged C1 positions under the printed-name restriction and under its strict earlier-name subset."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_comparative_variant import original
from scripts.cn_individual_replay import assess
from scripts.report_cn_printed_controls import AUDIT, DEFAULT, ROOT, SPECIAL, inspect, load, pin, require


CONTROL = "29de7601203c5504600162352c4fc37e01bd0ccf06ab239b29aabfe79cafcada"


def update(row, decision, *, wide):
    require(decision["eligible"] and decision["name"] and decision["reading"] == "corroborated"
            and not decision["legacy"] and not decision["reasons"] and (wide or not decision["different_earlier"])
            and decision["source"] == pin(row) and row["label"] == "unmarked" and row["complete"]
            and row["code"] not in SPECIAL and row["publisher"] == "uncertain_name"
            and not row["legal"] and not row["anchors"], "Different issuer, earlier name or unresolved conflict")
    return dict(row, publisher="direct", legal=decision["name"])


def substitution(dataset, packet, *, wide=False):
    findings = packet["records"]
    changed = {p for p, v in findings.items() if v["eligible"] and (wide or not v["different_earlier"])}
    require(len(changed) == (134 if wide else 97), "Unexpected printed issuer subset")
    revised = dict(dataset[2])
    for p in sorted(changed):
        revised[p] = update(revised[p], findings[p], wide=wide)
    return revised, dataset[4], changed


def report(base, *, wide=False, save=False):
    packet = load(base / ROOT / AUDIT, CONTROL)
    require(inspect(base) == packet, "Printed name proof differs")
    dataset = original(base)
    trial = substitution(dataset, packet, wide=wide)
    return assess(base, dataset, CONTROL, "printed_issuer" if wide else "stable_issuer", trial, save=save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--wide", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
