"""Measure the incremental, physical statement-only alternative on every originally registered C1 history."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_comparative_documents import DEFAULT, ROOT
from scripts.cn_comparative_fields import amounts, clean
from scripts.cn_comparative_gaps import load, pin, require
from scripts.cn_comparative_variant import comparison, original
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_income_controls import REGISTRY, inspect


CONTROL = "f75d59dae74bccae7209f68a645a52f53e833780783d2e3dc1af5b5e59b9cde7"


def insert(paper, cells, item):
    require(item["status"] == "clear" and not item["reasons"] and paper["publisher"] == "direct",
            "Direct identity and a previously clear reading required")
    return checked_position(paper, cells, item, item["pair"])


def checked_position(paper, cells, item, pair):
    """Use the same original position checks for a separately verified earlier-name sensitivity."""
    current, previous = pair
    page, period = item["page"], item["period"]
    require(item["original"] == paper["source_record"]
            and period == paper["period"] and DIGEST.fullmatch(current)
            and ((period.endswith("1231") and previous is None) or
                 (not period.endswith("1231") and previous and DIGEST.fullmatch(previous)))
            and item["quarter"] in ("equal", "no_quarters", "interim") and not item["competing"]
            and 0 < page <= paper["pages"] and not cells and paper["combined"] == amounts(cells)
            and not paper["scope_blocked"] and not paper["signed_blocked"] and paper["complete"]
            and paper["publisher"] in ("direct", "earlier") and paper["label"] == "unmarked"
            and set(paper["warnings"]) == {"no_shared_column"}
            and not set(paper["native_warnings"]) - {"no_shared_column"}, "Ineligible statement change")
    augmented = [["income", page, "consolidated", current, previous, None]]
    result = dict(paper, combined=amounts(augmented), locations=[augmented[0][:3]], warnings=[])
    require(not clean(paper, "signed") and clean(result, "signed") and not clean(result, "native")
            and result["combined"]["compared"] == previous, "Native or signed positions changed")
    return result, augmented


def report(base, *, save=False):
    packet = load(base / ROOT / REGISTRY, CONTROL)
    require(inspect(base, packet["positions"]) == packet, "Changed statement-only sources")
    dataset = original(base)
    papers, shared = dict(dataset[2]), dict(dataset[4])
    targets = set()
    for path, rec in packet["records"].items():
        if rec["pair"]:
            papers[path], shared[path] = insert(papers[path], shared[path], rec)
            targets.add(path)
    return comparison(base, dataset, CONTROL, "income_positions", papers, shared, targets, save=save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
