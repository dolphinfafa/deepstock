"""Test direct-code statement captions or separately the restricted earlier name, never both in a given replay."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_comparative_variant import original
from scripts.cn_individual_replay import assess
from scripts.report_cn_caption_controls import AUDIT, DEFAULT, ROOT, inspect, load, require
from scripts.report_cn_income_months import checked_position, insert


CONTROL = "fc76c4de089266fc95cec11b039ec60eb2d65288b53a5a33cfc3e9ba3a69d16f"


def substitute(dataset, rows, *, earlier):
    papers, positions = dict(dataset[2]), dict(dataset[4])
    requested = "restricted_pair" if earlier else "pair"
    targets = {p for p, r in rows.items() if r[requested]}
    for p in sorted(targets):
        item = rows[p]
        require(item["result"] == "exact" and item["step_fen"] == item["scale"] == 1
                and bool(item["pair"]) != bool(item["restricted_pair"])
                and item["printed"] == item[requested] and item["period"].endswith("0930"),
                "Invalid earlier status or coarser statement")
        if earlier:
            require(item["reasons"] == ["issuer"] and item["status"] == "issuer"
                    and papers[p]["publisher"] == "earlier" and item["preparer"] and papers[p]["anchors"],
                    "Unexpected earlier position")
            papers[p], positions[p] = checked_position(papers[p], positions[p], item, item[requested])
        else:
            papers[p], positions[p] = insert(papers[p], positions[p], item)
    require(len(targets) == (18 if earlier else 40), "Wrong independent source count")
    return papers, positions, targets


def report(base, *, earlier=False, save=False):
    packet = load(base / ROOT / AUDIT, CONTROL)
    require(packet == inspect(base), "Unreproducible issuer or caption controls")
    initial = original(base)
    new = substitute(initial, packet["records"], earlier=earlier)
    scope = "caption_earlier" if earlier else "caption_direct"
    return assess(base, initial, CONTROL, scope, new, save=save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--earlier", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
