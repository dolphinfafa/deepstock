"""Read-only field coverage for the frozen US stock inventory. No signals or returns."""
import csv
import gzip
import hashlib
import json
import math
from collections import Counter
from datetime import date
from pathlib import Path

from deepstock.data.store import DataStore
from deepstock.strategies.us.sec_events import sessions
from scripts.build_sec_event_history import load_membership
from scripts.run_sec_event_study import price_inventory_state

ROOT = Path("artifacts/research/us_sec_event_history")
INVENTORY = ROOT / "stock-inventory-20261207"
MANIFEST = "642c244e3ef0204f0c5ba6b25fbbafcdd34ce760ef18df2edffb201a146593f9"
CAPTURE = "009dbb8ca1591269a0d03e628442a92e261ebe1a1ee1fe1be0f85256a7482557"
BENCHMARKS = ROOT / "benchmarks-20261207"
ETF_MANIFEST = "9d78ec973754704f03c792b85d0ac473993a1e953cb0c14d8c90b856496412c2"


def calendar():
    dates = sessions.sessions_between(date(2014, 1, 2), date(2024, 12, 31))
    ends = [i for i, d in enumerate(dates)
            if d.year >= 2015 and (i == len(dates) - 1 or dates[i + 1].month != d.month)]
    if len(ends) != 120 or ends[0] < 252 or dates[-1] != date(2024, 12, 31):
        raise ValueError("Unexpected development calendar")
    return [d.isoformat() for d in dates], ends


def positive(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return False
    return 0 < x < math.inf


def fields(rows, symbol, allowed):
    adjusted, closes, active, opens, seen = set(), {}, set(), set(), set()
    for row in rows:
        d = row["date"]
        if d not in allowed:
            continue
        if d in seen or row["symbol"] != symbol:
            raise ValueError("Duplicate date or wrong security")
        seen.add(d)
        if positive(row["adjusted_close"]):
            adjusted.add(d)
        if positive(row["close"]):
            closes[d] = float(row["close"])
        if positive(row["volume"]):
            active.add(d)
        if positive(row["open"]):
            opens.add(d)
    return adjusted, closes, active, opens


def count_month(counts, days, i, data, next_end):
    adjusted, closes, active, opens = data
    d = days[i]
    counts["members"] += 1
    counts["raw_close"] += int(d in closes)
    counts["volume_20"] += int(active.issuperset(days[i - 19:i + 1]))
    for n in (63, 126, 253):
        counts[f"adjusted_{n}"] += int(adjusted.issuperset(days[i - n + 1:i + 1]))
    if d not in closes or not active.issuperset(days[i - 19:i + 1]):
        return
    if not adjusted.issuperset(days[i - 252:i + 1]):
        return
    counts["joint"] += 1
    for budget in (100, 500, 1000):
        counts[f"over_{budget}"] += int(closes[d] > budget)
    # Retrospective availability only. Never condition a month-end count on future rows.
    if next_end is not None:
        counts["paired"] += 1
        counts["next_open"] += int(days[i + 1] in opens)
        counts["no_open_through_month"] += int(opens.isdisjoint(days[i + 1:next_end + 1]))
        counts["missing_next_close"] += int(days[next_end] not in closes)
        counts["missing_next_close_after_open"] += int(
            days[i + 1] in opens and days[next_end] not in closes
        )


def etf_coverage(days, ends):
    payload = (BENCHMARKS / "manifest.json").read_bytes()
    if hashlib.sha256(payload).hexdigest() != ETF_MANIFEST:
        raise ValueError("Unexpected ETF manifest")
    totals = Counter()
    common = set(days)
    records = json.loads(payload)["records"]
    symbols = {r["symbol"] for r in records}
    if len(records) != 12 or len(symbols) != 12 or "SPY" not in symbols:
        raise ValueError("Unexpected benchmark set")
    for r in records:
        symbol = r["symbol"]
        path = BENCHMARKS / "prices" / f"{symbol}.csv.gz"
        if hashlib.sha256(path.read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError("ETF inventory mismatch")
        with gzip.open(path, "rt", encoding="utf8") as f:
            adj, closes, active, opens = fields(csv.DictReader(f), symbol, set(days))
        valid = adj.intersection(closes, active, opens)
        common.intersection_update(valid)
        full = valid == set(days)
        if symbol == "SPY":
            totals["spy_sessions"] = len(valid)
        else:
            totals["sector_files"] += 1
            totals["full_sector_files"] += int(full)
            if days[0] in valid:
                totals["initial_sector_files"] += 1
                totals["initial_full_files"] += int(full)
                totals["initial_sector_over_500"] += sum(
                    closes.get(days[i], 0) > 500 for i in ends
                )
    totals["all_files_common_sessions"] = len(common)
    totals["all_files_complete_windows"] = sum(
        common.issuperset(days[i - 252:i + 1]) for i in ends
    )
    return dict(totals)


def report():
    members, meta = load_membership(ROOT / "membership-effective-20261208-v1")
    state = price_inventory_state(INVENTORY, {
        "membership_capture_version": meta["membership_capture_version"],
        "membership_source_start": meta["source_start"],
        "membership_source_end": meta["source_end"],
    })
    if state["manifest_sha256"] != MANIFEST or meta["membership_capture_version"] != CAPTURE:
        raise ValueError("Unexpected inventory or membership")
    records = json.loads((INVENTORY / "manifest.json").read_bytes())["records"]
    by_symbol = {r["symbol"]: r for r in records}
    if len(by_symbol) != len(records) or set(members) != set(by_symbol):
        raise ValueError("Inventory does not match the watchlist")
    store = DataStore()
    days, ends = calendar()
    allowed = set(days)
    months = {i: Counter() for i in ends}
    following = dict(zip(ends, ends[1:]))
    used = 0
    for symbol, spans in members.items():
        indices = [i for i in ends if any(s["start"] <= days[i] <= s["end"] for s in spans)]
        if not indices:
            continue
        used += 1
        record = by_symbol[symbol]
        if record["status"] != "ready":
            raise ValueError("Month-end member missing from inventory")
        path = store.verified_path(store.get(record["version"]), "raw")
        with gzip.open(path, "rt", encoding="utf8") as f:
            data = fields(csv.DictReader(f), symbol, allowed)
        for i in indices:
            count_month(months[i], days, i, data, following.get(i))
    if any(not m["members"] for m in months.values()):
        raise ValueError("Empty membership snapshot")
    return {
        "calendar_sessions": len(days), "etfs": etf_coverage(days, ends),
        "months": len(months), "securities": used,
        "member_range": [min(m["members"] for m in months.values()),
                         max(m["members"] for m in months.values())],
        "total": dict(sum(months.values(), Counter())),
        "minimum_joint_count": min(m["joint"] for m in months.values()),
        "minimum_joint_fraction": min(m["joint"] / m["members"] for m in months.values()),
        "months_missing_next_open": sum(m["paired"] > m["next_open"] for m in months.values()),
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
