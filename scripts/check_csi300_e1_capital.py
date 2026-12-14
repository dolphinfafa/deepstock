"""One registered read-only Capital attempt with independent fresh-home repeat."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path

from deepstock.research_control import guard_research_cli

import numpy as np
import pandas as pd

from deepstock.data.qmt_runtime import capture, verify_receipt
from deepstock.data.store import ROOT, digest, write_json
from scripts.rerun_clean_research import capture_code_provenance

ADDENDUM = ROOT / "config/csi300_auction_e1_input_addendum_v1.json"
ADDENDUM_HASH = "c1da8a53e53613674e7a69b40c29c8fef3de139818ceeeb35325990a2adf6ae4"
ADDENDUM_CANONICAL_HASH = "7a184194fdeb18f5fc9f9aa8cb09f495c6f94974b94d59bb8293f15903268eec"
VOLUME_HASH = "0d8dd859a1a545b11e87978fd47f2fda6ba587aad0af564e9f1adf3c94bb1ce4"
REFERENCE_HASH = "91642908ebd883f693e74889ee9d1a629ea3ad9b4f58816d4f6b5b3f7eac52e6"
ATTEMPT_DIR = ROOT / "artifacts/research/csi300-auction-falsification/20261206-e1-capital"


def raw_date(value):
    """Pinned SDK raw Capital dates are epoch milliseconds, without imputation."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value) or value <= 0:
        return None
    try:
        stamp = pd.to_datetime(value, unit="ms", utc=True).tz_convert("Asia/Shanghai")
    except (ValueError, OverflowError):
        return None
    day = stamp.date()
    return day if date(1990, 1, 1) <= day <= date(2026, 11, 30) else None


def compare_capital(primary, repeat, reference, spec):
    symbols = reference["symbols"]
    expected = set(symbols)
    if set(primary) != expected or set(repeat) != expected:
        raise ValueError("Capital response keys differ from the registered universe")
    records = {}
    total = announced = ambiguous = 0
    for symbol, rows in primary.items():
        state = []
        for row in rows:
            shares = row.get("circulating_capital")
            if not isinstance(shares, (int, float)) or isinstance(shares, bool) or not np.isfinite(shares) or shares <= 0:
                continue
            total += 1
            ann = raw_date(row.get("m_anntime"))
            effective = raw_date(row.get("m_timetag"))
            if ann is not None:
                announced += 1
            if ann is not None and effective is not None:
                state.append((ann, effective, float(shares)))
        records[symbol] = sorted(set(state))
    matched = missing = 0
    for row in reference["reference"]:
        signal = date.fromisoformat(row["signal_date"])
        eligible = [v for v in records[row["symbol"]] if v[0] < signal and v[1] <= signal]
        if not eligible:
            missing += 1
            continue
        latest_announcement = max(v[0] for v in eligible)
        same = [v for v in eligible if v[0] == latest_announcement]
        latest_effective = max(v[1] for v in same)
        shares = {v[2] for v in same if v[1] == latest_effective}
        if len(shares) != 1:
            ambiguous += 1
            continue
        reference_shares = row["circulating_shares"]
        if abs(shares.pop() - reference_shares) / reference_shares <= spec["relative_error_max"]:
            matched += 1
    ref_count = len(reference["reference"])
    ann_fraction = announced / total if total else 0
    fraction = matched / ref_count
    # Raw record ordering can differ; compare complete values including nulls.
    def canonical(value):
        return {symbol: sorted(json.dumps(row, sort_keys=True, allow_nan=False) for row in rows)
                for symbol, rows in value.items()}
    repeat_identical = canonical(primary) == canonical(repeat)
    nonempty = sum(bool(rows) for rows in primary.values())
    gates = {"all_constituents_returned": nonempty == len(symbols),
             "announcement_date_fraction": ann_fraction >= spec["minimum_announcement_date_fraction"],
             "fresh_repeat_identical": repeat_identical,
             "circulating_shares_equivalence": fraction >= spec["minimum_match_fraction"]}
    return {"records_with_positive_shares": total, "records_with_announcement_date": announced,
            "announcement_date_fraction": ann_fraction, "nonempty_constituents": nonempty,
            "reference_rows": ref_count, "matched_rows": matched, "missing_prior_record": missing,
            "ambiguous_prior_record": ambiguous, "match_fraction": fraction,
            "fresh_repeat_identical": repeat_identical, "gates": gates}


