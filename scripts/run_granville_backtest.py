"""Fixed independent Granville comparisons; no optimizer, broker or winner selection."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import uuid

import exchange_calendars as xcals
import numpy as np
import pandas as pd

from deepstock.data.store import ROOT, digest, input_evidence, read_clean_csv, write_json
from deepstock.strategies.both.granville import VARIANTS, run_granville, summarize, walk_forward
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.rerun_clean_research import capture_code_provenance


def period_metrics(daily, split):
    return {name: summarize(part) for name, part in [("full", daily), ("pre_split", daily.loc[daily.index < pd.Timestamp(split)]),
            ("retrospective_holdout", daily.loc[split:])] if not part.empty}


def render_report(publication):
    cfg = publication["config"]
    lines = ["# Granville MA Swing: Independent US and A-share validation", "", publication["summary"], "",
             "This fixed quantitative proxy is inspired by the notes. The original three-average and key-candle rules are unpublished.",
             "Preregistered headline: **trend_pullback**. All candidates and cost cases are retained.",
             "All history predates registration. The period after 2021-08-23 is a retrospective diagnostic holdout. Paper and live trading are disabled.", "",
             "## Fixed rules and costs", "",
             "MA20/60/200 and ATR14. Close confirmation precedes next-open trading. Target initial exposure is 80% and can drift with prices.",
             "Ordinary exits require three sessions. The 8% close stop and day-seven time exit can occur sooner. Three-session cooldown after exit.",
             "Cash earns zero interest and positions carry through period end. Open holdings, pending exits, and dividend receivables remain in equity and ledgers.", "",
             "US: Norgate TOTALRETURN OHLC uses analytical fractional units and reflects economic total return. Real quotes, actual shares, and IBKR execution require separate validation.",
             "Per-side commission 2.5 bp (USD 1 minimum) plus 2.5 bp slippage. Stress slippage is 10 bp. Opening capacity is unverified without raw volume.",
             "CN: Use raw 510300 prices for fills and adjustment factors for indicators. Record cash dividends as receivable at ex-date and available after the close on payment date. Apply 100-share lots, T+1, and zero ETF stamp duty.",
             "Per-side commission 3 bp (CNY 5 minimum) plus 5 bp slippage. Stress slippage is 10 bp. Cap trading at 1% of prior-session volume and conservatively defer fills at opening limits.",
             "The A-share buy-and-hold benchmark receives dividends without automatic reinvestment. US total-return units use different accounting. Cross-market absolute equity is not comparable.", ""]
    for market, result in publication["market_results"].items():
        lines += [f"## {market} · {result['symbol']}", "", f"Data and evaluation period: {result['metrics']['start']} — {result['metrics']['end']} · {result['metrics']['trading_days']} trading sessions.", "",
                  "| Candidate / costs | Cumulative | Annualized | Sharpe | Max drawdown | Annual turnover | Expenses | Average exposure | Buys |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for case in result["cases"]:
            m = case["periods"]["full"]
            sharpe = "—" if m["sharpe_ratio"] is None else f"{m['sharpe_ratio']:.2f}"
            lines.append(f"|{case['variant']} / {case['cost_case']}|{m['total_return']:.2%}|{m['annualized_return']:.2%}|{sharpe}|{m['maximum_drawdown']:.2%}|{m['annualized_turnover']:.2f}|{m['commission'] + m['slippage']:.2f} {result['currency']}|{m['average_exposure']:.2%}|{m['entry_fills']}|")
        for cost, benchmarks in result["benchmarks"].items():
            for name, periods in benchmarks.items():
                m = periods["full"]
                lines.append(f"|{name} / {cost}|{m['total_return']:.2%}|{m['annualized_return']:.2%}|{m['sharpe_ratio']:.2f}|{m['maximum_drawdown']:.2%}|{m['annualized_turnover']:.2f}|{m['commission'] + m['slippage']:.2f} {result['currency']}|{m['average_exposure']:.2%}|{m['entry_fills']}|")
        lines += ["", "### Retrospective holdout: All fixed candidates", "", "| Candidate / costs | Period | Annualized | Drawdown | 100% benchmark annualized | 80% benchmark annualized |", "|---|---|---:|---:|---:|---:|"]
        for case in result["cases"]:
            m = case["periods"]["retrospective_holdout"]
            benchmarks = result["benchmarks"][case["cost_case"]]
            lines.append(f"|{case['variant']} / {case['cost_case']}|{m['start']} — {m['end']}|{m['annualized_return']:.2%}|{m['maximum_drawdown']:.2%}|{benchmarks['buy_hold_100']['retrospective_holdout']['annualized_return']:.2%}|{benchmarks['buy_hold_80']['retrospective_holdout']['annualized_return']:.2%}|")
        lines += ["", "### Fixed rolling diagnostics for all candidates", "", "504 historical sessions, 252 test sessions, and a 252-session step. Slice continuous equity without fitting parameters or resetting holdings. The shorter tail remains in full-history and holdout reports.", "",
                  "| Candidate / costs | Test period | Annualized | Drawdown | Benchmark annualized | Total cost ratios |", "|---|---|---:|---:|---:|---:|"]
        for case in result["cases"]:
            for w in case["walk_forward"]:
                lines.append(f"|{case['variant']} / {case['cost_case']}|{w['start']} — {w['end']}|{w['annualized_return']:.2%}|{w['maximum_drawdown']:.2%}|{w['benchmark']['annualized_return']:.2%}|{w['total_transaction_cost']:.2%}|")
        lines += ["", "### Headline diagnostics", "", json.dumps(result["diagnostics"], ensure_ascii=False), ""]
    lines += ["## Data, reproducibility, and next steps", "", f"Configuration SHA-256: `{publication['config_hash']}`.",
              f"Initial source state: `{json.dumps(publication['code_provenance'], ensure_ascii=False)}`. Source snapshot and hash are retained with the outputs.",
              f"Fixed input versions: {len(publication['data_versions'])}. Raw responses and cleaned snapshots are retained. Missing quotes remain unfilled. No minute endpoint was called.",
              "Review exposure, cash opportunity cost, negative windows, and slippage stress. Preregister new ETF or equity rules and samples. Keep current holdout results out of parameter selection.",
              "Data ends on 2026-09-29, before registration. Paper trading requires new evidence.",
              "Complete equity, fills, signals, and structured metrics are stored in this run directory. Historical outputs are retained."]
    return "\n".join(lines) + "\n"


def run(us_path: Path, cn_dir: Path, output: Path, config_path: Path):
    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    from deepstock.research_control import research_pause
    if research_pause(cfg["strategy_id"], ROOT):
        raise ValueError("ETF strategy research is paused")
    output.mkdir(parents=True, exist_ok=False)
    if tuple(cfg["variants"]) != VARIANTS or cfg["principal_variant"] != "trend_pullback" or cfg["paper_authorized"] or cfg["live_authorized"]:
        raise ValueError("Fixed candidate/execution boundary changed")
    code = capture_code_provenance()
    source_names = ["scripts/run_granville_backtest.py", "scripts/download_granville_cn_daily.py", "src/deepstock/strategies/both/granville.py",
                    "src/deepstock/data/store.py", "pyproject.toml"]
    code["source_file_hashes"] = {name: digest(ROOT / name) for name in source_names}
    (output / "source").mkdir()
    for name in source_names:
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    shutil.copyfile(config_path, output / "fixed_config.json")
    write_json(output / "start_provenance.json", code)
    us = read_clean_csv(us_path)
    us.index = pd.DatetimeIndex(pd.to_datetime(us.date))
    for field in ["open", "high", "low", "close"]:
        us[field] = us["adjusted_" + field]
    calendar_us = xcals.get_calendar("XNYS", start=str(us.index[0].date()), end=str(us.index[-1].date())).sessions.tz_localize(None)
    cn = read_clean_csv(cn_dir / "daily.csv")
    cn.index = pd.DatetimeIndex(pd.to_datetime(cn.date))
    dividends = read_clean_csv(cn_dir / "dividends.csv")
    calendar_cn = pd.DatetimeIndex(pd.to_datetime(read_clean_csv(cn_dir / "calendar.csv").date))
    publication = {"id": "granville-" + output.name, "strategy_id": cfg["strategy_id"], "status": "completed",
                   "as_of_date": datetime.now(timezone.utc).date().isoformat(), "data_start": cfg["evaluation_start"], "data_end": cfg["evaluation_end"],
                   "config": cfg, "config_hash": digest(config_path), "code_version": None, "code_provenance": code,
                   "summary": "Independent two-market ETF backtest with all three signal types and both cost models. Retrospective diagnostic only. Orders disabled.", "market_results": {},
                   "runtime": {"numpy": np.__version__, "pandas": pd.__version__}}
    for market, bars, calendar, div in [("US", us, calendar_us, None), ("CN", cn, calendar_cn, dividends)]:
        market_cfg = cfg["markets"][market]
        data = {"symbol": market_cfg["symbol"], "currency": market_cfg["currency"], "principal_variant": cfg["principal_variant"],
                "cost_basis": market_cfg, "evidence_scope": cfg["evidence_scope"], "cases": [], "benchmarks": {}}
        for stress in [False, True]:
            cost = "stress" if stress else "base"
            benchmark_daily = {}
            data["benchmarks"][cost] = {}
            for exposure in [1., .8]:
                name = f"buy_hold_{round(exposure * 100)}"
                result = run_granville(bars, calendar, cfg, market, "buy_hold", stress=stress, dividends=div, benchmark_exposure=exposure)
                benchmark_daily[name] = result.daily
                data["benchmarks"][cost][name] = period_metrics(result.daily, cfg["diagnostic_split"])
                result.daily.to_csv(output / f"{market}-{name}-{cost}-daily.csv")
                result.trades.to_csv(output / f"{market}-{name}-{cost}-trades.csv", index=False)
            for variant in VARIANTS:
                result = run_granville(bars, calendar, cfg, market, variant, stress=stress, dividends=div)
                for name in ["daily", "trades", "signals"]:
                    getattr(result, name).to_csv(output / f"{market}-{variant}-{cost}-{name}.csv", index=name != "trades")
                case = {"variant": variant, "cost_case": cost, "periods": period_metrics(result.daily, cfg["diagnostic_split"]),
                        "walk_forward": walk_forward(result.daily, benchmark_daily["buy_hold_100"], cfg["walk_forward"])}
                data["cases"].append(case)
                if variant == cfg["principal_variant"] and not stress:
                    data["metrics"] = case["periods"]["full"]
                    data["holdout"] = case["periods"]["retrospective_holdout"]
                    data["benchmark_metrics"] = data["benchmarks"][cost]["buy_hold_100"]["full"]
                    data["matched_benchmark_metrics"] = data["benchmarks"][cost]["buy_hold_80"]["full"]
                    data["diagnostics"] = {"walk_forward_windows": len(case["walk_forward"]), "negative_windows": sum(w["total_return"] < 0 for w in case["walk_forward"]),
                                           "worst_window_return": min(w["total_return"] for w in case["walk_forward"]),
                                           "maximum_holding_sessions": int(result.daily.held_sessions.max()),
                                           "pending_action_at_end": result.daily.pending_action.iloc[-1],
                                           "cash_fraction_of_sessions": float(result.daily.quantity.eq(0).mean())}
        publication["market_results"][market] = data
    refs = input_evidence()["data_versions"]
    upstream = json.loads((cn_dir / "manifest.json").read_text())["data_versions"]
    publication["data_versions"] = list({r["version"]: r for r in [*upstream, *refs]}.values())
    publication["input_exclusions"] = input_evidence()["input_exclusions"]
    publication["artifact_hashes"] = {p.name: digest(p) for p in output.glob("*.csv")}
    publication["report_md"] = render_report(publication)
    (output / "report.md").write_text(publication["report_md"], encoding="utf-8")
    write_json(output / "publication.json", publication)
    return {"status": "completed", "folder": str(output), "markets": {m: r["metrics"] for m, r in publication["market_results"].items()}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--us-prices", type=Path, default=ROOT / "artifacts/research/norgate/spy_daily_ohlc.csv")
    p.add_argument("--cn-dir", type=Path, default=ROOT / "artifacts/data/granville-cn-20261006-v4")
    p.add_argument("--config", type=Path, default=ROOT / "config/granville_v1.json")
    p.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/research/granville" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]))
    args = p.parse_args()
    print(json.dumps(run(args.us_prices, args.cn_dir, args.output_dir, args.config), ensure_ascii=False))


if __name__ == "__main__":
    main()
