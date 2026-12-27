"""Check three separately registered EPS caption readings against original timed publication pages."""
from __future__ import annotations

import argparse
import json

from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_cutoff_margins import RESULT, packet
from scripts.report_sec_filing_day import PROOF as MARGINS, evidence
from scripts.report_sec_incomplete_alignment import COMPARISON, OUTPUT, PROOF, SAFETY
from scripts.report_sec_markup_publication import observation, totals
from scripts.report_sec_primary_windows import locked
from scripts.report_sec_release_window import DOCS, observations, pin, require, verified


PUBLIC = "17f17fdfb0a6a8a37d6d4b17ddabe3fa621dfc01c6bc8867bac2c4548287a91e"
FILE = "us-incomplete-publication-20261227.csv"
REVIEW = "21dac1176b27bc666485478d9099453530dab9da7d3d4281c318999d82c07b6e"


def measure(output, items):
    before = locked(output / "exhibit-incomplete", PROOF)
    checks = locked(output / "incomplete-alignment", COMPARISON)
    events = {r["i"]: r for r in before["records"]}
    public, _ = observations()
    margins = packet()
    later = evidence(output)
    require(pin(margins) == RESULT and pin(later) == MARGINS and pin(items) == pin(verified(DOCS / FILE, PUBLIC)),
            "Changed original calendar or public readings")
    rows = [observation(row, events[r["i"]], r, public[r["i"]], margins["records"][r["i"]], later["records"][r["i"]])
            for row, r in zip(items, checks["records"], strict=True)]
    require(len(rows) == len({(r["i"], r["form"]) for r in rows}) == 3
            and len({r["clock_source"] for r in items}) == 3
            and sum(r["verified"] for r in rows) == 2, "Different event coverage")
    return dict(records=rows, sources=[PROOF, COMPARISON, RESULT, MARGINS, PUBLIC], **SAFETY)


def report(output=OUTPUT, *, save=False):
    result = measure(output, verified(DOCS / FILE, PUBLIC))
    require(pin(result) == REVIEW, "Changed signed pages or original window")
    return dict(proof=preserve(output, "incomplete-publication", result, save=save),
                **totals(result["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
