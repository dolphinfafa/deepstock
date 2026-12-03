#!/usr/bin/env python3
"""Run all preregistered ETF afternoon-momentum paths/costs, or report data blockers."""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
from deepstock.data.store import read_clean_csv

from deepstock.strategies.cn.tail_momentum import MARKET, PATHS, STRATEGY_ID, VERSION, cost_cases, prepare_sessions, run_tail_momentum, summarize, walk_forward
from deepstock.research_control import research_pause


ROOT = Path(__file__).resolve().parents[2]


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def verify_input(root: Path) -> tuple[pd.DataFrame, pd.DatetimeIndex, pd.DataFrame, dict]:
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    contract = {"data_kind": "market", "interval_minutes": 1, "timestamp_convention": "end", "timezone": "Asia/Shanghai", "adjustment": "none", "volume_unit": "shares", "amount_unit": "CNY"}
    if any(manifest.get(key) != value for key, value in contract.items()):
        raise ValueError("Minute provenance/units differ from the fixed data contract")
    if not manifest.get("provider") or "synthetic" in str(manifest["provider"]).lower():
        raise ValueError("A real provider is required; synthetic tests are not research results")
    for name in ("minutes.csv.gz", "calendar.csv"):
        actual = hashlib.sha256((root / name).read_bytes()).hexdigest()
        if manifest.get("sha256", {}).get(name) != actual:
            raise ValueError(f"Input checksum mismatch: {name}")
    bars = read_clean_csv(root / "minutes.csv.gz")
    calendar = pd.DatetimeIndex(pd.to_datetime(read_clean_csv(root / "calendar.csv")["date"]))
    dividends = pd.DataFrame(columns=["ex_date", "pay_date", "cash_per_share"])
    if manifest.get("corporate_action_status") == "cash_dividends_audited_no_splits":
        path = root / "dividends.csv"
        if manifest.get("sha256", {}).get(path.name) != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError("Dividend file checksum mismatch")
        dividends = read_clean_csv(path)
    elif manifest.get("corporate_action_status") != "price_only_unverified":
        raise ValueError("Corporate actions must be audited or explicitly price-only/unverified")
    return bars, calendar, dividends, manifest


def format_report(report: dict) -> str:
    common = (
        "# A-share ETF Afternoon Momentum T+1 · Independent research\n\n"
        "Primary signal: a positive 13:30–14:00 return. Wait one minute after the signal, then enter. Sell in the first minute of the following session.\n\n"
        "Execution uses conservative fills. The exact 14:00 close and next opening price are not assumed.\n\n"
        "Capital is CNY 100,000, in 100-share lots, without leverage. Fills are capped at 1% of minute volume and positions observe T+1.\n\n"
        "Primary cost uses 2.5 bp commission per side (CNY 5 minimum) and 2.5 bp slippage, or a nominal 10 bp round trip. Also show 6 and 20 bp and the idealized 1 bp video case.\n\n"
    )
    if report["status"] == "blocked_data":
        return common + (
            "## Data blocked: No backtest on real quotes\n\n" + report["reason"] + "\n\n"
            "Market backtesting requires actual minute quotes. Public video returns, daily bars, coarser bars, and synthetic data are excluded.\n\n"
            "## Next steps\n\n"
            "Provide authorized unadjusted one-minute OHLCV and turnover for 510300.SH, the trading calendar, and dividend and unit-change records, "
            "or explicitly enable ETF minute access before downloading and backtesting. Keep existing permissions and auction-stock minute quotas intact.\n"
        )
    text = common + f"Actual data: {report['data_start']} — {report['data_end']}, {report['sessions']} trading sessions.\n\n"
    text += f"Evidence stage: {report['evidence_stage']} · Corporate-action basis: {report['corporate_action_status']}.\n\n"
    if report['sessions'] < 756:
        text += "**Short-sample workflow check only: fewer than 756 trading sessions and zero fixed walk-forward windows. Strategy validity remains unverified.**\n\n"
    text += "| Path | Cost model | Net return | Matched-window benchmark | Difference (percentage points) | Sharpe | Maximum drawdown | Completed trades |\n|---|---|---:|---:|---:|---:|---:|---:|\n"
    for case in report["cases"]:
        s, b = case["summary"], case["matched_benchmark"]
        sharpe = f"{s['sharpe_ratio']:.2f}" if s["sharpe_ratio"] is not None else "—"
        text += f"|{case['path']}|{case['cost_case']}|{s['total_return']:.2%}|{b['total_return']:.2%}|{(s['total_return'] - b['total_return']) * 100:.2f}|{sharpe}|{s['maximum_drawdown']:.2%}|{s['completed_trades']}|\n"
    text += "\n## Execution and cost audit (primary costs)\n\n| Path | Commission (CNY) | Slippage (CNY) | Turnover multiple | Blocked entries | Delayed exit days | Open units |\n|---|---:|---:|---:|---:|---:|---:|\n"
    for case in report["cases"]:
        if case["cost_case"] == "primary_10bp":
            s = case["summary"]
            text += f"|{case['path']}|{s['commission_cny']:.2f}|{s['slippage_cny']:.2f}|{s['total_turnover']:.2f}|{s['blocked_entries']}|{s['delayed_exit_sessions']}|{s['unclosed_shares']}|\n"
    text += "\n## Continuous buy-and-hold benchmark\n\nEnters at the 09:31 bar on the first sample day and stays invested through the end. The 1% participation limit and 100-share lot size can reduce deployed capital below CNY 100,000.\n\n| Cost model | Net buy-and-hold return | Maximum drawdown | Average closing exposure |\n|---|---:|---:|---:|\n"
    for case in report["cases"]:
        if case["path"] == PATHS[0]:
            b = case["full_buy_hold"]
            text += f"|{case['cost_case']}|{b['total_return']:.2%}|{b['maximum_drawdown']:.2%}|{b['average_exposure']:.2%}|\n"
    text += (
        "\nThe idealized 1 bp case omits minimum commissions and slippage. Broker costs are reported separately. "
        "All candidates are shown. Annualization and Sharpe scale the short sample and do not establish durable returns.\n\n"
        "Unverified dividends limit the analysis to price returns. Total returns and strategy admission remain unverified. "
        "Public video periods are excluded from independent OOS evidence. Automated orders remain disabled.\n\n"
        "## Next steps\n\nCheck complete long history, multiple market regimes, fixed rolling windows, realistic costs, and execution delays. "
        "Collect more history or corporate-action data if needed, and keep parameter selection independent of current results.\n"
    )
    return text


