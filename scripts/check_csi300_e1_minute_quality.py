"""Measure the remaining registered E1 minute admission checks on Windows."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path

from deepstock.research_control import guard_research_cli

import numpy as np
import pandas as pd

from deepstock.data.qmt import BOUNDARY
from deepstock.data.qmt_runtime import capture, verify_receipt
from deepstock.data.store import ROOT, digest, write_json
from scripts.rerun_clean_research import capture_code_provenance
from scripts.run_csi300_auction_falsification import REGISTRATION, registration

BAR_FIELDS = ["open", "high", "low", "close", "volume", "amount"]


def sample_dates(frame, symbols, size, seed):
    normalized = pd.to_datetime(frame.time, unit="ms", utc=True).dt.tz_convert("Asia/Shanghai")
    coverage = frame.assign(day=normalized.dt.strftime("%Y-%m-%d")).groupby("day").symbol.nunique()
    dates = coverage[coverage.eq(len(symbols))].index.tolist()
    return sorted(np.random.default_rng(seed).choice(dates, size=size, replace=False).tolist())


def minute_quality(frame, day, members):
    stamps = pd.to_datetime(frame.time, unit="ms", utc=True).dt.tz_convert("Asia/Shanghai")
    label = pd.Timestamp(day + " 09:31", tz="Asia/Shanghai")
    exact = frame.loc[stamps.eq(label)].copy()
    exact = exact.loc[~exact.symbol.duplicated(keep=False) & exact.symbol.isin(members)]
    values = exact[BAR_FIELDS].apply(pd.to_numeric, errors="coerce")
    valid = (np.isfinite(values).all(axis=1) & values.gt(0).all(axis=1) &
             values.low.le(values[["open", "close"]].min(axis=1)) &
             values.high.ge(values[["open", "close"]].max(axis=1)))
    rows = values.loc[valid]
    within = (rows.amount / (rows.volume * 100)).between(rows.low, rows.high)
    return {"expected_members": len(members), "structurally_valid_0931": len(rows),
            "exact_0931_coverage": int(within.sum()) / len(members),
            "vwap_in_range": int(within.sum())}


def capture_day(day, members):
    folder, outcome = capture(ROOT, members, date.fromisoformat(day), timeout=180)
    if outcome["status"] != "complete" or not outcome.get("local_port_released"):
        raise RuntimeError(f"Native capture incomplete for {day} ({folder.name})")
    verify_receipt(folder, digest(folder / "request.json"))
    path = folder / "minute.csv.gz"
    data = pd.read_csv(path)
    evidence = {"capture_run": folder.name, "capture_sha256": digest(path),
                "request_sha256": digest(folder / "request.json"),
                "receipt_sha256": digest(folder / "receipt.json")}
    return data, evidence


def run(depth_path, source_path, membership_path, output):
    cfg = registration()
    reg_hash = digest(REGISTRATION)
    depth, source, membership = [json.loads(path.read_text(encoding="utf-8"))
                                 for path in (depth_path, source_path, membership_path)]
    if (depth["registration_sha256"] != reg_hash or source["registration_sha256"] != reg_hash
            or depth["depth_gate"] != "pass" or source["qmt_auction_gate"] != "pass"
            or source["depth_sha256"] != digest(depth_path)):
        raise ValueError("Verified E1 depth and auction source results required")
    stage = cfg["stage_a"]
    raw_path = ROOT / "artifacts/qmt-vip" / depth["capture_run"] / "minute.csv.gz"
    if digest(raw_path) != depth["capture_sha256"]:
        raise ValueError("The retained depth capture changed")
    dates = sample_dates(pd.read_csv(raw_path, usecols=["symbol", "time"]),
                         cfg["depth"]["symbols"], stage["coverage_dates"], stage["seed"])
    if sorted(membership) != dates:
        raise ValueError("Membership does not cover the registered deterministic sample")
    code = capture_code_provenance()
    if code["tracked_dirty"]:
        raise ValueError("Clean committed source required")
    output.mkdir(parents=True, exist_ok=False)
    rows = []
    # First and last sampled dates are repeated in independently created homes.
    repeat_dates = (dates[0], dates[-1])
    repeats = []
    for day in dates:
        item = membership[day]
        members = item["members"]
        if len(members) != 300 or len(set(members)) != 300 or item["snapshot_date"] >= day:
            raise ValueError("Expected a strictly earlier full index snapshot")
        frame, evidence = capture_day(day, members)
        row = {"date": day, "snapshot_date": item["snapshot_date"], **minute_quality(frame, day, members), **evidence}
        rows.append(row)
        print(json.dumps(row), flush=True)
        if day in repeat_dates:
            repeated, evidence = capture_day(day, members)
            order = ["symbol", "time"]
            same = frame.sort_values(order).reset_index(drop=True).equals(repeated.sort_values(order).reset_index(drop=True))
            repeats.append({"date": day, "identical_values": same, **evidence})
    structurally_valid = sum(row["structurally_valid_0931"] for row in rows)
    vwap_fraction = sum(row["vwap_in_range"] for row in rows) / structurally_valid if structurally_valid else 0
    gates = {
        "coverage_all_dates": all(row["exact_0931_coverage"] >= stage["minimum_member_coverage"] for row in rows),
        "vwap_valid_fraction": vwap_fraction >= stage["minimum_vwap_valid_fraction"],
        "fresh_data_home_repeatability": all(row["identical_values"] for row in repeats),
    }
    value = {"experiment_id": cfg["experiment_id"], "phase": "stage_a_minute_quality",
             "registration_sha256": reg_hash, "code_provenance": code,
             "depth_sha256": digest(depth_path), "auction_source_sha256": digest(source_path),
             "membership_sha256": digest(membership_path), "dates": rows,
             "repeatability": repeats, "vwap_valid_fraction": vwap_fraction, "gates": gates,
             "native_boundary": BOUNDARY, "volume_unit": "lots x 100 shares", "amount_unit": "CNY",
             "maximum_symbols_in_successful_request": max(row["expected_members"] for row in rows),
             "rolling_plan": "At most 300 distinct symbols in one request and one data home; no concurrent logins. Each sample uses only the latest strictly prior point-in-time membership.",
             "status": "minute_quality_passed" if all(gates.values()) else "minute_quality_failed"}
    write_json(output / "minute-quality.json", value)
    print(json.dumps({k: value[k] for k in ("status", "gates", "vwap_valid_fraction")}), flush=True)


def main():
    guard_research_cli("csi300_opening_auction")
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("depth", "auction-source", "membership", "output-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.depth, args.auction_source, args.membership, args.output_dir)


if __name__ == "__main__":
    main()
