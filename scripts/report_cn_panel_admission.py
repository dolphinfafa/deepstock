"""Offline C1 input audit. Reports only coverage, never ranks, returns or account actions."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess

import numpy as np

from deepstock.data.cn_panel import Archive, DAILY, Request
from deepstock.data.store import DataQualityError, ROOT, write_json
from deepstock.research.portfolio.adapters.cn import normalize_session, status_history
from deepstock.research.portfolio.adapters.cn_coverage import annual_index, income_details, name_details
from deepstock.research.portfolio.fundamentals import earnings_vintages, local_date
from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import ANCHORS, DEFAULT, WINDOWS, reference, requests_for

POLICY = ROOT / "config/cn_monthly_c1_v1.json"
POLICY_SHA = "d8a742a4d235eeada40a65a46e6b3e070242f241958f1d16e19b9a6ef452b81f"
MODES = ("anchors", "issuers", "sessions", "complete")
ISSUES = (
    "outside_master", "outside_lifetime", "obsolete_code", "unexplained_absence", "invalid_bar",
    "halt_quote_conflict", "unknown_halt_timing", "invalid_adjustment", "invalid_basic", "missing_limits",
    "outside_limits", "ambiguous_session", "unknown_st", "invalid_names", "missing_actual",
    "conflicting_vintages", "invalid_income", "no_earnings_history", "no_st_treatment_observed",
)


def verified_manifests(root, scope, stages, days, names, reference_versions):
    versions, digests = {}, {}
    for stage in stages:
        raw = (root / "manifests" / scope / (stage + ".json")).read_bytes()
        data = json.loads(raw)
        mapping = data["versions"]
        jobs = {req.key for req in requests_for(stage, scope, days, names)}
        fingerprint = hashlib.sha256(json.dumps(mapping, sort_keys=True).encode()).hexdigest()
        if (data.get("stage") != stage or data.get("scope") != scope or data.get("complete") is not True
                or data.get("strategy_input_approved") is not False or data.get("versions_sha256") != fingerprint
                or data.get("checked") != len(jobs) or data.get("total") != len(jobs)
                or data.get("calendar_sessions") != len(days) or data.get("mainland_listings") != len(names)
                or not re.fullmatch("[a-f0-9]{40}", data.get("commit", ""))
                or set(mapping) != jobs | reference_versions.keys()
                or any(mapping[k] != v for k, v in reference_versions.items())):
            raise DataQualityError(f"{stage} manifest differs from required scope or request set")
        versions.update(mapping)
        digests[stage] = {"manifest_sha256": hashlib.sha256(raw).hexdigest(), "versions_sha256": fingerprint,
                          "capture_commit": data["commit"], "requests": len(jobs)}
    return versions, digests


def listing_bounds(names, days):
    for r in names:
        local_date(r["list_date"])
        if (r["exchange"] != ("SSE" if r["ts_code"].endswith(".SH") else "SZSE")
                or (r["list_status"] == "D" and not r["delist_date"])
                or (r["delist_date"] and local_date(r["delist_date"]) <= local_date(r["list_date"]))):
            raise DataQualityError("Missing or inconsistent historical listing interval")
    first = np.array([bisect_left(days, r["list_date"]) for r in names])
    stop = np.array([bisect_left(days, r["delist_date"] or "99991231") for r in names])
    return first, stop


def audit(root: Path, scope: str, mode: str, *, commit: str, show_progress=False):
    if scope not in WINDOWS or mode not in MODES or (mode == "anchors" and scope != "development"):
        raise DataQualityError("Invalid CN input audit scope")
    if text_sha256(POLICY) != POLICY_SHA:
        raise DataQualityError("Unrecognized C1 preregistration")
    archive = Archive(root)
    days, names, refs = reference(archive, scope)
    stages = ("issuers", "sessions") if mode == "complete" else (mode,)
    versions, manifests = verified_manifests(root, scope, stages, days, names, refs)
    seen = set(refs)

    def read(req):
        rows, version = archive.read(req)
        if version != versions[req.key] or req.key in seen:
            raise DataQualityError("Repeated or unpinned request in CN input audit")
        seen.add(req.key)
        if show_progress and len(seen) % 500 == 0:
            print(json.dumps({"verified": len(seen), "total": len(versions)}), flush=True)
        return rows

    symbols = [r["ts_code"] for r in names]
    lookup = {x: i for i, x in enumerate(symbols)}
    starts, stops = listing_bounds(names, days)
    totals = Counter()
    by_year = defaultdict(Counter)
    monthly = defaultdict(Counter)
    cutoffs = {}
    if mode in ("anchors", "issuers", "complete"):
        if scope == "development":
            first, last = (d.replace("-", "") for d in json.loads(POLICY.read_bytes())["windows"]["development"])
            cutoffs = {i: day for i, day in enumerate(days[:-1])
                       if first <= days[i + 1] <= last and day[:6] != days[i + 1][:6]}
            if len(cutoffs) != 108:
                raise DataQualityError("Incomplete development month-end coverage")
        issuer_stage = "anchors" if mode == "anchors" else "issuers"
        for req in requests_for(issuer_stage, scope, days, names):
            if req.api not in ("income", "namechange"):
                continue
            rows = read(req)
            code = req.params["ts_code"]
            j = lookup[code]
            bounds = starts[j], stops[j]
            if req.api == "namechange":
                totals["name_histories_checked"] += 1
                invalid = False
                try:
                    st, known = status_history(code, days, rows)
                except DataQualityError:
                    invalid = True
                    totals["invalid_names"] += 1
                    known = st = np.zeros(len(days), dtype=bool)
                window = slice(starts[j], stops[j])
                totals["unknown_st"] += int((~known[window]).sum())
                totals["st_sessions"] += int(st[window].sum())
                totals["st_issuers"] += int(st[window].any())
                totals["unknown_st_issuers"] += int(not known[window].all())
                totals.update(name_details(days, names[j]["list_date"], bounds, rows, known, cutoffs,
                                           monthly, invalid=invalid))
            else:
                totals["income_histories_checked"] += 1
                totals["income_rows_received"] += len(rows)
                totals["income_empty_responses"] += int(not rows)
                if cutoffs:
                    totals["income_cutoff_slots"] += sum(1 for i in cutoffs if starts[j] <= i < stops[j])
                try:
                    records, stats = earnings_vintages(code, rows, WINDOWS[scope][1])
                except DataQualityError:
                    totals["invalid_income"] += 1
                    totals["rows_in_invalid_histories"] += len(rows)
                    totals.update(income_details(days, bounds, [], cutoffs, monthly,
                                                 listed=names[j]["list_date"], invalid=True))
                    continue
                totals.update(stats)
                totals["no_earnings_history"] += int(not stats["available_ttm"])
                totals["issuers_with_conflicting_vintages"] += int(bool(stats["conflicting_vintages"]))
                annual = annual_index(rows, WINDOWS[scope][1]) if cutoffs else None
                totals.update(income_details(days, bounds, records, cutoffs, monthly,
                                             listed=names[j]["list_date"], annual=annual))
        if (totals["income_rows_received"] != totals["income_rows"] + totals["rows_in_invalid_histories"]
                or totals["income_cutoff_slots"] != sum(v for k, v in totals.items() if k.startswith("income_at_cutoff_"))):
            raise DataQualityError("Income history reconciliation failed")
        if totals["unknown_st"] != sum(v for k, v in totals.items() if k.startswith("unknown_st_reason_")):
            raise DataQualityError("Unknown status reconciliation failed")
        if mode != "anchors" and not totals["st_issuers"]:
            totals["no_st_treatment_observed"] += 1
    if mode in ("anchors", "sessions", "complete"):
        for i, day in enumerate(days):
            if mode == "anchors" and day not in ANCHORS:
                continue
            data = {api: read(Request(api, {"trade_date": day})) for api in DAILY}
            try:
                _, stats = normalize_session(day, symbols, (starts <= i) & (i < stops), data)
            except DataQualityError:
                stats = Counter(ambiguous_session=1)
            stats["sessions_checked"] += 1
            totals.update(stats)
            by_year[day[:4]].update(stats)
    if seen != versions.keys():
        raise DataQualityError("Incomplete verification of registered versions")
    blockers = {key: totals[key] for key in ISSUES if totals[key]}
    return {
        "policy_id": "cn_monthly_c1_v1", "policy_sha256": POLICY_SHA, "code_commit": commit,
        "scope": scope, "mode": mode, "window": list(WINDOWS[scope]),
        "calendar_sessions": len(days), "mainland_listings": len(names),
        "delisted": sum(bool(r["delist_date"] and r["delist_date"] <= WINDOWS[scope][1]) for r in names),
        "manifests": manifests, "verified_versions": len(seen),
        "coverage": dict(totals), "by_year": {k: dict(v) for k, v in by_year.items()},
        "development_cutoffs_checked": len(cutoffs),
        "development_monthly_gaps": {k: dict(monthly[k]) for k in sorted(monthly)},
        "blockers": blockers, "coverage_status": "blocked" if blockers else (
            "review_required" if mode == "complete" else "partial"),
        "strategy_input_approved": False, "holdout_locked": True, "returns_evaluated": False,
        "written_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--scope", choices=tuple(WINDOWS), default="development")
    parser.add_argument("--mode", choices=MODES, required=True)
    args = parser.parse_args(argv)
    if subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT):
        raise DataQualityError("Require a clean revision for CN admission")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    result = audit(args.root, args.scope, args.mode, commit=commit, show_progress=True)
    folder = args.root / "admission" / args.scope
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    write_json(folder / f"{args.mode}-{stamp}.json", result)
    write_json(folder / f"{args.mode}-latest.json", result)
    print(json.dumps({k: v for k, v in result.items()
                      if k not in ("manifests", "by_year", "development_monthly_gaps")}))
    return 5 if result["blockers"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
