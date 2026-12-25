"""Reconcile saved ARC/ADX segments and account arithmetic through December 24. No SDK calls."""
from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import closing
from datetime import date, datetime
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3

from deepstock.adx_shadow import CONTROLLERS, POLICY, POLICY_HASH
from deepstock.data.store import ROOT, DataQualityError, read_clean_csv
from deepstock.strategies.us.sec_events import sessions
from deepstock.us_observation_clock import require_current_session

DEFAULT = ROOT / "artifacts/research/adx-shadow-v1"
THROUGH = "2026-12-24"
LEDGER = "219cd3d63d5e484a51097b0ba68f8c1e53760383f75bc5138a9c4161f26c5530"


def require(ok, reason):
    if not ok:
        raise DataQualityError(reason)


def checksum(data):
    return sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()


def ledger(path):
    """Bind all segments and incidents, including earlier settlements, in a single read transaction."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        policy = db.execute("SELECT value FROM metadata WHERE key='policy'").fetchone()
        require(policy and policy[0] == POLICY_HASH, "Unexpected observation rules")
        data = {name: [dict(row) for row in db.execute(
            f"SELECT * FROM {name} WHERE date<=? ORDER BY date", (THROUGH,))]
            for name in ("plans", "settlements", "incidents")}
    require(checksum(data) == LEDGER, "Changed historical ledger")
    return data


def decode(rows):
    out = {}
    for r in rows:
        item = json.loads(r["payload"])
        day = r["date"]
        require(day == item["date"] and day not in out, "Inconsistent ledger date")
        out[day] = dict(item, segment=r["segment"])
    return out


def captures(root, plans):
    targets = {r["input_hash"]: day for day, r in plans.items()}
    require(len(targets) == len(plans), "Reused plan input")
    found = {}
    for path in root.glob("captures/*/capture.json"):
        record = json.loads(path.read_bytes())
        key = checksum(record)
        if key not in targets:
            continue
        day = targets[key]
        require(day not in found and record["day"] == day and record["failures"] == []
                and record["combined_version"] and record["versions"], "Missing or duplicate capture")
        found[day] = (path.parent / "prices.csv.gz", record["combined_version"])
    require(found.keys() == plans.keys(), "Missing recorded inputs")
    return found


def load_prices(entry, prior, day):
    """Read only two settlement dates from the exact local clean export."""
    path, version = entry
    frame = read_clean_csv(path, version=version, usecols=["date", "symbol", "adjusted_close"])
    subset = frame[frame["date"].isin((prior, day))].set_index(["date", "symbol"])
    require(subset.index.is_unique, "Duplicate price")
    return subset["adjusted_close"].to_dict()


def settle(prior, saved, previous, prices):
    """Reconcile one recorded transition for all three controllers. Never cross a segment."""
    require(prior["date"] == saved["plan_date"] and prior["segment"] == saved["segment"]
            and sessions.next_session(date.fromisoformat(prior["date"])).isoformat() == saved["date"],
            "Missing consecutive plan")
    require(set(prior["targets"]) == set(saved["accounts"]) == set(CONTROLLERS), "Controller set changed")
    for name in CONTROLLERS:
        plan, account = prior["targets"][name], saved["accounts"][name]
        weights = plan["weights"]
        require(weights == account["weights"] and plan["route"] == account["execution_route"]
                and all(v >= 0 for v in weights.values()) and math.isclose(sum(weights.values()), 1, abs_tol=1e-8),
                "Settlement did not use the prior targets")
        old = previous.get(name, {"weights": {}, "equity": 1.0, "peak": 1.0})
        symbols = set(old["weights"]) | set(weights)
        traded = sum(abs(weights.get(s, 0) - old["weights"].get(s, 0)) for s in symbols)
        gross = 0.0
        for symbol, weight in weights.items():
            start = prices.get((prior["date"], symbol))
            end = prices.get((saved["date"], symbol))
            require(all(p is not None and math.isfinite(p) and p > 0 for p in (start, end)), "Held price missing")
            gross += weight * (end / start - 1)
        fee = traded * POLICY["transaction_cost_bps"] / 10000
        equity = old["equity"] * (1 + gross - fee)
        expected = dict(turnover=traded / 2, cost=fee, gross_return=gross, net_return=gross - fee,
                        equity=equity, peak=max(old["peak"], equity))
        require(all(math.isclose(v, account[k], abs_tol=1e-11, rel_tol=1e-11) for k, v in expected.items()),
                "Recorded account arithmetic differs")


def continuity(plans, settlements, incidents):
    """Require exactly one segment restart per break, with no settlement on a restart."""
    require(bool(plans), "Empty ledger")
    segments = defaultdict(list)
    missing = {}
    prior = None
    expected = set()
    for day, plan in sorted(plans.items()):
        require(day == plan["date"] and plan["policy_hash"] == POLICY_HASH, "Plan metadata mismatch")
        require_current_session(day, datetime.fromisoformat(plan["captured_at_utc"]))
        if prior is None:
            require(plan["segment"] == 1, "Missing initial segment")
        else:
            span = sessions.sessions_between(date.fromisoformat(prior["date"]), date.fromisoformat(day))
            require(span[0].isoformat() == prior["date"] and span[-1].isoformat() == day, "Bad plan calendar")
            gap = len(span) - 2
            require(plan["segment"] == prior["segment"] + int(gap > 0), "Unexpected segment boundary")
            if gap:
                missing[day] = gap
            else:
                expected.add(day)
        segments[plan["segment"]].append(plan)
        prior = plan
    require(incidents == [{"date": d, "reason": "missing_prior_plan"} for d in missing],
            "Unexplained historical incident")
    require(settlements.keys() == expected, "Missing settlement or settlement across a gap")
    return segments, missing


def receipt_coverage(path, planned):
    """Map saved task starts to the latest closed session. No inference of a missing plan or result."""
    calendar = sessions.sessions_between(date.fromisoformat(min(planned)), date.fromisoformat(max(planned)))
    missing = {d.isoformat() for d in calendar} - planned
    explanations = defaultdict(set)
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        for (payload,) in db.execute("SELECT payload FROM results WHERE json_extract(payload,'$.task_id')='adx-shadow'"):
            item = json.loads(payload)
            t = datetime.fromisoformat(item["started_at"])
            if t.date() < calendar[0] or t.date() > calendar[-1]:
                continue
            day = next((d.isoformat() for d in reversed(calendar) if sessions.session_close(d) < t), None)
            if day in missing:
                explanations[day].add(item["reason"])
    result = defaultdict(int)
    for day in missing:
        reasons = explanations[day]
        if not reasons:
            result["no_matching_receipt"] += 1
        elif len(reasons) > 1:
            result["multiple_reasons"] += 1
        else:
            result[next(iter(reasons))] += 1
    return dict(result)


def audit(root):
    evidence = ledger(root / "state.sqlite3")
    plans, settlements = [decode(evidence[k]) for k in ("plans", "settlements")]
    grouped, missing = continuity(plans, settlements, evidence["incidents"])
    inputs = captures(root, plans)
    reports = []
    for key, segment in sorted(grouped.items()):
        previous = {}
        transitions = dict(adx=0, arc=0)
        for prior, current in zip(segment, segment[1:]):
            day = current["date"]
            saved = settlements[day]
            require(saved["input_hash"] == current["input_hash"], "Different settlement capture")
            prices = load_prices(inputs[day], prior["date"], day)
            settle(prior, saved, previous, prices)
            for name in transitions:
                left, right = prior["targets"][name], current["targets"][name]
                transitions[name] += int(left["regime"] != right["regime"])
                require(right["execution_route"] == left["route"], "Unexpected route timing")
            previous = saved["accounts"]
        reports.append(dict(segment=key, first=segment[0]["date"], last=segment[-1]["date"],
                            preceding_gap=missing.get(segment[0]["date"], 0), plans=len(segment),
                            settlements=len(segment) - 1, switches=transitions))
    last = reports[-1]
    return {"segments": reports, "missing_sessions": sum(missing.values()),
            "gap_receipts": receipt_coverage(root.parents[1] / "scheduled-mail/private/outbox.sqlite3", set(plans)),
            "verified_captures": len(inputs), "verified_settlements": len(settlements),
            "review_ready": (last["settlements"] >= POLICY["minimum_sessions"] and
                             last["switches"]["adx"] >= POLICY["minimum_switches"]),
            "policy": POLICY_HASH, "ledger": LEDGER, "orders_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    print(json.dumps(audit(parser.parse_args().root), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
