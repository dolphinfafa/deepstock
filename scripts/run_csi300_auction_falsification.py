"""Locked E1 auction falsification: supervised QMT depth admission phase."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path

from deepstock.research_control import guard_research_cli

import pandas as pd
import numpy as np

from deepstock.data.qmt_runtime import capture, verify_receipt
from deepstock.data.store import ROOT, digest, write_json
from scripts.rerun_clean_research import capture_code_provenance

REGISTRATION = ROOT / "config/csi300_auction_falsification_v1.json"
REGISTRATION_SEMANTIC_SHA256 = "6ec75b6b2ab08cbda36e5d21dbaf707ab246595bd7850cc0c5330b2c5db2f4c0"


def registration():
    cfg = json.loads(REGISTRATION.read_text(encoding="utf-8"))
    canonical = json.dumps(cfg, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    if hashlib.sha256(canonical).hexdigest() != REGISTRATION_SEMANTIC_SHA256:
        raise ValueError("Locked E1 registration changed")
    return cfg


def depth_summary(frame, spec):
    """Count actual returned unpadded session dates and valid first minutes."""
    cols = {"symbol", "time", "open", "high", "low", "close", "volume", "amount"}
    if cols.difference(frame):
        raise ValueError("Native minute response lacks required fields")
    if set(frame.symbol).difference(spec["symbols"]):
        raise ValueError("Native response returned an unexpected symbol")
    stamps = pd.to_datetime(pd.to_numeric(frame.time, errors="raise"), unit="ms", utc=True).dt.tz_convert("Asia/Shanghai")
    days = stamps.dt.strftime("%Y-%m-%d")
    if stamps.isna().any() or not days.between(spec["start"], spec["end"]).all() or (stamps.dt.dayofweek >= 5).any():
        raise ValueError("Returned dates fall outside requested weekdays")
    exact = stamps.dt.strftime("%H:%M:%S.%f").eq("09:31:00.000000")
    values = frame[["open", "high", "low", "close", "volume", "amount"]].apply(pd.to_numeric, errors="coerce")
    positive = np.isfinite(values).all(axis=1) & values.gt(0).all(axis=1)
    vwap = values.amount / (values.volume * 100)
    valid = (positive & values.low.le(values[["open", "close"]].min(axis=1)) &
             values.high.ge(values[["open", "close"]].max(axis=1)) &
             vwap.between(values.low, values.high))
    duplicate = frame.duplicated(["symbol", "time"], keep=False)
    results, common_observed, common_valid = {}, None, None
    for code in spec["symbols"]:
        selected = frame.symbol.eq(code)
        observed = set(days[selected])
        valid_minutes = set(days[selected & exact & valid & ~duplicate])
        common_observed = observed if common_observed is None else common_observed & observed
        common_valid = valid_minutes if common_valid is None else common_valid & valid_minutes
        results[code] = {"earliest_returned_date": min(observed, default=None),
                         "latest_returned_date": max(observed, default=None),
                         "returned_sessions": len(observed),
                         "exact_valid_0931_sessions": len(valid_minutes)}
    common_count = len(common_observed or set())
    # A successful native request with insufficient actual returned history
    # is definitive for the locked depth gate. Remaining quality tests still
    # need to run before the whole Stage A can pass.
    return {"symbols": results, "common_returned_sessions": common_count,
            "common_exact_valid_0931_sessions": len(common_valid or set()),
            "minimum_sessions": spec["minimum_sessions"],
            "depth_gate": "pass" if common_count >= spec["minimum_sessions"] else "fail"}


def stage_a(output):
    cfg = registration()
    code = capture_code_provenance()
    if code["tracked_dirty"]:
        raise ValueError("Run E1 only from clean committed source")
    output.mkdir(parents=True, exist_ok=False)
    spec = cfg["depth"]
    value = {"experiment_id": cfg["experiment_id"], "phase": "stage_a_depth",
             "registration_sha256": digest(REGISTRATION), "registration_semantic_sha256": REGISTRATION_SEMANTIC_SHA256,
             "code_provenance": code, "started_at_utc": datetime.now(timezone.utc).isoformat(),
             "paper_authorized": False, "live_authorized": False}
    run, result = capture(ROOT, spec["symbols"], date.fromisoformat(spec["end"]),
                          history_start=date.fromisoformat(spec["start"]), timeout=spec["timeout_seconds"])
    value.update(capture_run=run.name, capture_status=result["status"], local_port_released=result.get("local_port_released"))
    if result["status"] != "complete" or not result.get("local_port_released"):
        value.update(status="probe_failed", error_type=result.get("error_type"))
    else:
        receipt = verify_receipt(run, digest(run / "request.json"))
        evidence = run / "minute.csv.gz"
        frame = pd.read_csv(evidence)
        value.update(depth_summary(frame, spec), capture_sha256=digest(evidence),
                     request_sha256=digest(run / "request.json"),
                     receipt_sha256=digest(run / "receipt.json"), operations=receipt["operations"])
        value["status"] = "depth_failed" if value["depth_gate"] == "fail" else "depth_passed_other_checks_pending"
    value["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(output / "stage-a.json", value)
    print(json.dumps(value), flush=True)


def decide(depth_path, output):
    cfg = registration()
    evidence = json.loads(depth_path.read_text(encoding="utf-8"))
    if evidence.get("experiment_id") != cfg["experiment_id"] or evidence.get("registration_sha256") != digest(REGISTRATION):
        raise ValueError("Depth result does not belong to this registration")
    status = evidence["status"]
    if status != "depth_failed":
        raise ValueError("Cannot retire on a technical probe failure or an incomplete passing Stage A")
    if evidence.get("depth_gate") != "fail" or evidence["common_returned_sessions"] >= cfg["depth"]["minimum_sessions"]:
        raise ValueError("Depth failure does not match the locked gate")
    output.mkdir(parents=True, exist_ok=False)
    result = {"experiment_id": cfg["experiment_id"], "decision": "retire",
              "reason": "Available native history fails the locked 500-session depth gate",
              "registration_sha256": digest(REGISTRATION), "stage_a_sha256": digest(depth_path),
              "replay_status": "not_run_stage_a_failed", "paper_authorized": False, "live_authorized": False}
    write_json(output / "decision.json", result)
    print(json.dumps(result), flush=True)


def main():
    guard_research_cli("csi300_opening_auction")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("stage-a")
    a.add_argument("--output-dir", type=Path, required=True)
    d = sub.add_parser("decide")
    d.add_argument("--stage-a", type=Path, required=True)
    d.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "stage-a":
        stage_a(args.output_dir)
    else:
        decide(args.stage_a, args.output_dir)


if __name__ == "__main__":
    main()
