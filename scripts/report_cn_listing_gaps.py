"""Reconcile development-only listing gaps offline. No imputation or panel updates."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from deepstock.data.cn_panel import Archive, Request
from deepstock.data.store import DataQualityError, ROOT
from deepstock.research.portfolio.adapters.cn import status_exceptions
from deepstock.research.portfolio.fundamentals import local_date
from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import DEFAULT, reference
from scripts.report_cn_anchor_suspensions import NOTES_SHA256, disclosures, listing_periods
from scripts.report_cn_panel_admission import listing_bounds, verified_manifests


SUPPLEMENT = ROOT / "docs/research/cn-listing-supplement-20261225.csv"
SUPPLEMENT_SHA = "8d2cd73e7bb83b27919feebc070292161a84067ea57a433e19a2ebae243e7bb4"
SESSION_SHA = "79a42128c1630dea3efffc836863e3399920fa119486b19eaf7f9dbd2af6c571"


def supplement():
    if text_sha256(SUPPLEMENT) != SUPPLEMENT_SHA:
        raise DataQualityError("Unreviewed supplemental disclosure table")
    with SUPPLEMENT.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def merge(original, extra):
    """Only the two open-ended 2015 checks can be extended to a real event."""
    listing_periods(original)
    listing_periods(extra, extended=True)
    combined = {(r["symbol"], r["suspended_from"]): r for r in original}
    for row in extra:
        key = row["symbol"], row["suspended_from"]
        prior = combined.get(key)
        if row["stop_type"] == "coverage_limit":
            raise DataQualityError("Supplement requires dated events")
        if prior and (prior["stop_type"] != "coverage_limit" or prior["stop_exclusive"] != "20160101"
                      or row["stop_exclusive"] <= prior["stop_exclusive"]):
            raise DataQualityError("Cannot replace a reviewed listing event")
        combined[key] = row
    rows = list(combined.values())
    listing_periods(rows, extended=True)
    return rows


def reconcile_days(days, original, extra, observed):
    """Require exact symbol equality on each day, including days without exceptions."""
    rows = merge(original, extra)
    events = {(r["symbol"], r["suspended_from"]): r["stop_exclusive"] for r in rows}
    if not days or days != sorted(set(days)) or days[0] < "20100101" or days[-1] > "20201231":
        raise DataQualityError("Expected ordered development sessions")
    it = iter(observed)
    prior, seen = set(), set()
    runs = base = disputes = 0
    annual = Counter()
    for day in days:
        local_date(day)
        item = next(it, None)
        if not item or item[0] != day:
            raise DataQualityError("Missing or reordered session")
        _, missing, disputed = item
        active = {(s, start) for (s, start), stop in events.items() if start <= day < stop}
        if missing != {s for s, _ in active} or missing & disputed:
            raise DataQualityError(f"Disclosure mismatch on {day}")
        seen.update(active)
        base += sum(r["suspended_from"] <= day < r["stop_exclusive"] for r in original)
        annual[day[:4]] += len(missing)
        disputes += len(disputed)
        runs += len(missing - prior)
        prior = missing
    if next(it, None) is not None or seen != events.keys() or runs != len(rows):
        raise DataQualityError("Incomplete or ambiguous development gap coverage")
    return {"scope": "development", "sessions": len(days), "intervals": runs,
            "symbols": len({s for s, _ in events}), "by_year": dict(annual),
            "stop_types": dict(Counter(r["stop_type"] for r in rows)),
            "matched_absences": annual.total(), "original_matches": base,
            "additional_matches": annual.total() - base, "separate_halt_disputes": disputes,
            "retrospective_only": True, "input_changes": 0, "returns_evaluated": False,
            "strategy_input_approved": False, "holdout_locked": True}


def pinned_sessions(root):
    """Share the read-only development archive and exact version checks across diagnostics."""
    archive = Archive(root)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["sessions"], days, names, refs)
    if pins["sessions"]["versions_sha256"] != SESSION_SHA:
        raise DataQualityError("Changed development sessions archive")

    def read(day, api):
        req = Request(api, {"trade_date": day})
        if req.key not in versions:
            raise DataQualityError("Unexpected development request")
        records, version = archive.read(req)
        if version != versions[req.key]:
            raise DataQualityError("Unpinned development session")
        return records

    return archive, days, names, read


def report(root):
    original, extra = disclosures(), supplement()
    archive, days, names, read = pinned_sessions(root)
    symbols = [r["ts_code"] for r in names]
    master = set(symbols)
    starts, stops = listing_bounds(names, days)

    def observed():
        for i, day in enumerate(days):
            alive = {code for code, active in zip(symbols, (starts <= i) & (i < stops), strict=True) if active}
            missing, disputed = status_exceptions(day, master, alive, read(day, "daily"), read(day, "suspend_d"))
            yield day, missing, disputed

    return {**reconcile_days(days, original, extra, observed()),
            "versions_read": archive.reused, "session_set_sha256": SESSION_SHA,
            "original_sha256": NOTES_SHA256, "supplement_sha256": SUPPLEMENT_SHA}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    print(json.dumps(report(parser.parse_args().root), sort_keys=True))


if __name__ == "__main__":
    main()