def run(volume_path, reference_path, output):
    if os.name != "nt":
        raise ValueError("Capital attempt requires the native Windows node")
    # The Windows checkout may use CRLF. Verify the canonical registered JSON
    # rather than expecting the server's raw-byte hash.
    cfg = json.loads(ADDENDUM.read_text(encoding="utf-8"))
    volume = json.loads(volume_path.read_text(encoding="utf-8"))
    reference = json.loads(reference_path.read_text(encoding="utf-8"))
    canonical = json.dumps(cfg, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()
    if (hashlib.sha256(canonical).hexdigest() != ADDENDUM_CANONICAL_HASH
            or digest(volume_path) != VOLUME_HASH or digest(reference_path) != REFERENCE_HASH
            or volume["status"] != "pass" or volume["addendum_sha256"] != ADDENDUM_HASH
            or reference["volume_ratio_check_sha256"] != digest(volume_path)
            or len(reference["symbols"]) != cfg["capital"]["constituents"]
            or len(reference["reference"]) != cfg["capital"]["overlap_rows"]):
        raise ValueError("Verified offline gate and frozen reference required")
    if output.resolve() != ATTEMPT_DIR.resolve():
        raise ValueError("Use the registered one-attempt directory")
    code = capture_code_provenance()
    if code["tracked_dirty"]:
        raise ValueError("Clean committed code required")
    output.mkdir(parents=True, exist_ok=False)
    value = {"experiment_id": cfg["experiment_id"], "phase": "capital_probe",
             "code_provenance": code, "addendum_sha256": digest(ADDENDUM),
             "volume_ratio_sha256": digest(volume_path), "reference_sha256": digest(reference_path),
             "status": "started", "captures": [], "started_at_utc": datetime.now(timezone.utc).isoformat()}
    write_json(output / "attempt.json", value)
    results = []
    try:
        for label in ("initial", "fresh_repeat"):
            folder, outcome = capture(ROOT, reference["symbols"], date(2026, 11, 30), capital=True, timeout=300)
            evidence = {"label": label, "capture_run": folder.name, "status": outcome["status"],
                        "local_port_released": outcome.get("local_port_released")}
            value["captures"].append(evidence)
            write_json(output / "attempt.json", value)
            if outcome["status"] != "complete" or not outcome.get("local_port_released"):
                raise RuntimeError(f"Capital capture failed: {label}")
            verify_receipt(folder, digest(folder / "request.json"))
            path = folder / "capital.json"
            results.append(json.loads(path.read_text(encoding="utf-8")))
            evidence.update(sha256=digest(path), request_sha256=digest(folder / "request.json"),
                            receipt_sha256=digest(folder / "receipt.json"))
            write_json(output / "attempt.json", value)
        value.update(compare_capital(*results, reference, cfg["capital"]))
        value["status"] = "capital_data_passed_decision_equivalence_pending" if all(value["gates"].values()) else "fail"
    except Exception as error:
        value.update(status="fail", error_type=type(error).__name__)
    value["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    value["decision"] = "retire" if value["status"] == "fail" else "pending"
    write_json(output / "result.json", value)
    print(json.dumps(value), flush=True)


def main():
    guard_research_cli("csi300_opening_auction")
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("volume-ratio", "reference", "output-dir"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    run(args.volume_ratio, args.reference, args.output_dir)


if __name__ == "__main__":
    main()
