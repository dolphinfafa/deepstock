"""Complete the earlier historical directory only for names without a printed code or earlier support."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import json
from pathlib import Path

from deepstock.data.store import write_json
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import (
    A_ADDITIONAL, A_EXISTING, A_REUSE, ANCHORS, PAPERS, check_inputs,
)
from scripts.cn_contemporary_directory import earlier, start
from scripts.cn_issuer_directory import metadata
from scripts.cn_prior_directory import CATEGORIES, FOLDER, directories, intervals, queue, window
from scripts.cn_prior_sample import open_register
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_allocations import MATCHES
from scripts.report_cn_prior_annual_inventory import inventory
from scripts.report_cn_prior_inventory import DIRECTORY, retained
from scripts.report_cn_statement_evidence import require

SUBJECTS = "d752de645b36331d212318e03d7dffbb4f06056b9f42e609f4d501bd3251640c"
WINDOWS = "75a0acfe4ac51b9cedc1827d45f789a1a3434018af25801f20504795c46791b9"
RESPONSES = "8705297dac38e7ec56d1f37c573faa08f2607b5a2e3928d5105f4a45db1bf663"
ADDITIONS = "a3f2d4476a6eef0b7d3fa7fac3db34ff3577c4d1fc3b8c9ab30542f2ece33ca1"
CHOICES = "982efcfaf3f4678e6164b57fc6072ae751751ffa073ebadcc68dc34e1745c8ec"
PAPERS_SHA = "7bb4586a13fcecc4329edafad1433ea412d64d6d2baa0216a73b648557bf58ee"
ORIGINALS = "7fefbf8c468aaa74e06dd8ff8303f78badb0fa65a834bee93c2cda8205bb7a2c"


def uncovered(people, previous):
    stamps, organizations = defaultdict(list), {}
    for r in people.values():
        code = r["code"]
        stamps[code].append(start(r["day"]))
        require(organizations.setdefault(code, r["org"]) == r["org"], "Different historical organization")
    ranges = {}
    for code in sorted(stamps):
        left = min(stamps[code])
        right = (date.fromisoformat(previous[code][0]) - timedelta(days=1)).strftime("%Y%m%d")
        if left <= right:
            ranges[code] = [organizations[code], left, right]
    return ranges


def directories_before(base, people):
    original, _ = directories(base)
    require(pin(original) == DIRECTORY, "Changed issuer directory")
    ranges = uncovered(people, intervals(queue(base))[0])
    require(len(ranges) == 108 and pin(ranges) == WINDOWS, "Different lookback")
    earlier_rows, hashes = {}, {}
    for c, (org, first, last) in sorted(ranges.items()):
        records, proofs = window(base / FOLDER / "previous", c, org, first, last, CATEGORIES)
        require(all(r[0] == c and str(r[5]) == org for r in records), "Changed earlier issuer")
        hashes.update(proofs)
        earlier_rows[c] = records
    require(pin(hashes) == RESPONSES and pin(earlier_rows) == ADDITIONS, "Invalid historical identity responses")
    return {c: [e for e in earlier_rows.get(c, []) + rows if not metadata(e[:4])] for c, rows in original.items()}


def candidate_set(subjects, reports):
    choices, unique = {}, {}
    for path, subject in sorted(subjects.items()):
        result = earlier(dict(subject, organization=subject["org"]), reports[subject["code"]])
        choices[path] = result
        for r in result["chosen"]:
            require(r["period"] < subject["period"] and r["day"] < subject["day"]
                    and unique.setdefault(r["path"], r) == r, "Ambiguous source or period")
    return choices, unique


def fixed_set(base):
    original = open_register(base / PAPERS / "linked", MATCHES)
    subjects = {k: v for k, v in original["identity"].items() if v["status"] == "name_only"}
    require(len(subjects) == 226 and pin(subjects) == SUBJECTS, "Different earlier-name review set")
    choices, unique = candidate_set(subjects, directories_before(base, subjects))
    require(pin(choices) == CHOICES and pin(unique) == PAPERS_SHA, "Different earlier publications")
    annual = inventory(base)[2]
    existing = {}
    for path in unique:
        found = resolve(path, retained(base))
        if found:
            existing[path] = found[1]
    require(pin(existing) == ORIGINALS, "Changed earlier server originals")
    stored = set(original["identity"]) | set(annual)
    by_source = {A_EXISTING: {}, A_ADDITIONAL: {}, A_REUSE: {}}
    for p, row in unique.items():
        if p in existing:
            part = A_EXISTING
        elif p in stored:
            part = A_REUSE
        elif row["role"] == "summary":
            part = A_ADDITIONAL
        else:
            continue
        by_source[part][p] = [row["period"], row["code"], row["kb"]]
    for version, files in by_source.items():
        check_inputs(files, version)
    return original, choices, unique, by_source


def report(base, save=False):
    _, choices, unique, groups = fixed_set(base)
    if save:
        for key, subset in groups.items():
            path = base / ANCHORS / "manifests" / (key + ".json")
            if not path.exists():
                write_json(path, subset)
            require(pin(json.loads(path.read_bytes())) == key, "Different earlier reports")
    return dict(subjects=len(choices), total=len(unique), existing=len(groups[A_EXISTING]),
                reuse=len(groups[A_REUSE]), new=len(groups[A_ADDITIONAL]),
                kb=sum(v[2] for v in groups[A_ADDITIONAL].values()),
                roles=Counter(row["role"] for row in unique.values()), choices=CHOICES, directory=RESPONSES,
                holdout_locked=True, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
