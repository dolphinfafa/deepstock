"""Replay one complete earlier-identity diagnostic on unchanged C1 dates and amounts."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_gaps import load, pin, require
from scripts.cn_comparative_issuer import AREA, FIELDS, RETAINED
from scripts.cn_comparative_variant import comparison, original
from scripts.cn_release_stream import DIGEST
from scripts.prepare_cn_issuer_covers import SELECTION
from scripts.report_cn_issuer_sources import RESULTS, report as review
from scripts.report_cn_retained_identity import support


def variation(papers, names, *, paired=False):
    require(names["selection"] == SELECTION and names["previous"] == RETAINED and names["fields"] == FIELDS
            and names["provider_values_used"] is False and names["input_changes"] == 0
            and names["holdout_locked"] is True and names["strategy_input_approved"] is False,
            "Wrong identity-only source")
    links = names["subjects"]
    active = {p for p, r in links.items() if r["supports"]}
    strict = set(names["paired_covers"])
    require(strict <= active and len(strict) == len(names["paired_covers"])
            and len(active) == names["supported"] == names["complete_covers"]
            and all(links[p]["evidence"]["source"] == "both" for p in strict)
            and all(not links[p]["evidence"]["missing"] for p in active)
            and support(papers, links) == names["signed"]
            and support(papers, {p: links[p] for p in strict}) == names["paired_signed"],
            "Incomplete earlier reading or inconsistent same-period control")
    targets = strict if paired else active
    work = dict(papers)
    for path in sorted(targets):
        link = links[path]
        require(link["aliases"] == 1 and link["result"] == "supported" and not link["absent"]
                and not link["special"] and link["title"] == "unmarked" and not link["choices"]["warnings"]
                and not link["evidence"]["conflicts"] and not link["evidence"]["warnings"]
                and path not in link["supports"], "Unresolved issuer history")
        work[path] = dict(papers[path], publisher="earlier", anchors=link["supports"])
    return work, targets


def report(base, source, *, paired=False, save=False):
    require(DIGEST.fullmatch(source), "Missing frozen source")
    names = load(base / AREA / RESULTS, source)
    require(review(base, names["keys"]["additional"], names["ledgers"]["additional"])["proof"] == source,
            "Earlier issuer history differs")
    dataset = original(base)
    work, targets = variation(dataset[2], names, paired=paired)
    variant = "paired_issuer" if paired else "extended_issuer"
    return comparison(base, dataset, source, variant, work, dataset[4], targets, save=save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--source", required=True)
    cli.add_argument("--paired", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
