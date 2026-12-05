"""Registered US Granville falsification runs (config/granville_falsification_v1.json).

Subcommands, run on the Windows quantitative node from a clean committed checkout:

  h1      300 seeded random rankings versus the original momentum ranking (2025-2026)
  h2      fixed principal on the eight coverage-checked, never-run historical windows
  h3      plain trend-filter entry versus the Granville trigger, only if H1 or H2 passed
  decide  combine the aggregate H1/H2/H3 results into the registered overall decision

Every result file holds aggregate metrics, statuses, versions and hashes only.
Prepared inputs, daily ledgers and trade ledgers stay inside the output folder on
the licensed node. Nothing here places orders or changes the prospective account.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from deepstock.data.store import ROOT, digest, read_clean_csv, write_json
from deepstock.research_control import research_pause
from deepstock.strategies.both.granville import run_granville, summarize
from deepstock.strategies.both.granville_portfolio import PortfolioDataError, run_stock_portfolio
from deepstock.strategies.us.granville_falsification import (
    EXPERIMENT_ID, SCOPE, h1_decision, h2_decision, h3_decision, h3_gate_open, listed_audit_windows,
    overall_decision, validate_config, window_attestation,
)

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.run_granville_backtest import period_metrics
from scripts.run_granville_optimization import verify_baseline
from scripts.run_granville_portfolio import fixed_config, load_stock_inputs
from scripts.rerun_clean_research import capture_code_provenance

REGISTRATION = ROOT / "config/granville_falsification_v1.json"
GAP_POLICY = "outside_eligibility_unheld_nan"
SOURCE_NAMES = ["scripts/run_granville_falsification.py", "scripts/prepare_granville_us_inventory.py",
                "scripts/run_granville_portfolio.py", "scripts/run_granville_optimization.py",
                "scripts/run_granville_backtest.py", "src/deepstock/strategies/us/granville_falsification.py",
                "src/deepstock/strategies/both/granville_portfolio.py", "src/deepstock/strategies/both/granville.py",
                "src/deepstock/research_control.py", "config/granville_falsification_v1.json",
                "config/granville_portfolio_v1.json", "config/granville_v1.json", "config/strategy_registry.json"]


def registration(path=REGISTRATION):
    reg = validate_config(json.loads(path.read_text(encoding="utf-8")))
    if research_pause(reg["strategy_id"], ROOT, reg["research_scope"]) is not None:
        raise ValueError("Falsification scope is not authorized in the strategy registry")
    return reg


def start(output, reg_path):
    code = capture_code_provenance()
    if code["tracked_dirty"]:
        raise ValueError("Clean committed source required")
    code["source_file_hashes"] = {name: digest(ROOT / name) for name in SOURCE_NAMES}
    output.mkdir(parents=True, exist_ok=False)
    write_json(output / "start_provenance.json", code)
    return {"experiment_id": EXPERIMENT_ID, "registration_sha256": digest(reg_path), "code_provenance": code,
            "runtime": {"python": sys.version.split()[0], "numpy": np.__version__, "pandas": pd.__version__},
            "started_at_utc": datetime.now(timezone.utc).isoformat()}


def finish(output, value, code):
    if capture_code_provenance()["source_sha256"] != code["source_sha256"]:
        raise ValueError("Source changed during the registered run")
    value["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    write_json(output / "result.json", value)
    print(json.dumps({k: value.get(k) for k in ("experiment", "decision", "summary")}, default=str), flush=True)
    return value


def base_inputs(reg):
    base_path = ROOT / reg["base_config"]
    cfg = fixed_config(base_path)
    rule = json.loads((ROOT / cfg["signal_config"]).read_text(encoding="utf-8"))["signal"]
    return base_path, cfg, rule


def offset_config(cfg, calendar, test_start, offset):
    sessions = calendar[calendar >= pd.Timestamp(test_start)]
    if offset >= len(sessions):
        raise ValueError("Start offset beyond evaluation sessions")
    return {**cfg, "evaluation_start": str(sessions[offset].date())}


def metrics(daily, split):
    return period_metrics(daily, split)


def benchmark_metrics(bench_bars, calendar, cfg, stress):
    bench_cfg = json.loads((ROOT / cfg["signal_config"]).read_text(encoding="utf-8"))
    for field in ["evaluation_start", "evaluation_end", "diagnostic_split", "initial_capital"]:
        bench_cfg[field] = cfg[field]
    expected = calendar[(calendar >= pd.Timestamp(cfg["evaluation_start"])) & (calendar <= pd.Timestamp(cfg["evaluation_end"]))]
    out = {}
    for exposure in (1., .8):
        result = run_granville(bench_bars, calendar, bench_cfg, "US", "buy_hold", stress=stress, benchmark_exposure=exposure)
        if not result.daily.index.equals(expected):
            raise ValueError("Benchmark session mismatch")
        out[f"buy_hold_{round(exposure * 100)}"] = summarize(result.daily)
    return out


def load_benchmark(path, version, calendar):
    bars = read_clean_csv(path, version=version)
    for field in ["open", "high", "low", "close"]:
        bars[field] = bars["adjusted_" + field]
    bars.index = pd.DatetimeIndex(pd.to_datetime(bars.date))
    bars = bars.loc[(bars.index >= calendar[0]) & (bars.index <= calendar[-1])].copy()
    if not bars.index.equals(pd.DatetimeIndex(calendar)):
        raise ValueError("Pinned SPY benchmark does not cover every window session")
    return bars


# ---------------------------------------------------------------- H1
_WORKER = {}


def _h1_init(data_dir, reg_path):
    reg = validate_config(json.loads(Path(reg_path).read_text(encoding="utf-8")))
    base_path, cfg, rule = base_inputs(reg)
    panel, _ = load_stock_inputs("US", Path(data_dir), cfg, rule, base_path)
    _WORKER.update(panel=panel, cfg=cfg, rule=rule)


def _h1_task(task):
    seed, cost = task
    w = _WORKER
    try:
        daily, _, _ = run_stock_portfolio(w["panel"], w["cfg"], w["rule"], "US", stress=cost == "stress", ranking_seed=seed)
        return {"seed": seed, "cost_case": cost, "status": "completed", "periods": metrics(daily, w["cfg"]["diagnostic_split"])}
    except PortfolioDataError as error:
        return {"seed": seed, "cost_case": cost, "status": "blocked", "reason": str(error)[:250]}


def percentiles(values):
    if not values:
        return None
    return {f"p{q}": float(np.percentile(values, q)) for q in (5, 25, 50, 75, 95)}


def run_h1(args):
    reg_path = args.registration
    reg = registration(reg_path)
    spec = reg["h1_ranking_null"]
    data_dir, baseline_dir = args.data_dir, args.baseline_dir
    if digest(data_dir / "manifest.json") != spec["dataset_manifest_sha256"]:
        raise ValueError("Corrected dataset manifest differs from registration")
    if digest(baseline_dir / "market_summary.json") != spec["baseline_summary_sha256"]:
        raise ValueError("Corrected baseline summary differs from registration")
    base_path, cfg, rule = base_inputs(reg)
    original = json.loads((baseline_dir / "market_summary.json").read_text(encoding="utf-8"))
    if original["market"] != "US" or original["config"] != cfg:
        raise ValueError("Baseline market/config differs")
    if (cfg["evaluation_start"], cfg["evaluation_end"]) != (spec["evaluation_start"], spec["evaluation_end"]):
        raise ValueError("Registered evaluation period differs")
    value = start(args.output_dir, reg_path)
    _h1_init(data_dir, reg_path)
    principal = {}
    for cost in reg["cost_cases"]:
        daily, trades, _ = run_stock_portfolio(_WORKER["panel"], cfg, rule, "US", stress=cost == "stress")
        verify_baseline(daily, trades, baseline_dir, original, cost)
        principal[cost] = metrics(daily, cfg["diagnostic_split"])
        print(json.dumps({"baseline_replicated": cost}), flush=True)
    first, count = spec["seeds"]["first"], spec["seeds"]["count"]
    tasks = [(seed, cost) for seed in range(first, first + count) for cost in reg["cost_cases"]]
    if args.workers > 1:
        with ProcessPoolExecutor(args.workers, initializer=_h1_init, initargs=(str(data_dir), str(reg_path))) as pool:
            paths = []
            for row in pool.map(_h1_task, tasks, chunksize=4):
                paths.append(row)
                if len(paths) % 50 == 0:
                    print(json.dumps({"null_paths": len(paths), "of": len(tasks)}), flush=True)
    else:
        paths = []
        for task in tasks:
            paths.append(_h1_task(task))
            if len(paths) % 50 == 0:
                print(json.dumps({"null_paths": len(paths), "of": len(tasks)}), flush=True)
    null = {cost: {"completed": [p["periods"]["full"]["annualized_return"] for p in paths if p["cost_case"] == cost and p["status"] == "completed"],
                   "blocked": sum(p["cost_case"] == cost and p["status"] == "blocked" for p in paths)} for cost in reg["cost_cases"]}
    decision = h1_decision(reg, {cost: principal[cost]["full"]["annualized_return"] for cost in reg["cost_cases"]}, null)
    distribution = {}
    for cost in reg["cost_cases"]:
        done = [p for p in paths if p["cost_case"] == cost and p["status"] == "completed"]
        distribution[cost] = {
            field: percentiles([p["periods"][period][field] for p in done if period in p["periods"] and p["periods"][period][field] is not None])
            for period in ("full",) for field in ("annualized_return", "sharpe_ratio", "maximum_drawdown", "annualized_turnover")}
        distribution[cost]["subperiod_annualized_return"] = {
            period: percentiles([p["periods"][period]["annualized_return"] for p in done if period in p["periods"]])
            for period in ("pre_split", "retrospective_holdout")}
    bench = {cost: {name: original["benchmarks"][cost][name]["full"] for name in reg["benchmarks"]} for cost in reg["cost_cases"]}
    value.update(experiment="h1_ranking_null", decision=decision["decision"], gate=decision, principal=principal,
                 null_distribution=distribution, benchmarks=bench,
                 principal_excess_vs_buy_hold_80={cost: principal[cost]["full"]["annualized_return"] - bench[cost]["buy_hold_80"]["annualized_return"]
                                                  for cost in reg["cost_cases"]},
                 blocked_paths=[{k: p[k] for k in ("seed", "cost_case", "reason")} for p in paths if p["status"] == "blocked"],
                 null_paths=[{"seed": p["seed"], "cost_case": p["cost_case"], "status": p["status"],
                              **({"full": p["periods"]["full"]} if p["status"] == "completed" else {})} for p in paths],
                 inputs={"dataset_manifest_sha256": spec["dataset_manifest_sha256"], "baseline_summary_sha256": spec["baseline_summary_sha256"]},
                 summary=f"H1 {decision['decision']}: base p={decision['base']['p_pessimistic']:.4f}, stress p={decision['stress']['p_pessimistic']:.4f}, blocked={decision['blocked_fraction']:.2%}")
    return finish(args.output_dir, value, value["code_provenance"])


# ---------------------------------------------------------------- H2
def window_config(cfg, window):
    return {**cfg, "source_start": window["source_start"], "evaluation_start": window["test_start"],
            "evaluation_end": window["test_end"], "diagnostic_split": window["test_start"]}


def prepare_window(reg, audit, window, args, output):
    from scripts.prepare_granville_us_inventory import run as prepare
    _, cfg, rule = base_inputs(reg)
    spec = reg["h2_history_windows"]
    attestation = window_attestation(reg, audit, window)
    wcfg = window_config(cfg, window)
    cfg_path = output / "configs" / (window["id"] + ".json")
    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(wcfg, indent=2) + "\n", encoding="utf-8")
    inputs = output / "inputs" / window["id"]
    prepare(args.membership_dir, args.inventory_dir, spec["inventory_version"], inputs, cfg_path,
            research_scope=SCOPE, coverage_attestation=attestation)
    panel, manifest = load_stock_inputs("US", inputs, wcfg, rule, cfg_path, gap_policy=GAP_POLICY)
    return wcfg, cfg_path, rule, panel, manifest


def fixed_path_break_even_bps(daily, benchmark_return):
    """Signed extra per-side cost needed to match the benchmark on a fixed path.

    Portfolio turnover is half traded notional divided by prior NAV. Applying
    the cost to twice turnover estimates the incremental return drag without
    changing trades or position sizes. This is descriptive, not a new backtest.
    """
    gross = 1 + daily["portfolio_net_return"].to_numpy(dtype=float)
    traded = 2 * daily["turnover"].to_numpy(dtype=float)
    active = traded > 0
    if not active.any() or (gross <= 0).any() or benchmark_return <= -1:
        return None
    target = np.log1p(benchmark_return)
    lower, upper = -1.0, float(np.min(gross[active] / traded[active])) * (1 - 1e-12)
    def log_equity(rate):
        return np.log(gross - traded * rate).sum()
    while log_equity(lower) < target:
        lower *= 2
    if log_equity(upper) > target:
        return None
    for _ in range(60):
        middle = (lower + upper) / 2
        if log_equity(middle) > target:
            lower = middle
        else:
            upper = middle
    return float((lower + upper) / 2 * 10000)


def run_case(panel, cfg, rule, bench_bars, stress, entry_signal=None):
    daily, trades, summary = run_stock_portfolio(panel, cfg, rule, "US", stress=stress, entry_signal=entry_signal)
    expected = panel.dates[(panel.dates >= pd.Timestamp(cfg["evaluation_start"])) &
                           (panel.dates <= pd.Timestamp(cfg["evaluation_end"]))]
    if not daily.index.equals(expected):
        raise ValueError("Strategy session mismatch")
    full = summarize(daily)
    bench = benchmark_metrics(bench_bars, panel.dates, cfg, stress)
    if full["trading_days"] != bench["buy_hold_80"]["trading_days"]:
        raise ValueError("Strategy/benchmark sessions differ")
    matched = bench["buy_hold_80"]
    sharpe_difference = (full["sharpe_ratio"] - matched["sharpe_ratio"]
                         if full["sharpe_ratio"] is not None and matched["sharpe_ratio"] is not None else None)
    return daily, trades, {"full": full, "benchmarks": bench,
                           "sharpe_difference_vs_buy_hold_80": sharpe_difference,
                           "drawdown_difference_vs_buy_hold_80": full["maximum_drawdown"] - matched["maximum_drawdown"],
                           "fixed_path_break_even_extra_cost_bps_per_side": fixed_path_break_even_bps(daily, matched["total_return"]),
                           "excess_vs_buy_hold_80": full["annualized_return"] - bench["buy_hold_80"]["annualized_return"],
                           "excess_vs_buy_hold_100": full["annualized_return"] - bench["buy_hold_100"]["annualized_return"]}


def run_h2(args):
    reg_path = args.registration
    reg = registration(reg_path)
    spec = reg["h2_history_windows"]
    if digest(args.audit_publication) != spec["audit_publication_sha256"]:
        raise ValueError("Coverage audit publication differs from registration")
    audit = json.loads(args.audit_publication.read_text(encoding="utf-8"))
    value = start(args.output_dir, reg_path)
    rows = []
    for window in spec["windows"]:
        row = {"id": window["id"], "test_start": window["test_start"], "test_end": window["test_end"], "offsets": {}}
        try:
            wcfg, _, rule, panel, manifest = prepare_window(reg, audit, window, args, args.output_dir)
            row.update(universe_count=manifest["symbol_count"], terminal_security_count=len(manifest.get("terminal_securities", {})),
                       dataset_manifest_sha256=digest(args.output_dir / "inputs" / window["id"] / "manifest.json"),
                       outside_eligibility_gap_securities=len(panel.diagnostics.get("outside_eligibility_gaps", [])),
                       pre_eligibility_warmup_securities=len(panel.diagnostics.get("pre_eligibility_incomplete_warmup", [])))
            bench_bars = load_benchmark(args.benchmark, spec["benchmark_version"], panel.dates)
        except (PortfolioDataError, ValueError, KeyError) as error:
            row.update(status="input_blocked", reason=str(error)[:250])
            rows.append(row)
            print(json.dumps({"window": window["id"], "status": row["status"], "reason": row["reason"]}), flush=True)
            continue
        for offset in spec["start_offsets_sessions"]:
            ocfg = offset_config(wcfg, panel.dates, window["test_start"], offset)
            for cost in reg["cost_cases"]:
                key = f"{offset}/{cost}"
                try:
                    daily, trades, case = run_case(panel, ocfg, rule, bench_bars, cost == "stress")
                    if offset == spec["primary_offset"]:
                        ledger = args.output_dir / "ledgers" / window["id"]
                        ledger.mkdir(parents=True, exist_ok=True)
                        daily.to_csv(ledger / f"principal-{cost}-daily.csv")
                        trades.to_csv(ledger / f"principal-{cost}-trades.csv", index=False)
                        case["ledger_hashes"] = {p.name: digest(p) for p in ledger.glob(f"principal-{cost}-*.csv")}
                    row["offsets"][key] = {"status": "completed", **case}
                except PortfolioDataError as error:
                    row["offsets"][key] = {"status": "blocked", "reason": str(error)[:250]}
        primary = [row["offsets"][f"{spec['primary_offset']}/{cost}"] for cost in reg["cost_cases"]]
        if all(p["status"] == "completed" for p in primary):
            row.update(status="completed", base_excess=primary[0]["excess_vs_buy_hold_80"], stress_excess=primary[1]["excess_vs_buy_hold_80"])
        else:
            row.update(status="execution_blocked", reason=next(p["reason"] for p in primary if p["status"] != "completed"))
        rows.append(row)
        print(json.dumps({"window": window["id"], "status": row["status"], "base_excess": row.get("base_excess"),
                          "stress_excess": row.get("stress_excess")}), flush=True)
    decision = h2_decision(reg, rows)
    value.update(experiment="h2_history_windows", decision=decision["decision"], gate=decision, windows=rows,
                 audit_plan=listed_audit_windows(audit),
                 inputs={k: spec[k] for k in ("audit_publication_sha256", "membership_version", "inventory_version", "benchmark_version")},
                 gap_policy=GAP_POLICY,
                 summary=f"H2 {decision['decision']}: {decision['completed_windows']}/8 windows completed")
    return finish(args.output_dir, value, value["code_provenance"])


# ---------------------------------------------------------------- H3
def read_result(path, experiment, reg_path):
    value = json.loads(path.read_text(encoding="utf-8"))
    if value.get("experiment") != experiment or value.get("experiment_id") != EXPERIMENT_ID or value.get("registration_sha256") != digest(reg_path):
        raise ValueError(f"{experiment} result does not belong to this registration")
    return value


def paired(panel, cfg, rule, bench_bars, test_start, offsets, costs):
    out = {cost: [] for cost in costs}
    rows = []
    for offset in offsets:
        ocfg = offset_config(cfg, panel.dates, test_start, offset)
        for cost in costs:
            row = {"offset": offset, "cost_case": cost}
            try:
                _, _, principal = run_case(panel, ocfg, rule, bench_bars, cost == "stress")
                _, _, ablation = run_case(panel, ocfg, rule, bench_bars, cost == "stress", entry_signal="trend_environment")
                diff = principal["full"]["annualized_return"] - ablation["full"]["annualized_return"]
                row.update(status="completed", principal=principal["full"], ablation=ablation["full"], difference=diff)
                out[cost].append(diff)
            except PortfolioDataError as error:
                row.update(status="blocked", reason=str(error)[:250])
            rows.append(row)
    return out, rows


def run_h3(args):
    reg_path = args.registration
    reg = registration(reg_path)
    spec = reg["h3_trigger_ablation"]
    h1 = read_result(args.h1_result, "h1_ranking_null", reg_path)
    h2 = read_result(args.h2_result, "h2_history_windows", reg_path)
    value = start(args.output_dir, reg_path)
    value.update(experiment="h3_trigger_ablation", inputs={"h1_result_sha256": digest(args.h1_result), "h2_result_sha256": digest(args.h2_result)})
    if not h3_gate_open(h1, h2):
        value.update(decision="not_run_gate_closed", summary="H3 not run: neither H1 nor H2 passed")
        return finish(args.output_dir, value, value["code_provenance"])
    base_path, cfg, rule = base_inputs(reg)
    data_dir = args.data_dir
    if digest(data_dir / "manifest.json") != reg["h1_ranking_null"]["dataset_manifest_sha256"]:
        raise ValueError("Corrected dataset manifest differs from registration")
    panel, _ = load_stock_inputs("US", data_dir, cfg, rule, base_path)
    if args.benchmark_version != reg["h2_history_windows"]["benchmark_version"]:
        raise ValueError("H3 benchmark version differs from registration")
    bench_bars = load_benchmark(args.benchmark, args.benchmark_version, panel.dates)
    pairs, rows = paired(panel, cfg, rule, bench_bars, cfg["evaluation_start"], spec["start_offsets_sessions"], reg["cost_cases"])
    window_pairs, window_rows = None, []
    completed_windows = [w for w in h2["windows"] if w["status"] == "completed"]
    if completed_windows:
        window_pairs = {cost: [] for cost in reg["cost_cases"]}
        spec2 = reg["h2_history_windows"]
        for window in spec2["windows"]:
            if next(w for w in h2["windows"] if w["id"] == window["id"])["status"] != "completed":
                continue
            cfg_path = args.h2_output / "configs" / (window["id"] + ".json")
            wcfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if wcfg != window_config(cfg, window):
                raise ValueError("H2 window configuration differs")
            inputs = args.h2_output / "inputs" / window["id"]
            h2_window = next(w for w in completed_windows if w["id"] == window["id"])
            if digest(inputs / "manifest.json") != h2_window["dataset_manifest_sha256"]:
                raise ValueError("H2 window input manifest differs from completed result")
            wpanel, _ = load_stock_inputs("US", inputs, wcfg, rule, cfg_path, gap_policy=GAP_POLICY)
            wbench = load_benchmark(args.benchmark, spec2["benchmark_version"], wpanel.dates)
            diffs, wrows = paired(wpanel, wcfg, rule, wbench, window["test_start"], [0], reg["cost_cases"])
            for cost in reg["cost_cases"]:
                window_pairs[cost] += diffs[cost]
            window_rows += [{"window": window["id"], **r} for r in wrows]
    if any(len(pairs[cost]) != 20 for cost in reg["cost_cases"]):
        decision = {"decision": "inconclusive", "reason": "blocked paired offsets on the 2025-2026 sample"}
    elif window_pairs is not None and any(len(window_pairs[cost]) != len(completed_windows) for cost in reg["cost_cases"]):
        decision = {"decision": "inconclusive", "reason": "blocked paired paths on completed H2 windows"}
    else:
        decision = h3_decision(reg, pairs, window_pairs)
    value.update(decision=decision["decision"], gate=decision, pairs=rows, window_pairs=window_rows,
                 summary=f"H3 {decision['decision']}")
    return finish(args.output_dir, value, value["code_provenance"])


# ---------------------------------------------------------------- decision
def render(h1, h2, h3, overall):
    lines = ["# US Granville falsification v1: registered decision", "",
             f"Overall decision: **{overall}**. Registration `{EXPERIMENT_ID}`.", "",
             f"- H1 random-ranking null: {h1['decision']} ({h1['summary']}).",
             f"- H2 never-run historical windows: {h2['decision']} ({h2['summary']}).",
             f"- H3 trigger ablation: {h3['decision'] if h3 else 'not supplied'}.", "",
             "No parameter was selected from these results. Paper and live trading remain disabled.", ""]
    return "\n".join(lines)


def run_decide(args):
    reg_path = args.registration
    reg = registration(reg_path)
    h1 = read_result(args.h1_result, "h1_ranking_null", reg_path)
    h2 = read_result(args.h2_result, "h2_history_windows", reg_path)
    h3 = read_result(args.h3_result, "h3_trigger_ablation", reg_path) if args.h3_result else None
    if h3 is None and h3_gate_open(h1, h2):
        raise ValueError("H3 gate is open; its result is required before the overall decision")
    overall = overall_decision(h1, h2)
    value = {"experiment_id": EXPERIMENT_ID, "registration_sha256": digest(reg_path), "overall_decision": overall,
             "h1": {"decision": h1["decision"], "gate": h1["gate"], "sha256": digest(args.h1_result)},
             "h2": {"decision": h2["decision"], "gate": h2["gate"], "sha256": digest(args.h2_result)},
             "h3": {"decision": h3["decision"], "gate": h3.get("gate"), "sha256": digest(args.h3_result)} if h3 else {"decision": "not_run_gate_closed"},
             "rule": reg["overall_decision"], "paper_authorized": False, "live_authorized": False}
    args.output_dir.mkdir(parents=True, exist_ok=False)
    (args.output_dir / "report.md").write_text(render(h1, h2, h3, overall), encoding="utf-8")
    write_json(args.output_dir / "decision.json", value)
    print(json.dumps({"overall_decision": overall}), flush=True)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--registration", type=Path, default=REGISTRATION)
    sub = parser.add_subparsers(dest="command", required=True)
    h1 = sub.add_parser("h1")
    h1.add_argument("--data-dir", type=Path, required=True)
    h1.add_argument("--baseline-dir", type=Path, required=True)
    h1.add_argument("--output-dir", type=Path, required=True)
    h1.add_argument("--workers", type=int, default=1)
    h2 = sub.add_parser("h2")
    h2.add_argument("--audit-publication", type=Path, required=True)
    h2.add_argument("--membership-dir", type=Path, required=True)
    h2.add_argument("--inventory-dir", type=Path, required=True)
    h2.add_argument("--benchmark", type=Path, required=True)
    h2.add_argument("--output-dir", type=Path, required=True)
    h3 = sub.add_parser("h3")
    h3.add_argument("--h1-result", type=Path, required=True)
    h3.add_argument("--h2-result", type=Path, required=True)
    h3.add_argument("--h2-output", type=Path, required=True)
    h3.add_argument("--data-dir", type=Path, required=True)
    h3.add_argument("--benchmark", type=Path, required=True)
    h3.add_argument("--benchmark-version", default="e6ac9d40bf5f727a8f204301729d6001ec42604c74d4b6d5a2ca9f5687bae777")
    h3.add_argument("--output-dir", type=Path, required=True)
    decide = sub.add_parser("decide")
    decide.add_argument("--h1-result", type=Path, required=True)
    decide.add_argument("--h2-result", type=Path, required=True)
    decide.add_argument("--h3-result", type=Path)
    decide.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if getattr(args, "workers", 1) < 1:
        parser.error("--workers must be positive")
    {"h1": run_h1, "h2": run_h2, "h3": run_h3, "decide": run_decide}[args.command](args)


if __name__ == "__main__":
    main()
