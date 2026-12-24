"""Offline development calendar and price-band diagnostics. No fills or signals."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re

import numpy as np

from deepstock.data.cn_panel import DAILY, MAINLAND
from deepstock.data.store import DataQualityError, ROOT
from deepstock.research.portfolio.adapters.cn import exchange_symbol, normalize_session
from deepstock.research.portfolio.fundamentals import local_date
from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_listing_gaps import SESSION_SHA, disclosures, merge, pinned_sessions, supplement
from scripts.report_cn_panel_admission import POLICY, POLICY_SHA, listing_bounds


NOTICES = ROOT / "docs/research/cn-opening-notices-20261225.csv"
NOTICES_SHA = "ec723f6780b6d9962f59da7ee34c993d97a8c1523697ebb17a47fa53d43d4bd9"
FIELDS = ("expected", "quoted", "confirmed_halt", "unexplained_absence", "halt_quote_conflict",
          "unknown_halt_timing", "delayed_open", "withheld_opens", "outside_limits", "invalid_basic")


def reviewed_notices():
    if text_sha256(NOTICES) != NOTICES_SHA:
        raise DataQualityError("Unreviewed opening disclosures")
    with NOTICES.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    keys, documents = {}, set()
    for row in rows:
        symbol, day, stamp = row["symbol"], row["session"], row["publication"]
        key = symbol, day
        digest = row["document_sha256"]
        if (not MAINLAND.fullmatch(symbol) or not "20100101" <= day <= "20201231"
                or local_date(stamp) > local_date(day) or key in keys or digest in documents
                or not re.fullmatch(r"[0-9a-f]{64}", digest)
                or not all(re.fullmatch("[1-9][0-9]*", row[k]) for k in ("date_page", "rule_page"))
                or not re.fullmatch(r"https://static\.cninfo\.com\.cn/finalpage/"
                                    + local_date(stamp).isoformat() + r"/[0-9]+\.[Pp][Dd][Ff]", row["source"])):
            raise DataQualityError("Invalid or duplicate opening notice")
        keys[key] = stamp
        documents.add(digest)
    return keys


def calendar_slots(days):
    """Calendar labels only. No hypothetical position or order is selected."""
    if text_sha256(POLICY) != POLICY_SHA:
        raise DataQualityError("Unrecognized C1 registration")
    policy = json.loads(POLICY.read_bytes())
    first, last = (d.replace("-", "") for d in policy["windows"]["development"])
    attempts = policy["book"]["max_retry_sessions"]
    if not days or days != sorted(set(days)) or days[0] < "20100101" or days[-1] > last:
        raise DataQualityError("Expected ordered development sessions")
    slots = {}
    for i, day in enumerate(days[:-1]):
        if first <= days[i + 1] <= last and day[:6] != days[i + 1][:6]:
            for offset in range(attempts + 1):
                k = i + offset
                if k >= len(days) or k in slots or (offset and days[k][:6] != days[i + 1][:6]):
                    raise DataQualityError("Incomplete or overlapping monthly sessions")
                slots[k] = "month_end" if not offset else "first_session" if offset == 1 else "sessions_2_to_5"
    if Counter(slots.values()) != {"month_end": 108, "first_session": 108, "sessions_2_to_5": 432}:
        raise DataQualityError("Incomplete development calendar")
    return slots


def inspect_day(day, symbols, listed, active, data):
    fields, counts = normalize_session(day, symbols, active, data)
    quoted = np.isfinite(fields["close"])
    withheld = quoted & ~np.isfinite(fields["open"])
    outside = quoted & ~fields["limit_known"]
    if (counts["missing_limits"] or int(quoted.sum()) != counts["quoted"]
            or int(outside.sum()) != counts["outside_limits"]
            or int(withheld.sum()) != counts["withheld_opens"]):
        raise DataQualityError("Unreconciled opening evidence")
    stats = Counter({k: counts[k] for k in FIELDS})
    stats["both"] = int((outside & withheld).sum())
    stats["either"] = int((outside | withheld).sum())
    mature = set()
    for j in np.flatnonzero(outside):
        age = (local_date(day) - local_date(listed[j])).days
        if age == 0:
            stats["listing_date"] += 1
        elif age >= 365:
            mature.add((exchange_symbol(symbols[j], day), day))
        else:
            raise DataQualityError("Unreviewed price-band exception before the first anniversary")
    if stats["listing_date"] + len(mature) != stats["outside_limits"]:
        raise DataQualityError("Ambiguous price-band exception")
    return stats, mature


def match_notices(observed, notices, restorations):
    if observed != notices.keys():
        raise DataQualityError("Opening notices do not match the development exceptions")
    return {"matched": len(observed), "symbols": len({s for s, day in observed}),
            "sessions": len({day for s, day in observed}),
            "on_restoration": len(observed & restorations),
            "earlier_publication": sum(stamp < day for (_, day), stamp in notices.items()),
            "same_day_publication": sum(stamp == day for (_, day), stamp in notices.items())}


def report(root):
    notices = reviewed_notices()
    rows = merge(disclosures(), supplement())
    restored = {(r["symbol"], r["stop_exclusive"]) for r in rows if r["stop_type"] == "resumption"}
    archive, days, names, read = pinned_sessions(root)
    slots = calendar_slots(days)
    starts, stops = listing_bounds(names, days)
    symbols = [r["ts_code"] for r in names]
    listed = [r["list_date"] for r in names]
    totals, affected = defaultdict(Counter), defaultdict(Counter)
    observed = set()
    for i, day in enumerate(days):
        data = {api: read(day, api) for api in DAILY}
        stats, keys = inspect_day(day, symbols, listed, (starts <= i) & (i < stops), data)
        observed.update(keys)
        for label in ("all", slots.get(i)):
            if label:
                totals[label].update(stats)
                totals[label]["sessions"] += 1
                affected[label].update(k for k, v in stats.items() if v)
    return {"scope": "development", "counts": dict(totals), "affected_sessions": dict(affected),
            "notices": match_notices(observed, notices, restored), "notices_sha256": NOTICES_SHA,
            "versions_read": archive.reused, "session_set_sha256": SESSION_SHA, "policy_sha256": POLICY_SHA,
            "retrospective_only": True, "input_changes": 0, "strategy_input_approved": False,
            "returns_evaluated": False, "holdout_locked": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    print(json.dumps(report(parser.parse_args().root), sort_keys=True))


if __name__ == "__main__":
    main()
