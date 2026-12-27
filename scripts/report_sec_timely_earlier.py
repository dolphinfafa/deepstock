"""Check the seven supplemental 8-K durations against pre-existing, earlier public statements only."""
from __future__ import annotations

import argparse
from collections import Counter
import json

from deepstock.data.store import DataStore, digest
from scripts.capture_sec_periodic_pairs import ARCHIVE_CHECKS, OUTPUT, SOURCE, pin
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_prior_metadata import LOCKS
from scripts.report_sec_spacing_earlier import examine
from scripts.report_sec_timely_layouts import IDS, KINDS, LABELS, LINES, PRIMARY, locked, measure, require


LAYOUTS = "e68b7b796fc57be38ea1bd016e79f41622a61d4bff769f28d307f408e1351ea1"


def candidate(row):
    a, b = row["readings"]
    require(row["form"] == "10-Q" and row["status"] == "paired" and row["i"] in LINES
            and set(a["group"]) == set(b["group"]) == set(KINDS)
            and all(a["group"][k]["row"] == b["group"][k]["row"] == n
                    for k, n in zip(KINDS, LINES[row["i"]], strict=True)), "Different comparative or label")
    return dict(form=row["form"], version=row["version"], visible=row["visible"], latest=a["end"], end=b["end"],
                values={k: v["amount"] for k, v in b["group"].items()})


def inspect(output, *, refresh=False):
    source = locked(output / "timely-layouts", LAYOUTS)
    require(source["source"] == LABELS and source["primary"] == PRIMARY and not source["periodic_inputs"]
            and not source["outcomes_examined"] and [r["i"] for r in source["records"]] == list(IDS)
            and (not refresh or measure(output) == source), "Different primary or dated attachment")
    calibration = SOURCE / "calibration.json"
    require(digest(calibration) == ARCHIVE_CHECKS[calibration.name], "Changed calendar")
    mode = json.loads(calibration.read_bytes())["mode"]
    store, files, records = DataStore(output), {}, []
    for row in source["records"]:
        if row["status"] != "paired":
            continue
        item = candidate(row)
        path = SOURCE / "submissions" / (str(row["cik"]) + ".json")
        data = json.loads(path.read_bytes())
        require(int(data["cik"]) == row["cik"], "Different issuer")
        details = examine(item, dict(row, single=True), data["rows"], mode, output, store, files)
        records.append(dict(i=row["i"], original=pin(row), registration=pin(item), cik=row["cik"],
                            archive=digest(path), accession=row["accession"], check=details))
    require([r["i"] for r in records] == list(LINES), "Different direct readings")
    return dict(records=records, files=files, source=LAYOUTS, policy=ARCHIVE_CHECKS[calibration.name],
                outcomes_examined=False, **LOCKS)


def report(output=OUTPUT, *, refresh=False, save=False):
    result = inspect(output, refresh=refresh)
    proof = preserve(output, "timely-earlier", result, save=save)
    return dict(proof=proof, events=len(result["records"]), files=len(result["files"]),
                counts=Counter(r["check"]["status"] for r in result["records"]),
                earlier=[r["i"] for r in result["records"] if r["check"]["status"] == "verified"],
                observations=pin([dict(i=r["i"], prior=r["check"]["status"], reasons=r["check"].get("reasons", []),
                                       form=r["check"]["form"], latest=r["check"]["latest"], earlier=r["check"]["end"],
                                       seed=pin(r["check"])) for r in result["records"]]),
                outcomes_examined=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
