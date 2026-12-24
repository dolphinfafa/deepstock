#!/usr/bin/env python3
"""Generate a review-only defensive ETF plan; never connects to a broker."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from deepstock.data.store import read_clean_csv, read_clean_json, complete_panel, report_json

from deepstock.paper_plan import create_defensive_etf_plan
from deepstock.us_observation_clock import require_current_session


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", required=True)
    parser.add_argument("--output", default="artifacts/paper/defensive-etf/latest.json")
    parser.add_argument("--kill-switch", action="store_true")
    parser.add_argument("--require-current", action="store_true")
    args = parser.parse_args()

    raw = read_clean_csv(args.prices)
    raw["date"] = pd.to_datetime(raw["date"])
    prices = (
        raw.pivot(index="date", columns="symbol", values="adjusted_close")
        .sort_index()

    )
    prices = complete_panel(prices)
    plan = create_defensive_etf_plan(prices, kill_switch=args.kill_switch)
    if args.require_current:
        require_current_session(plan["data_date"])
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report_json(plan, indent=2, sort_keys=True), encoding="utf-8")
    print(report_json(plan, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
