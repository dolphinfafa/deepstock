"""Four preregistered US sizing cases; no CN rerun and no outcome selection."""
from __future__ import annotations
import argparse
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys

import pandas as pd
from deepstock.data.store import ROOT, digest, input_evidence, write_json
from deepstock.research_control import research_pause
from deepstock.strategies.both.granville_portfolio import PortfolioDataError, run_stock_portfolio
from deepstock.strategies.both.granville_diagnostics import ledger_diagnostics, cost_path_attribution
from deepstock.strategies.us.granville_sizing import validate_sizing_config, validate_sizing

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.run_granville_portfolio import fixed_config, load_stock_inputs
from scripts.run_granville_optimization import verify_baseline
from scripts.run_granville_backtest import period_metrics
from scripts.rerun_clean_research import capture_code_provenance


def run(data_dir, baseline_dir, output, config_path):
    exp = validate_sizing_config(json.loads(config_path.read_text(encoding="utf-8")))
    if research_pause(exp["strategy_id"], ROOT):
        raise ValueError("Research paused")
    base_path = ROOT / exp["base_config"]
    cfg = fixed_config(base_path)
    if cfg["initial_position_target"] != .16:
        raise ValueError("Original 16% sizing contract required")
    original = json.loads((baseline_dir / "market_summary.json").read_text(encoding="utf-8"))
    if original["market"] != "US" or original["config"] != cfg:
        raise ValueError("Original dataset/config differs")
    code = capture_code_provenance()
    if code["tracked_dirty"]:
        raise ValueError("Committed clean source required")
    output.mkdir(parents=True, exist_ok=False)
    names = ["scripts/run_granville_us_sizing.py", "scripts/run_granville_optimization.py", "scripts/run_granville_portfolio.py",
             "scripts/run_granville_backtest.py", "scripts/rerun_clean_research.py", "src/deepstock/strategies/us/granville_sizing.py",
             "src/deepstock/strategies/both/granville_portfolio.py", "src/deepstock/strategies/both/granville_diagnostics.py",
             "src/deepstock/strategies/both/granville.py", "src/deepstock/data/store.py", "src/deepstock/data/stock_actions.py", "src/deepstock/data/membership.py",
             exp["base_config"], cfg["signal_config"], "config/granville_us_sizing_v3.json", "pyproject.toml"]
    code["source_file_hashes"] = {n: digest(ROOT / n) for n in names}
    for name in names:
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    write_json(output / "start_provenance.json", code)
    rule = json.loads((ROOT / cfg["signal_config"]).read_text(encoding="utf-8"))["signal"]
    panel, manifest = load_stock_inputs("US", data_dir, cfg, rule, base_path)
    if len(panel.symbols) != 535 or manifest["symbol_count"] != 535:
        raise ValueError("Original 535-name historical pool required")
    result = deepcopy(original)
    opt = {"experiment": exp, "experiment_hash": digest(config_path), "cases": [], "cost_attribution": {},
           "code_provenance": code, "runtime": {"python": sys.version, "pandas": pd.__version__},
           "source_baseline_summary_hash": digest(baseline_dir / "market_summary.json")}
    result["sizing_experiment"] = opt
    # Both baselines run/verify first. A mismatch or baseline block stops all comparisons.
    for policy in exp["sizing_policies"]:
        ds = {}
        for cost in exp["cost_cases"]:
            case = {"sizing_policy": policy, "cost_case": cost, "status": "blocked", "periods": {}}
            try:
                daily, trades, summary = run_stock_portfolio(panel, cfg, rule, "US", stress=cost == "stress", sizing_policy=policy)
                if policy == "fixed_16pct":
                    case["verified_baseline_artifact_hashes"] = verify_baseline(daily, trades, baseline_dir, original, cost)
                    case["baseline_verified"] = True
                stem = f"{policy}-{cost}"
                daily.to_csv(output / f"{stem}-daily.csv")
                trades.to_csv(output / f"{stem}-trades.csv", index=False)
                pd.DataFrame(summary["sizing_audit"]).to_csv(output / f"{stem}-sizing.csv", index=False)
                case.update(status="completed", periods=period_metrics(daily, cfg["diagnostic_split"]),
                            diagnostics=ledger_diagnostics(daily, trades, cfg["initial_capital"]),
                            average_cash_fraction=summary["average_cash_fraction"], invalid_sizing_candidates=summary["invalid_sizing_candidates"],
                            max_target_weight=max((a["target_weight"] for a in summary["sizing_audit"] if a["status"] == "filled"), default=0))
                ds[cost] = case["diagnostics"]
            except PortfolioDataError as error:
                case["blocking_reason"] = str(error)
                if policy == "fixed_16pct":
                    raise
            opt["cases"].append(case)
            print(json.dumps({"policy": policy, "cost": cost, "status": case["status"], "metrics": case["periods"].get("full")}), flush=True)
        if set(ds) == {"base", "stress"}:
            opt["cost_attribution"][policy] = cost_path_attribution(ds["base"], ds["stress"])
    opt["artifact_hashes"] = {p.name: digest(p) for p in output.glob("*.csv")}
    result["data_versions"] = list({v["version"]: v for v in [*original["data_versions"], *manifest.get("data_versions", []), *input_evidence()["data_versions"]]}.values())
    result["input_exclusions"] = [*original["input_exclusions"], *input_evidence()["input_exclusions"]]
    if capture_code_provenance()["source_sha256"] != code["source_sha256"] or digest(config_path) != opt["experiment_hash"]:
        raise ValueError("Source changed during experiment")
    write_json(output / "market_summary.json", result)
    return result


