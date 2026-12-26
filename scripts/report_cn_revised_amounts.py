"""Strict signed-token check after structural exclusions. Retain the baseline for all groups."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import collect
from scripts.report_cn_component_catalog import CASES, DOCUMENTS, INVENTORY, plan, roots
from scripts.report_cn_component_coverage import observation
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_layout_review import RAW, evidence, match, names_index
from scripts.report_cn_native_amounts import LAYOUT, reading, rebuild, unique_release
from scripts.report_cn_statement_evidence import require

REVIEW = "232affa24c2d6c27ca3d16d9109f4cc29a85b57b7dcbab2f294532f5d5704232"


def reviewed(base):
    raw = gzip.decompress((base / DOCUMENTS / "identity" / (REVIEW + ".json.gz")).read_bytes())
    data = json.loads(raw)
    require(pin(data) == REVIEW and data["source"] == LAYOUT and data["raw"] == RAW,
            "Different source review")
    return data


def read_terms(rows, paths, identities):
    specs = {}
    for row in rows:
        for part in row["parts"].values():
            path = unique_release(part, row["cut"])
            issuer = exchange_symbol(row["c"], part["stamp"])[:6]
            fields = (issuer, part["period"], part["token"])
            identity = identities[path]
            require(identity["code"] == paths[path][0] == issuer and identity["day"] == part["stamp"] and
                    identity["period"] == part["period"] and specs.setdefault(path, fields) == fields,
                    "Cross-issuer or inconsistent term")
    return specs


def classify(sources, arithmetic):
    """Nested levels, from directly printed to links that only appear later."""
    tags = {r["link"] for r in sources.values()}
    require(sources.keys() == {"current", "interim", "annual"}, "Three separate sources required")
    if not arithmetic:
        return "arithmetic"
    if not all(r["shared"] for r in sources.values()):
        return "insufficient_common_pages"
    if tags <= {"direct"}:
        return "direct"
    if tags <= {"direct", "earlier"}:
        return "prior"
    if tags <= {"direct", "earlier", "same_day"}:
        return "same_day"
    if tags <= {"direct", "earlier", "same_day", "subsequent"}:
        return "subsequent"
    return "unresolved"


def audit(row, original, checks, amounts, identities, index):
    baseline = rebuild(row, checks, amounts)
    require(row["signed"] == original["signed"] and row["cohort"] == original["cohort"], "Different target")
    sources = {}
    for role, part in row["parts"].items():
        path = unique_release(part, row["cut"])
        level, peer = match(path, row["cut"], identities, index)
        sources[role] = dict(path=path, grade=part["evidence"], link=level, corroboration=peer,
                             shared=len(checks[path]["corroborated"]) >= 2)
    layer = classify(sources, baseline["arithmetic"])
    return dict(**baseline, previous=original["complete"], detail=sources, layer=layer,
                columns=all(r["grade"] in {"two_columns", "verified_register"} for r in sources.values()))


def profile(group):
    selected = [x for x in group if x["layer"] in ("direct", "prior")]
    return dict(months=len(group), previous=sum(x["previous"] for x in group),
                arithmetic=sum(x["arithmetic"] for x in group), levels=Counter(x["layer"] for x in group),
                direct_or_prior=len(selected), issuers=len({x["code"] for x in selected}),
                all_columns=sum(x["columns"] for x in selected),
                added_levels=Counter(x["layer"] for x in group if not x["previous"]))


def report(base, *, progress=False, save=False):
    primary, raw = evidence(base)
    other = reviewed(base)
    _, rows, by_key, paths = plan(base)
    require(collect(list(paths), base / DOCUMENTS, roots(base), "components") == INVENTORY, "Changed issuer documents")
    rebuilt = [observation(r, by_key, other["documents"]) for r in rows]
    require(rebuilt == other["reviewed"], "Changed eligibility or release")
    complete = [r for r in rebuilt if r["complete"]]
    previous = {(x["c"], x["cut"]): x for x in primary["observations"]}
    identities = other["identities"]
    specs = read_terms(complete, paths, identities)
    index = names_index(identities)
    checks, amounts = reading(base, specs, other["documents"], progress=progress)
    overlap = set(checks) & raw["files"].keys()
    keys = ["digest", "code", "period", "token", "found", "printed", "caption"]
    require(all(all(checks[p][k] == raw["files"][p][k] for k in keys) for p in overlap),
            "Second extraction changed on shared documents")
    results = [audit(r, previous[r["c"], r["cut"]], checks, amounts, identities, index) for r in complete]
    record = dict(identity=REVIEW, checks=checks, results=results, holdout_locked=True,
                  strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "recheck", record)
    return dict(reports=len(specs), overlap=len(overlap), withdrawn=len(raw["files"]) - len(overlap),
                two_pages=sum(len(r["found"]) >= 2 for r in checks.values()),
                shared_pages=sum(len(r["corroborated"]) >= 2 for r in checks.values()),
                evidence=pin(record), groups={c: profile([x for x in results if x["cohort"] == c]) for c in CASES},
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
