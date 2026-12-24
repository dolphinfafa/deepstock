"""Offline filing comparisons for development only. Never splice histories or supply panel values."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
import re

from deepstock.data.cn_panel import Archive, MAINLAND
from deepstock.data.store import DataQualityError, ROOT
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES
from deepstock.research.portfolio.adapters.cn_coverage import annual_index
from deepstock.research.portfolio.fundamentals import QUARTERS, earnings_vintages, local_date
from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests


FILINGS = ROOT / "docs/research/cn-filing-notices-20261225.csv"
FILINGS_SHA = "d2f4ed44f388794c614790b176085add475237c2d638d3efec89dfc060740223"
ISSUER_SHA = "bc4564809e9a6cb2510bc58510768c33ff2cc6705d17ae0f8de157fc2908361f"
# Only lookup keys for checking old disclosures in the archive. These
# securities have distinct listings with multi-year gaps in exchange trading.
RELISTINGS = {"600087.SH": ("601975.SH", "20140605", "20190108"),
              "601268.SH": ("601399.SH", "20150521", "20200608")}
THROUGH = "20201231"


def filing_index():
    if text_sha256(FILINGS) != FILINGS_SHA:
        raise DataQualityError("Unreviewed filing table")
    with FILINGS.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    seen = set()
    for row in rows:
        symbol, period, stamp = row["symbol"], row["period"], row["publication"]
        key = symbol, period, stamp
        if (key in seen or not MAINLAND.fullmatch(symbol) or period[4:] not in QUARTERS
                or local_date(period) >= local_date(stamp) or stamp > THROUGH
                or row["category"] not in {"prior_listing", "annual_sample", "context", "updated_report", "comparative"}
                or not re.fullmatch("[1-9][0-9]*", row["page"])
                or not all(re.fullmatch("[a-f0-9]{64}", row[k]) for k in ("amount_sha256", "document_sha256"))
                or not re.fullmatch(r"https://static\.cninfo\.com\.cn/finalpage/"
                                    + local_date(stamp).isoformat() + r"/[0-9]+\.[Pp][Dd][Ff]", row["source"])):
            raise DataQualityError("Invalid filing reference")
        seen.add(key)
    return rows


def amount_digest(value):
    """Hash the signed integer number of fen, with no separator or trailing newline."""
    if value is None:
        return None
    if type(value) not in (float, int) or not math.isfinite(value):
        raise DataQualityError("Invalid reported amount")
    cents = Decimal(str(value)) * 100
    if cents != cents.to_integral_value():
        raise DataQualityError("Unexpected sub-cent precision")
    return hashlib.sha256(str(int(cents)).encode("ascii")).hexdigest()


def comparison_key(symbol, publication):
    if symbol in RELISTINGS:
        new, stop, _ = RELISTINGS[symbol]
        if publication >= stop:
            raise DataQualityError("Cannot extend the previous listing")
        return new
    if symbol in CODE_CHANGES:
        new, effective = CODE_CHANGES[symbol]
        if publication >= effective:
            raise DataQualityError("Obsolete filing identifier")
        return new
    return symbol


def compare(row, history):
    symbol = comparison_key(row["symbol"], row["publication"])
    values = defaultdict(set)
    for item in history:
        if item["ts_code"] != symbol:
            raise DataQualityError("Mixed issuer comparison")
        stamp = item["f_ann_date"]
        if (str(item["report_type"]) == "1" and item["end_date"] == row["period"]
                and stamp and stamp <= THROUGH):
            local_date(stamp)
            values[stamp].add(amount_digest(item["n_income_attr_p"]))
    expected = row["amount_sha256"]
    same_day = values.get(row["publication"], set())
    if len(same_day) > 1:
        return "ambiguous"
    if same_day:
        return "exact" if same_day == {expected} else "same_date_other_amount"
    if not values:
        return "no_period"
    return "same_amount_other_date" if any(expected in v for v in values.values()) else "other_date_and_amount"


def old_listing_check(old, names, histories, cutoffs):
    """Count component availability in separate histories using only pre-delisting dates."""
    new, stop, start = RELISTINGS[old]
    first = names[old]["list_date"]
    if names[old]["delist_date"] != stop or names[new]["list_date"] != start or not first < stop < start:
        raise DataQualityError("Unexpected relisting bounds")
    slots = [local_date(day) for day in cutoffs if first <= day < stop]
    counts = {"cutoffs": len(slots)}
    for label, code in (("original", old), ("comparison", new)):
        rows = [r for r in histories[code] if r.get("f_ann_date") and r["f_ann_date"] < stop]
        records, _ = earnings_vintages(code, rows, THROUGH)
        published = [r["announced_at"].date() for r in records]
        stats = Counter()
        for day in slots:
            i = bisect_left(published, day) - 1
            if i < 0:
                stats["no_visible_record"] += 1
            elif records[i]["conflicting_input"] or not math.isfinite(records[i]["value"]):
                stats["incomplete"] += 1
            else:
                stats["complete_components"] += 1
        counts[label] = dict(stats)
    return counts


def count_gaps(name, rows, cutoffs, pairs, stats):
    """Count repeated missing prior annuals across cutoffs, before selecting the filing sample."""
    code, first, stop = name["ts_code"], name["list_date"], name["delist_date"] or "99991231"
    if not rows:
        stats["empty_histories"] += 1
        stats["empty_ending_before_cutoffs"] += int(stop <= cutoffs[0])
    try:
        records, counts = earnings_vintages(code, rows, THROUGH)
    except DataQualityError:
        stats["rejected_histories"] += 1
        return
    if counts["conflicting_vintages"]:
        keys = defaultdict(set)
        for r in rows:
            if str(r["report_type"]) == "1" and r["f_ann_date"] and r["f_ann_date"] <= THROUGH:
                keys[r["f_ann_date"], r["end_date"]].add(r["n_income_attr_p"])
        stats["conflicts"] += counts["conflicting_vintages"]
        stats["prelisting_conflicts"] += sum(len(v) > 1 and d < first for (d, _), v in keys.items())
    annual = annual_index(rows, THROUGH)
    published = [r["announced_at"].date() for r in records]
    for day in cutoffs:
        if not first <= day < stop:
            continue
        i = bisect_left(published, local_date(day)) - 1
        if i < 0:
            stats["no_visible_record"] += 1
            continue
        current = records[i]
        age = (local_date(day) - local_date(first)).days
        if current["conflicting_input"]:
            stats["conflicting_cutoffs"] += 1
            stats["conflicting_cutoffs_after_year"] += int(age >= 365)
            continue
        if age < 365 or math.isfinite(current["value"]):
            continue
        stats["incomplete_after_year"] += 1
        if "prior_annual" not in current["missing_inputs"]:
            continue
        year = current["period_end"].year - 1
        group = "absent"
        if year in annual:
            actual, nominal = annual[year]
            if actual < day:
                raise DataQualityError("Visible prior annual counted as missing")
            group = "earlier_nominal" if nominal < day else "later"
        pairs[group][code, year] += 1


def annual_sample(pairs, filings):
    unique, selected, groups = set(), set(), {}
    for label, counts in pairs.items():
        unique.update(counts)
        groups[label] = {"cutoffs": counts.total(), "pairs": len(counts),
                         "issuers": len({code for code, _ in counts})}
        selected.update(sorted(counts, key=lambda k: (-counts[k], k))[:4])
    reviewed = {(comparison_key(r["symbol"], r["publication"]), int(r["period"][:4]))
                for r in filings if r["category"] == "annual_sample"}
    if selected != reviewed:
        raise DataQualityError("Dated filing sample differs from the most frequent missing annuals")
    return {"groups": groups, "unique_pairs": len(unique), "issuers": len({code for code, _ in unique})}


def report(root):
    filings = filing_index()
    archive = Archive(root)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    if pins["issuers"]["versions_sha256"] != ISSUER_SHA:
        raise DataQualityError("Changed development issuer archive")
    master = {n["ts_code"]: n for n in names}
    wanted = set(RELISTINGS) | {comparison_key(r["symbol"], r["publication"]) for r in filings}
    cutoffs = [days[i] for i, tag in calendar_slots(days).items() if tag == "month_end"]
    pairs, stats = defaultdict(Counter), Counter()
    histories = {}
    for req in requests_for("issuers", "development", days, names):
        if req.api == "income":
            rows, version = archive.read(req)
            if version != versions[req.key]:
                raise DataQualityError("Unpinned filing history")
            code = req.params["ts_code"]
            count_gaps(master[code], rows, cutoffs, pairs, stats)
            if code in wanted:
                histories[code] = rows
    if histories.keys() != wanted:
        raise DataQualityError("Incomplete issuer comparison")
    checks = defaultdict(Counter)
    for row in filings:
        history = histories[comparison_key(row["symbol"], row["publication"])]
        checks[row["category"]][compare(row, history)] += 1
    return {"scope": "development", "documents": len({r["document_sha256"] for r in filings}),
            "observations": len(filings), "counts": dict(checks), "verified_versions": archive.reused,
            "prior_annual": annual_sample(pairs, filings), "diagnostics": dict(stats),
            "former_listings": [old_listing_check(old, master, histories, cutoffs) for old in RELISTINGS],
            "issuer_set_sha256": ISSUER_SHA, "filings_sha256": FILINGS_SHA, "retrospective_only": True,
            "input_changes": 0, "returns_evaluated": False, "strategy_input_approved": False, "holdout_locked": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    print(json.dumps(report(parser.parse_args().root), sort_keys=True))


if __name__ == "__main__":
    main()
