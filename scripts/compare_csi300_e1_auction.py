"""Check the locked E1 QMT auction replacement against retained Tushare overlap."""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path

from deepstock.research_control import guard_research_cli

import numpy as np
import pandas as pd

from deepstock.data.qmt_runtime import capture, verify_receipt
from deepstock.data.store import ROOT, digest, write_json
from scripts.rerun_clean_research import capture_code_provenance
from scripts.run_csi300_auction_falsification import REGISTRATION, REGISTRATION_SEMANTIC_SHA256, registration

OVERLAP_DATES = ("2026-08-14", "2026-08-26", "2026-09-23")
# Provider volume is in 100-share lots. Allow up to one lot of rounding.
PRICE_TOLERANCE_CNY = 0.01
VOLUME_TOLERANCE_SHARES = 100


def compare_day(raw, reference, day):
    timestamps = pd.to_datetime(raw["time"], unit="ms", utc=True, errors="raise").dt.tz_convert("Asia/Shanghai")
    selected = timestamps.eq(pd.Timestamp(day + " 09:30:00", tz="Asia/Shanghai"))
    quotes = raw.loc[selected, ["symbol", "close", "volume"]].copy()
    quotes = quotes.loc[~quotes["symbol"].duplicated(keep=False)]
    quotes["shares"] = quotes.pop("volume") * 100
    matched = reference.merge(quotes, on="symbol", validate="one_to_one")
    valid = np.isfinite(matched[["close", "shares"]]).all(axis=1) & matched.close.gt(0) & matched.shares.gt(0)
    eligible = matched.loc[valid]
    return {
        "reference_rows": len(reference),
        "matched_rows": len(eligible),
        "price_matches": int(eligible.close.sub(eligible.price).abs().le(PRICE_TOLERANCE_CNY + 1e-10).sum()),
        "volume_matches": int(eligible.shares.sub(eligible.vol).abs().le(VOLUME_TOLERANCE_SHARES + 1e-10).sum()),
    }


def run(reference_path, depth_path, output):
    cfg = registration()
    source = json.loads(reference_path.read_text(encoding="utf-8"))
    samples = source["samples"]
    depth = json.loads(depth_path.read_text(encoding="utf-8"))
    if depth["registration_semantic_sha256"] != REGISTRATION_SEMANTIC_SHA256 or depth["depth_gate"] != "pass":
        raise ValueError("A verified passing E1 depth result is required")
    if tuple(samples) != OVERLAP_DATES or source["earliest_archive_date"] <= "2024-01-02":
        raise ValueError("Fixed overlap sample and documented historical Tushare coverage shortfall required")
    code = capture_code_provenance()
    if code["tracked_dirty"]:
        raise ValueError("Clean committed source required")
    output.mkdir(parents=True, exist_ok=False)
    days = []
    for day, sample in samples.items():
        members = sample["members"]
        ref = pd.DataFrame(sample["reference"])
        if len(members) != 300 or len(set(members)) != 300 or len(ref) < 285:
            raise ValueError("Comparable overlap requires the full point-in-time universe and at least 95% Tushare reference")
        if not set(ref.symbol).issubset(members) or not np.isfinite(ref[["price", "vol"]]).all().all() or not ref[["price", "vol"]].gt(0).all().all():
            raise ValueError("Malformed auction reference")
        print(json.dumps({"capturing": day, "requested_symbols": len(members)}), flush=True)
        folder, outcome = capture(ROOT, members, date.fromisoformat(day), timeout=180)
        if outcome["status"] != "complete" or not outcome.get("local_port_released"):
            write_json(output / "auction-source.json", {
                "experiment_id": cfg["experiment_id"], "registration_sha256": digest(REGISTRATION),
                "status": "probe_failed", "date": day, "capture_run": folder.name,
                "code_provenance": code, "error_type": outcome.get("error_type"),
            })
            return
        verify_receipt(folder, digest(folder / "request.json"))
        raw = folder / "minute.csv.gz"
        row = compare_day(pd.read_csv(raw), ref, day)
        days.append({"date": day, **row, "capture_run": folder.name, "capture_sha256": digest(raw),
                     "request_sha256": digest(folder / "request.json"), "receipt_sha256": digest(folder / "receipt.json")})
        print(json.dumps({"date": day, **row}), flush=True)
    totals = {k: sum(row[k] for row in days)
              for k in ("reference_rows", "matched_rows", "price_matches", "volume_matches")}
    minimum = cfg["stage_a"]
    price_match = totals["price_matches"] / totals["matched_rows"] if totals["matched_rows"] else None
    volume_match = totals["volume_matches"] / totals["matched_rows"] if totals["matched_rows"] else None
    if any(row["matched_rows"] < .9 * row["reference_rows"] for row in days):
        gate = "insufficient_overlap"
    elif price_match < minimum["auction_price_match"] or volume_match < minimum["auction_volume_match"]:
        gate = "fail"
    else:
        gate = "pass"
    value = {"experiment_id": cfg["experiment_id"], "phase": "stage_a_auction_source",
             "registration_sha256": digest(REGISTRATION), "registration_semantic_sha256": REGISTRATION_SEMANTIC_SHA256,
             "code_provenance": code, "depth_sha256": digest(depth_path), "reference_sha256": digest(reference_path),
             "historical_tushare_gate": "fail", "earliest_retained_tushare_auction_date": source["earliest_archive_date"],
             "qmt_auction_gate": gate, "totals": totals, "price_match_fraction": price_match, "volume_match_fraction": volume_match,
             "price_tolerance_cny": PRICE_TOLERANCE_CNY, "volume_tolerance_shares": VOLUME_TOLERANCE_SHARES,
             "days": days, "paper_authorized": False, "live_authorized": False}
    write_json(output / "auction-source.json", value)
    print(json.dumps(value), flush=True)


def main():
    guard_research_cli("csi300_opening_auction")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--depth", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    run(args.reference, args.depth, args.output_dir)


if __name__ == "__main__":
    main()
