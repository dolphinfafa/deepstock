"""Compare the registered quarterly exhibit positions with the frozen public filings retrospectively."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from scripts.capture_sec_periodic_pairs import OUTPUT, frozen, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_exhibit_alignment import ALIGNMENT, fixed
from scripts.report_sec_incomplete_alignment import SAFETY
from scripts.report_sec_primary_windows import PROOF as WINDOWS, locked
from scripts.report_sec_spacing_alignment import contrast
from scripts.report_sec_timely_earlier import KINDS, LAYOUTS, LINES, candidate, inspect, require


EARLY = "5cdb0024c2e76812ad2ac2c0a87d4f093989ee255112ddd329edbe19398def34"


def view(row, earlier):
    source = candidate(row)
    term = earlier["check"]
    require(earlier["i"] == row["i"] and earlier["accession"] == row["accession"]
            and earlier["cik"] == row["cik"] and earlier["original"] == pin(row)
            and earlier["registration"] == pin(source) and source["visible"]
            and all(term[k] == v for k, v in source.items() if k != "values")
            and source["end"] < source["latest"] < row["acceptance"][:10], "Different earlier event or scope")
    cells = {}
    for name, reading in zip(("main", "prior"), row["readings"], strict=True):
        cells[name] = [dict(kind=k, amount=reading["group"][k]["amount"], end=reading["end"],
                            version=source["version"], form=source["form"]) for k in KINDS]
    # These positions were unavailable to the original strict reader. Never promote that indicator.
    return dict(**cells, paired=True, end=source["latest"], strict=False)


def compare(output):
    initial = locked(output / "timely-earlier", EARLY)
    data = locked(output / "timely-layouts", LAYOUTS)
    require(not initial["current_periodic_inputs"] and not data["periodic_inputs"]
            and initial == inspect(output) and [r["i"] for r in initial["records"]] == list(LINES),
            "Changed earlier-only results")
    rows = [r for r in data["records"] if r["status"] == "paired"]
    _, opening, statements = fixed(output)
    old = locked(output / "exhibit-alignment", ALIGNMENT)
    timing = locked(output / "primary-windows", WINDOWS)
    pairs = list(frozen())
    results = []
    for row, prior in zip(rows, initial["records"], strict=True):
        i = row["i"]
        doc, match, eps = opening[i], pairs[i], statements["events"][i]
        former, window = old["records"][i], timing["records"][i]
        cells = view(row, prior)
        require(i == doc["index"] == match["index"] == eps["index"] == window["i"] == former["index"]
                and row["accession"] == doc["accession"] == window["accession"]
                and row["cik"] == int(doc["cik"]) == int(former["cik"]) == int(window["cik"])
                and datetime.fromisoformat(row["acceptance"]) == datetime.fromisoformat(doc["accepted"])
                and former["four"] == window["joint"] and not window["joint"], "Wrong issuer or filing")
        check = contrast(cells, dict(prior["check"], strict=False), doc, match, eps, former, window)
        results.append(dict(i=i, cik=row["cik"], accession=row["accession"], cells=pin(cells),
                            removed=row["evidence"]["removed"], **check))
    return dict(records=results, sources=[LAYOUTS, EARLY, ALIGNMENT, WINDOWS], **SAFETY)


def report(output=OUTPUT, *, save=False):
    packet = compare(output)
    proof = preserve(output, "timely-alignment", packet, save=save)
    rows = packet["records"]
    return dict(proof=proof, events=len(rows), results=Counter(r["status"] for r in rows),
                joint=[r["i"] for r in rows if r["earlier"] == "verified" and r["status"] == "matched"],
                pairs=[[r["i"], r["earlier"], r["status"], r["same_file"], r["prior_coverage"], r["removed"]]
                       for r in rows],
                values=Counter(v for r in rows for t in r["values"].values() for v in t.values()),
                differences=[[r["i"], role, k, v] for r in rows for role, t in r["values"].items()
                             for k, v in t.items() if v != "same"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