def render_report(value):
    us = value["market_results"]["US"]
    lines = ["# US Granville Portfolio: Risk-Based Sizing Only", "", value["summary"], "",
             "Fixed formula: 16% × min(1, median 20-day volatility among historically eligible stocks / stock 20-day volatility). Use adjusted returns through the prior close, ddof=0. Low-volatility stocks retain their normal size. Invalid volatility blocks entry and is recorded. Residual capital stays in cash.",
             "Use the same 535 historical members, cleaned versions, and costs. Retain entry, ranking, seven-day exit, stops, and cooldown. Fill actual vacancies only, up to five positions and 80% opening exposure. No daily rebalancing.",
             "Both baselines match daily and trade-level results and historical file hashes. Original 24 cases, v2, and CN history are retained. CN was not rerun. The original baseline is the headline.",
             "Observed history 2025-01-02 through 2026-09-29, with zero full 504 + 252 windows and no prospective OOS.", "",
             "| Sizing / costs | Cumulative | Annualized | Sharpe | Drawdown | Annual turnover | Avg exposure | Avg cash | Direct cost / initial capital |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for case in us["sizing_experiment"]["cases"]:
        if case["status"] != "completed":
            lines.append(f"|{case['sizing_policy']} / {case['cost_case']}|Blocked: {case['blocking_reason']}|—|—|—|—|—|—|—|")
            continue
        m = case["periods"]["full"]
        lines.append(f"|{case['sizing_policy']} / {case['cost_case']}|{m['total_return']:.2%}|{m['annualized_return']:.2%}|{m['sharpe_ratio']:.2f}|{m['maximum_drawdown']:.2%}|{m['annualized_turnover']:.2f}|{m['average_exposure']:.2%}|{case['average_cash_fraction']:.2%}|{case['diagnostics']['cash_identity']['direct_cost_initial_capital_ratio']:.2%}|")
    for name in ["benchmark_metrics", "matched_benchmark_metrics"]:
        m = us[name]
        lines += ["", f"SPY {name}: Cumulative {m['total_return']:.2%}, annualized {m['annualized_return']:.2%}, drawdown {m['maximum_drawdown']:.2%}. The 80% benchmark matches initial exposure only."]
    lines += ["", "## Subperiods, costs, and execution paths", "", "```json",
              json.dumps(us["sizing_experiment"], ensure_ascii=False, indent=2), "```", "",
              "Cash earns zero. Recorded expenses divided by initial capital are distinct from compounding drag. Economic total-return units do not establish executable share counts. Terminal proceeds, historical industry, tax settlement, and long-history limits remain open. Paper and live rights remain disabled. CN retains the October 6 evidence."]
    return "\n".join(lines) + "\n"


def publish(us_path, history_path, output, config_path):
    exp = validate_sizing_config(json.loads(config_path.read_text(encoding="utf-8")))
    history = json.loads(history_path.read_text(encoding="utf-8"))
    result = json.loads(us_path.read_text(encoding="utf-8"))
    if history["config"] != fixed_config(ROOT / exp["base_config"]):
        raise ValueError("Historical base contract changed")
    if result["market"] != "US" or result["config"] != history["config"] or result["sizing_experiment"]["experiment"] != exp:
        raise ValueError("Cross-node sizing/history contracts differ")
    old_us = history["market_results"]["US"]
    if result["cases"] != old_us["cases"] or result["metrics"] != old_us["metrics"]:
        raise ValueError("Immutable US history changed")
    result["optimization"] = deepcopy(old_us["optimization"])
    cn = deepcopy(history["market_results"]["CN"])
    cn["current_experiment_status"] = "not_rerun_historical_evidence"
    value = {"id": "granville-sizing-" + output.name, "strategy_id": exp["strategy_id"], "experiment": exp,
             "config": history["config"], "config_hash": history["config_hash"], "experiment_hash": digest(config_path),
             "data_start": history["data_start"], "data_end": history["data_end"], "as_of_date": datetime.now(timezone.utc).date().isoformat(),
             "market_results": {"US": result, "CN": cn}, "status": "completed_with_blocks",
             "summary": "Fixed US risk-sizing experiment: two sizing rules × two cost cases. Keep the baseline headline and both-market history. A-shares were not rerun. No new prospective OOS or paper admission evidence.",
             "source_summary_hash": digest(us_path), "history_publication_hash": digest(history_path),
             "data_versions": list({v["version"]: v for r in [result, cn] for v in r["data_versions"]}.values()),
             "input_exclusions": [*result["input_exclusions"], *cn["input_exclusions"]]}
    validate_sizing(value)
    output.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(us_path, output / "US-market_summary.json")
    value["report_md"] = render_report(value)
    (output / "report.md").write_text(value["report_md"], encoding="utf-8")
    write_json(output / "publication.json", value)
    return value


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data-dir", type=Path)
    p.add_argument("--baseline-dir", type=Path)
    p.add_argument("--us-summary", type=Path)
    p.add_argument("--history-publication", type=Path)
    p.add_argument("--config", type=Path, default=ROOT / "config/granville_us_sizing_v3.json")
    p.add_argument("--output-dir", type=Path, required=True)
    a = p.parse_args()
    if a.us_summary and a.history_publication:
        publish(a.us_summary, a.history_publication, a.output_dir, a.config)
    elif a.data_dir and a.baseline_dir:
        run(a.data_dir, a.baseline_dir, a.output_dir, a.config)
    else:
        p.error("Need data/baseline dirs or US summary/history publication")


if __name__ == "__main__":
    main()
