"""Retrospective cross-check only. Never use later listing disclosures to populate a panel."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from urllib.parse import urlsplit

from deepstock.data.cn_panel import MAINLAND
from deepstock.data.qmt_status import CASES_SHA256, check_cases
from deepstock.data.store import DataQualityError, ROOT
from deepstock.research.portfolio.fundamentals import local_date
from deepstock.research.provenance import text_sha256
from scripts.probe_cn_status import prepare

NOTES = ROOT / "docs/research/cn-listing-suspensions-20261224.csv"
NOTES_SHA256 = "06f07de883d7ee980fac842d17a2c2e32ff200ac196dfc015a94aa1cb255d169"


def disclosures():
    if text_sha256(NOTES) != NOTES_SHA256:
        raise DataQualityError("Unreviewed listing disclosure table")
    with NOTES.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def listing_periods(rows, *, extended=False):
    allowed = {"resumption", "delisting", "coverage_limit"}
    if extended:
        allowed.add("delisting_trading")
    periods = defaultdict(list)
    kinds = Counter()
    for row in rows:
        if (set(row) != {"symbol", "suspended_from", "stop_exclusive", "stop_type", "source", "follow_up"}
                or any(not isinstance(v, str) or v != v.strip() for v in row.values())):
            raise DataQualityError("Malformed disclosure row")
        symbol, start, stop = row["symbol"], row["suspended_from"], row["stop_exclusive"]
        if (not MAINLAND.fullmatch(symbol) or local_date(start) >= local_date(stop) or stop > "20210101"
                or row["stop_type"] not in allowed or not row["source"]):
            raise DataQualityError("Invalid development disclosure")
        for url in (row["source"], row["follow_up"]):
            if url and (urlsplit(url).scheme != "https" or not urlsplit(url).hostname):
                raise DataQualityError("Invalid disclosure reference")
        if any(start < b and a < stop for a, b in periods[symbol]):
            raise DataQualityError("Overlapping listing suspension records")
        periods[symbol].append((start, stop))
        kinds[row["stop_type"]] += 1
    return periods, kinds


def reconcile(cases, rows):
    periods, kinds = listing_periods(rows)
    covered = set()
    summary = {}
    for day, groups in sorted(cases.items()):
        local_date(day)
        relevant = {(code, a, b) for code, ranges in periods.items() for a, b in ranges if a <= day < b}
        matches = {code for code, _, _ in relevant}
        absent = set(groups["a"])
        if (matches != absent or matches.intersection(groups["b"]) or matches.intersection(groups["reference"])
                or len(absent) != len(groups["a"])):
            raise DataQualityError("Disclosure intervals do not exactly reproduce the development gaps")
        covered.update(relevant)
        summary[day] = {"matched_absences": len(absent), "separate_halt_disputes": len(groups["b"])}
    if len(covered) != len(rows):
        raise DataQualityError("Unmatched disclosure interval")
    return {"symbols": len(periods), "intervals": len(rows), "stop_types": dict(kinds), "dates": summary,
            "matched_absences": sum(v["matched_absences"] for v in summary.values()),
            "separate_halt_disputes": sum(v["separate_halt_disputes"] for v in summary.values()),
            "retrospective_only": True, "input_changes": 0, "returns_evaluated": False,
            "strategy_input_approved": False, "holdout_locked": True}


def main():
    cases = prepare()
    check_cases(cases)
    print(json.dumps({**reconcile(cases, disclosures()), "sample_sha256": CASES_SHA256,
                      "disclosures_sha256": NOTES_SHA256}, sort_keys=True))


if __name__ == "__main__":
    main()