def run_research(input_root: Path, output: Path) -> dict:
    now = datetime.now(timezone.utc)
    cases = cost_cases()
    config = {"version": VERSION, "paths": list(PATHS), "cost_cases": {key: asdict(value) for key, value in cases.items()}}
    report = {"strategy_id": STRATEGY_ID, "market": MARKET, "version": VERSION, "as_of_date": now.astimezone(ZoneInfo("Asia/Shanghai")).date().isoformat(),
              "recorded_at_utc": now.isoformat(), "config": config,
              "config_hash": hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
              "execution_status": "research_only_no_orders", "oos_parameter_selection_prohibited": True}
    try:
        bars, calendar, dividends, manifest = verify_input(input_root)
        sessions = prepare_sessions(bars, calendar)
    except (FileNotFoundError, ValueError, KeyError) as error:
        access_path = input_root / "access-report.json"
        access = json.loads(access_path.read_text(encoding="utf-8")) if access_path.exists() else {}
        reason = (access.get("reason") if isinstance(error, FileNotFoundError) else None) or str(error)
        report.update(status="blocked_data", reason=reason, access=access, cases=[])
        output.mkdir(parents=True, exist_ok=True)
        write_json(output / "research.json", report)
        (output / "report.md").write_text(format_report(report), encoding="utf-8")
        return report
    output.mkdir(parents=True, exist_ok=True)
    records = []
    for cost_name, cost in cases.items():
        buy_hold = run_tail_momentum(sessions, "buy_hold", cost, dividends=dividends)
        for path in PATHS:
            strategy = run_tail_momentum(sessions, path, cost, dividends=dividends)
            benchmark = run_tail_momentum(sessions, path, cost, always_enter=True, dividends=dividends)
            prefix = f"{path}-{cost_name}"
            strategy.daily.to_csv(output / f"{prefix}-daily.csv", index_label="date")
            strategy.trades.to_csv(output / f"{prefix}-trades.csv", index=False)
            benchmark.daily.to_csv(output / f"{prefix}-benchmark.csv", index_label="date")
            windows = walk_forward(strategy.daily)
            fixed = {}
            for name, start, end in (("pre_video_diagnostic", "2021-01-04", "2025-08-15"),
                                     ("published_video_sample", "2025-08-18", "2026-08-14"),
                                     ("post_video_diagnostic", "2026-08-20", "2026-10-05")):
                segment = strategy.daily.loc[start:end]
                if len(segment):
                    fixed[name] = {"strategy": summarize(segment), "matched_benchmark": summarize(benchmark.daily.loc[segment.index]), "genuine_prospective": False}
            records.append({"path": path, "cost_case": cost_name, "summary": strategy.summary,
                            "matched_benchmark": benchmark.summary, "full_buy_hold": buy_hold.summary,
                            "excess_percentage_points": (strategy.summary["total_return"] - benchmark.summary["total_return"]) * 100,
                            "walk_forward": windows, "fixed_periods": fixed})
    report.update(status="complete", data_start=sessions.index[0].date().isoformat(), data_end=sessions.index[-1].date().isoformat(),
                  sessions=len(sessions), evidence_stage="long_history_diagnostic" if len(sessions) >= 756 else "short_sample_pilot_not_validated",
                  corporate_action_status=manifest["corporate_action_status"], input_manifest=manifest, cases=records)
    write_json(output / "research.json", report)
    (output / "report.md").write_text(format_report(report), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "artifacts/research/cn-etf-tail-momentum/data")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/research/cn-etf-tail-momentum/latest")
    args = parser.parse_args()
    paused = research_pause(STRATEGY_ID, ROOT)
    if paused:
        print(json.dumps(paused, ensure_ascii=False))
        return
    report = run_research(args.input_dir, args.output_dir)
    print(json.dumps({key: report.get(key) for key in ("strategy_id", "status", "reason", "data_start", "data_end", "sessions", "evidence_stage")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
