"""Follow up only the unmatched identity subjects with an earlier full report on the original list."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_directory import FOLDER, selection
from scripts.cn_public_reports import collect
from scripts.report_cn_component_geometry import INTERIM, packet
from scripts.report_cn_contemporary_identity import COVERS, GEOMETRY, RECEIPTS, anchors, compute
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_revised_amounts import reviewed
from scripts.report_cn_statement_evidence import require

COVER_FILE = "36658513f4b4241a73d07f14c710c260252b94f45aec5e7c0f34286abce9370e"
FIRST = "d4362d9218c9c72260f262ec449c28dadd7d0662692ef90d103ec6286fc7e7a3"
PATHS = "0c10436bc9ef0d538a61bf9b632dae20a1c330be8d1463783bf2803a1271fced"
ADDITIONAL = "9986c692931cbe2dd7f342c7af9a63d1db00571ad34ab85913a5c5f49634771b"


def retained(base, key):
    raw = (base / FOLDER / "checked" / (key + ".json.gz")).read_bytes()
    data = json.loads(gzip.decompress(raw))
    require(pin(data) == key and data["original"] == GEOMETRY and data["covers"] == COVERS
            and not data["strategy_input_approved"] and data["holdout_locked"] and not data["outcomes_examined"],
            "Different contemporary identity evidence")
    return data


def options(first, prior):
    unmatched = {path: r for path, r in first.items() if r["source"] == "none" and r["missing"]}
    options = sorted({item for row in unmatched.values() for item in row["missing"]})
    require(len(unmatched) == 10 and len(options) == 13 and pin(options) == PATHS
            and not set(options) & set(prior), "Different outstanding full reports")
    return options


def report(base, *, save=False):
    original = retained(base, FIRST)
    choices, files, selected, stores = selection(base)
    identity = reviewed(base)["identities"]
    evidence = packet(base, "component-geometry", GEOMETRY, "interim", INTERIM)
    require(collect(list(selected), base / FOLDER, stores, "anchors") == original["inventory"] == RECEIPTS,
            "Changed first anchor set")
    paths = options(original["subjects"], selected)
    batch = {p: files[p] for p in paths}
    require(all(r["role"] == "full" for r in batch.values()) and sum(r["kb"] for r in batch.values()) == 36256
            and collect(paths, base / FOLDER, stores, "additional") == ADDITIONAL, "Changed supplemental inventory")
    result = anchors(base, batch, stores)
    proof = {**original["reports"], **result}
    saved = base / FOLDER / "covers" / (COVER_FILE + ".json.gz")
    data = json.loads(gzip.decompress(saved.read_bytes()))
    require(pin(data) == COVER_FILE and pin(data["readings"]) == COVERS and data["holdout_locked"]
            and not data["outcomes_examined"] and not data["strategy_input_approved"], "Changed original covers")
    summary = compute(base, evidence, identity, data["readings"], choices, proof, save, pin([RECEIPTS, ADDITIONAL]),
                      previous=original["results"])
    return dict(summary, first=FIRST, extra=Counter(v["verdict"] for v in result.values()),
                extra_complete=sum(v["anchor"] for v in result.values()))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
