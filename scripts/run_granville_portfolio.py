"""Fixed US/CN multi-stock diagnostics; all cases including failures retained."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import hashlib
from pathlib import Path
import shutil
import sys
import uuid
import numpy as np
import pandas as pd

from deepstock.data.store import ROOT, digest, input_evidence, read_clean_csv, write_json
from deepstock.strategies.both.granville import VARIANTS, run_granville, summarize, walk_forward
from deepstock.strategies.both.granville_portfolio import PortfolioDataError, make_panel, run_stock_portfolio
from deepstock.data.terminal_events import load_events
from deepstock.research_control import require_active_research
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.rerun_clean_research import capture_code_provenance
from scripts.run_granville_backtest import period_metrics


def fixed_config(path):
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if tuple(cfg["variants"]) != VARIANTS or cfg["exit_policies"] != ["time_7", "trend_only"] or cfg["principal_variant"] != "trend_pullback" or cfg["principal_exit_policy"] != "time_7" or cfg["paper_authorized"] or cfg["live_authorized"]:
        raise ValueError("Fixed candidate/principal/authorization boundary changed")
    return cfg


def dataset_csv(data_dir, manifest, name):
    if "input_versions" in manifest:
        # Missing/invalid pins never fall back to a mutable discovery alias.
        if name not in manifest["input_versions"]:
            raise ValueError("Required fixed dataset pin missing: " + name)
        return read_clean_csv(data_dir / name, version=manifest["input_versions"][name])
    return read_clean_csv(data_dir / name)


def load_stock_inputs(market, data_dir, cfg, rule, config_path, *, gap_policy="strict"):
    """Reuse registered evidence; experiments never rewrite collection identity."""
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest["market"] != market or manifest["config_hash"] != digest(config_path):
        raise ValueError("Dataset/config identity differs")
    calendar = pd.DatetimeIndex(pd.to_datetime(dataset_csv(data_dir, manifest, "calendar.csv").date))
    membership = dataset_csv(data_dir, manifest, "membership.csv.gz")
    if manifest["failures"]:
        raise PortfolioDataError(f"Required constituent evidence blocked: {manifest['failures']}")
    bars = pd.concat([dataset_csv(data_dir, manifest, "prices/" + s + ".csv.gz") for s in manifest["symbols"]], ignore_index=True)
    dividends = suspensions = None
    if market == "CN":
        div_dir = data_dir / manifest.get("dividend_audit_directory", "dividends")
        dividends = pd.concat([read_clean_csv(div_dir / (s + ".csv.gz")) for s in manifest["symbols"]], ignore_index=True)
        verified = data_dir / "verified_disclosures.csv.gz"
        if verified.exists():
            dividends = pd.concat([dividends, read_clean_csv(verified)], ignore_index=True)
        suspensions = pd.concat([read_clean_csv(data_dir / "suspensions" / (s + ".csv.gz")) for s in manifest["symbols"]], ignore_index=True)
    terminal = {s: v["last_quote_date"] for s, v in manifest.get("terminal_securities", {}).items()}
    panel = make_panel(bars, calendar, membership, market, rule, cfg, dividends=dividends, suspensions=suspensions, terminal=terminal,
                       terminal_events=load_events(data_dir, manifest), gap_policy=gap_policy)
    return panel, manifest


def run(market, data_dir, benchmark_path, output, config_path, benchmark_version=None):
    require_active_research("granville_stock_portfolio", ROOT)
    cfg = fixed_config(config_path)
    output.mkdir(parents=True, exist_ok=False)
    code = capture_code_provenance()
    if code["tracked_dirty"]:
        raise ValueError("Committed clean source required")
    dataset_hash = digest(data_dir / "manifest.json")
    config_hash = digest(config_path)
    source_names = ["scripts/run_granville_portfolio.py", "scripts/prepare_granville_stock_data.py",
                    "src/deepstock/strategies/both/granville_portfolio.py", "src/deepstock/strategies/both/granville.py",
                    "scripts/prepare_granville_us_inventory.py", "scripts/download_norgate_membership.py", "src/deepstock/data/membership_contract.py",
                    "src/deepstock/data/store.py", "src/deepstock/data/stock_actions.py", "src/deepstock/data/membership.py", cfg["signal_config"], "pyproject.toml"]
    code["source_file_hashes"] = {name: digest(ROOT / name) for name in source_names}
    for name in source_names:
        target = output / "source" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    shutil.copyfile(config_path, output / "fixed_config.json")
    write_json(output / "start_provenance.json", code)
    rule = json.loads((ROOT / cfg["signal_config"]).read_text(encoding="utf-8"))
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    if manifest["market"] != market or manifest["config_hash"] != digest(config_path):
        raise ValueError("Dataset/config identity differs")
    calendar = pd.DatetimeIndex(pd.to_datetime(dataset_csv(data_dir, manifest, "calendar.csv").date))
    membership = dataset_csv(data_dir, manifest, "membership.csv.gz")
    result = {"market": market, "symbol": cfg["markets"][market]["universe"], "currency": cfg["markets"][market]["currency"],
              "principal_variant": cfg["principal_variant"], "principal_exit_policy": cfg["principal_exit_policy"],
              "cost_basis": {**cfg["markets"][market], "price_model": cfg["price_model"]}, "cases": [], "benchmarks": {},
              "metrics": None, "benchmark_metrics": None, "matched_benchmark_metrics": None,
              "universe_count": manifest["symbol_count"], "membership_model": manifest["membership_model"],
              "diagnostics": {"walk_forward_windows": 0, "negative_windows": 0,
                              "walk_forward_status": "insufficient_history_for_504_plus_252_sessions"}}
    load_error = None
    try:
        if manifest["failures"]:
            raise PortfolioDataError(f"Required constituent evidence blocked: {manifest['failures']}")
        bars = pd.concat([dataset_csv(data_dir, manifest, "prices/" + s + ".csv.gz") for s in manifest["symbols"]], ignore_index=True)
        dividends = suspensions = None
        if market == "CN":
            div_dir = data_dir / manifest.get("dividend_audit_directory", "dividends")
            dividends = pd.concat([read_clean_csv(div_dir / (s + ".csv.gz")) for s in manifest["symbols"]], ignore_index=True)
            verified = data_dir / "verified_disclosures.csv.gz"
            if verified.exists():
                dividends = pd.concat([dividends, read_clean_csv(verified)], ignore_index=True)
            suspensions = pd.concat([read_clean_csv(data_dir / "suspensions" / (s + ".csv.gz")) for s in manifest["symbols"]], ignore_index=True)
        terminal = {s: v["last_quote_date"] for s, v in manifest.get("terminal_securities", {}).items()}
        panel = make_panel(bars, calendar, membership, market, rule["signal"], cfg, dividends=dividends, suspensions=suspensions, terminal=terminal,terminal_events=load_events(data_dir,manifest))
        result["data_audit"] = panel.diagnostics
    except (PortfolioDataError, ValueError) as error:
        load_error = str(error)
        result["data_audit"] = {"status": "blocked", "reason": load_error}
    # Benchmarks use the approved ETF accounting, not stock stamp/dividend taxes.
    bench_cfg = json.loads((ROOT / cfg["signal_config"]).read_text(encoding="utf-8"))
    for field in ["evaluation_start", "evaluation_end", "diagnostic_split", "initial_capital"]:
        bench_cfg[field] = cfg[field]
    if market == "CN":
        benchmark_bars = read_clean_csv(benchmark_path / "daily.csv")
        benchmark_div = read_clean_csv(benchmark_path / "dividends.csv")
    else:
        benchmark_bars = read_clean_csv(benchmark_path, version=benchmark_version) if benchmark_version is not None else read_clean_csv(benchmark_path)
        for field in ["open", "high", "low", "close"]:
            benchmark_bars[field] = benchmark_bars["adjusted_" + field]
        benchmark_div = None
    benchmark_bars.index = pd.DatetimeIndex(pd.to_datetime(benchmark_bars.date))
    # The existing ETF export is longer than this experiment. Explicitly trim
    # outside-source history, not missing/internal market sessions.
    benchmark_bars = benchmark_bars.loc[(benchmark_bars.index >= calendar[0]) & (benchmark_bars.index <= calendar[-1])].copy()
    bench_calendar = calendar[(calendar >= pd.Timestamp(cfg["evaluation_start"])) & (calendar <= pd.Timestamp(cfg["evaluation_end"]))]
    for stress in [False, True]:
        cost = "stress" if stress else "base"
        result["benchmarks"][cost] = {}
        benchmark_daily = None
        for exposure in [1., .8]:
            name = f"buy_hold_{round(exposure * 100)}"
            benchmark = run_granville(benchmark_bars, calendar, bench_cfg, market, "buy_hold", stress=stress,
                                     dividends=benchmark_div, benchmark_exposure=exposure)
            if not benchmark.daily.index.equals(bench_calendar):
                raise ValueError("Benchmark session mismatch")
            result["benchmarks"][cost][name] = period_metrics(benchmark.daily, cfg["diagnostic_split"])
            benchmark.daily.to_csv(output / f"{name}-{cost}-daily.csv")
            benchmark.trades.to_csv(output / f"{name}-{cost}-trades.csv", index=False)
            if exposure == 1.:
                benchmark_daily = benchmark.daily
        for variant in cfg["variants"]:
            for exit_policy in cfg["exit_policies"]:
                case = {"variant": variant, "exit_policy": exit_policy, "cost_case": cost, "status": "blocked",
                        "periods": {}, "walk_forward": []}
                try:
                    if load_error:
                        raise PortfolioDataError(load_error)
                    daily, trades, summary = run_stock_portfolio(panel, cfg, rule["signal"], market, variant, exit_policy, stress)
                    if not daily.index.equals(bench_calendar):
                        raise ValueError("Continuous stock/benchmark scope mismatch")
                    daily.to_csv(output / f"{variant}-{exit_policy}-{cost}-daily.csv")
                    trades.to_csv(output / f"{variant}-{exit_policy}-{cost}-trades.csv", index=False)
                    case.update(status="completed", periods=period_metrics(daily, cfg["diagnostic_split"]),
                                walk_forward=walk_forward(daily, benchmark_daily, cfg["walk_forward"]), diagnostics=summary)
                except PortfolioDataError as error:
                    case["blocking_reason"] = str(error)
                result["cases"].append(case)
                print(json.dumps({"market": market, "candidate": f"{variant}/{exit_policy}/{cost}", "status": case["status"],
                                  "reason": case.get("blocking_reason"), "metrics": case.get("periods", {}).get("full")}), flush=True)
                if variant == cfg["principal_variant"] and exit_policy == cfg["principal_exit_policy"] and not stress:
                    result["principal_status"] = case["status"]
                    result["metrics"] = case["periods"].get("full")
                    result["holdout"] = case["periods"].get("retrospective_holdout")
                    result["benchmark_metrics"] = result["benchmarks"][cost]["buy_hold_100"]["full"]
                    result["matched_benchmark_metrics"] = result["benchmarks"][cost]["buy_hold_80"]["full"]
                    if case["status"] == "completed":
                        result["diagnostics"].update(case["diagnostics"])
                        result["diagnostics"].update(walk_forward_windows=len(case["walk_forward"]),
                                                      negative_windows=sum(w["total_return"] < 0 for w in case["walk_forward"]))
                    else:
                        result["diagnostics"]["blocking_reason"] = case["blocking_reason"]
    result["status"] = "completed" if all(c["status"] == "completed" for c in result["cases"]) else "completed_with_blocks"
    result["config"] = cfg
    result["config_hash"] = digest(config_path)
    result["code_provenance"] = code
    result["dataset_manifest_sha256"] = dataset_hash
    result["fresh_membership_capture_version"] = manifest.get("fresh_membership_capture_version")
    result["fresh_membership_manifest_sha256"] = manifest.get("fresh_membership_manifest_sha256")
    result["price_inventory_version"] = manifest.get("price_inventory_version")
    result["price_inventory_manifest_sha256"] = manifest.get("price_inventory_manifest_sha256")
    result["membership_contract"] = manifest.get("membership_contract")
    result["benchmark_version"] = benchmark_bars.attrs.get("data_version")
    result["artifact_hashes"] = {p.name: digest(p) for p in output.glob("*.csv")}
    result["runtime"] = {"numpy": np.__version__, "pandas": pd.__version__}
    refs = [*manifest.get("data_versions", []), *input_evidence()["data_versions"]]
    result["data_versions"] = list({r["version"]: r for r in refs}.values())
    result["input_exclusions"] = input_evidence()["input_exclusions"]
    if (capture_code_provenance()["source_sha256"] != code["source_sha256"]
            or digest(data_dir / "manifest.json") != dataset_hash or digest(config_path) != config_hash):
        raise ValueError("Source/dataset/config changed during fixed run")
    write_json(output / "market_summary.json", result)
    return result


def render_report(value):
    correction = value.get("publication_scope") == "US_effective_membership_correction_v1"
    lines = ["# Granville Multi-Stock Portfolio: US Effective-Date Membership Correction" if correction else "# Granville Multi-Stock Portfolio: US Equities and A-shares", "", value["summary"], "",
             "Preregistered headline: trend_pullback / time_7. Hold up to five stocks with a 16% target for each new position and an 80% aggregate opening cap. Price drift does not force rebalancing.",
             "Rank using 126-day strength at the prior close. Fill vacancies without daily rank-based rotation. Sell before buying. Failed sales do not free slots or cash.",
             "Three entries × two fixed exits × base and 10 bp stress slippage gives 12 cases per market. Report all cases and retain the predefined headline.",
             "MA20/60/200 and ATR14. Execute the prior close signal at the next eligible open. Use an 8% close stop. time_7 signals a close-based exit on day seven. trend_only has no time exit.",
             "Ordinary exits require a three-session hold and a three-session per-stock cooldown. Use US one-share or CN 100-share entry lots, with a 1% cap on prior-session volume.",
             "US commission 2.5 bp (USD 1 minimum) and 2.5 bp slippage. CN commission 3 bp (CNY 5 minimum), 5 bp slippage, 5 bp sell stamp duty, and 0.1 bp transfer fee per side. Zero cash interest.",
             "Adjusted economic-return units are analytical. CN applies a 20% deduction for cash dividends on ex-date holdings without adding adjusted dividends twice. US personal withholding and capital gains tax are excluded.",
             "US uses historical S&P 500 intervals. CN uses lagged month-end CSI 300 snapshots as a proxy. Exact daily membership, publication time, and historical industry caps remain unverified.",
             "Common evaluation period: 2025-01-02 to 2026-09-29. The period from 2026-01-02 is a retrospective diagnostic holdout. It is too short for a 504 + 252 session walk-forward window.", ""]
    if correction:
        us = value["market_results"]["US"]
        lines += ["This run reruns the 12 original US v1 cases. A-share and v2/v3 studies retain their earlier results. Original reports, ledgers, and data-quality notices remain available.",
                  "The provider evaluates the new ALLMARKETDAYS membership series by effective date. Announcement dates are unavailable. Stock prices are NONE, with no quote padding.",
                  f"Membership version `{us['fresh_membership_capture_version']}` · Quote inventory version `{us['price_inventory_version']}`.",
                  f"New fixed-period input SHA `{us['dataset_manifest_sha256']}` · Starting code `{us['code_provenance']['base_commit']}`.", ""]
    for market, result in value["market_results"].items():
        lines += [f"## {market} · {result['universe_count']} historical members · {result['currency']}", "",
                  "| Entry / exit / cost | Cumulative | Annualized | Sharpe | Drawdown | Annual turnover | Avg exposure | Trading costs incl. tax |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for case in result["cases"]:
            label = f"{case['variant']} / {case['exit_policy']} / {case['cost_case']}"
            if case["status"] != "completed":
                lines.append(f"|{label}|Blocked: {case['blocking_reason']}|—|—|—|—|—|—|")
                continue
            m = case["periods"]["full"]
            sharpe = "—" if m["sharpe_ratio"] is None else f"{m['sharpe_ratio']:.2f}"
            charges = m["commission"] + m["slippage"] + case["diagnostics"]["dividend_tax"]
            lines.append(f"|{label}|{m['total_return']:.2%}|{m['annualized_return']:.2%}|{sharpe}|{m['maximum_drawdown']:.2%}|{m['annualized_turnover']:.2f}|{m['average_exposure']:.2%}|{charges:.2f}|")
        for cost, benchmarks in result["benchmarks"].items():
            for name, periods in benchmarks.items():
                m = periods["full"]
                lines.append(f"|{result['cost_basis']['benchmark']} {name} / {cost}|{m['total_return']:.2%}|{m['annualized_return']:.2%}|{m['sharpe_ratio']:.2f}|{m['maximum_drawdown']:.2%}|{m['annualized_turnover']:.2f}|{m['average_exposure']:.2%}|{m['commission']+m['slippage']:.2f}|")
        lines += ["", "### Retrospective holdout: All candidates", "", "| Entry / exit / costs | Cumulative | Annualized | Drawdown |", "|---|---:|---:|---:|"]
        for case in result["cases"]:
            m = case["periods"].get("retrospective_holdout")
            if m:
                lines.append(f"|{case['variant']} / {case['exit_policy']} / {case['cost_case']}|{m['total_return']:.2%}|{m['annualized_return']:.2%}|{m['maximum_drawdown']:.2%}|")
        diag = {k: v for k, v in result["diagnostics"].items() if k not in {"quantity_unit"}}
        lines += ["", "### Fixed headline diagnostics", "", "```json", json.dumps(diag, ensure_ascii=False, indent=2), "```", "",
                  "Benchmarks retain the original ETF account method. US uses total-return analytical units. CN uses raw prices, cash dividends, ETF taxes and fees, and lots. Stock tax accounting remains separate.", ""]
    lines += ["## Evidence and next steps", "", f"Configuration SHA-256 `{value['config_hash']}`. Starting code, input versions, and ledger hashes by node are recorded in structured results.",
              "Retain the reasons for incomplete candidates. Leave unknown quotes unfilled and require evidence of terminal proceeds before booking fills.",
              "Longer point-in-time history, delisting and merger proceeds, historical industry, actual share and settlement ledgers, and forward verification are pending. New experiments require separate preregistration.",
              "Research run only. Shadow tasks, paper orders, and live authorization were outside this run."]
    if correction:
        us = value["market_results"]["US"]
        completed = [c for c in us["cases"] if c["status"] == "completed"]
        negative = sum(c["periods"]["full"]["total_return"] < 0 for c in completed)
        lines += ["", "## Prespecified evaluation", "",
                  f"Of 12 cases, {len(completed)} completed, {12-len(completed)} were blocked, and {negative} completed cases had negative cumulative returns. Failed cases have no fabricated equity.",
                  "The quote gate passed. Corporate actions and executable ledgers require separate evidence. Approved pre-membership warm-up quote gaps stay NaN and signals require continuous indicators."]
        for gap in us.get("data_audit", {}).get("pre_eligibility_incomplete_warmup", []):
            lines += [f"{gap['symbol']}: {gap['missing_sessions']} missing pre-membership warm-up quote dates ({gap['first']}—{gap['last']}), first effective membership {gap['first_eligible']}. Prices remain unfilled."]
        if us["metrics"]:
            m = us["metrics"]
            stress = next(c for c in us["cases"] if (c["variant"], c["exit_policy"], c["cost_case"]) == ("trend_pullback", "time_7", "stress"))
            full, matched = us["benchmark_metrics"], us["matched_benchmark_metrics"]
            lines += [f"Fixed headline annualized return {m['annualized_return']:.2%}, 100% SPY benchmark {full['annualized_return']:.2%}, 80% initial exposure benchmark {matched['annualized_return']:.2%} · ",
                      f"Corresponding drawdowns: {m['maximum_drawdown']:.2%} / {full['maximum_drawdown']:.2%} / {matched['maximum_drawdown']:.2%} · Sharpe: {m['sharpe_ratio']:.2f} / {full['sharpe_ratio']:.2f} / {matched['sharpe_ratio']:.2f}.",
                      f"Headline annualized turnover {m['annualized_turnover']:.2f}, average exposure {m['average_exposure']:.2%}, total commission and slippage {m['commission']+m['slippage']:.2f}  USD. Cash costs and compounded return drag are separate measures."]
            if stress["status"] == "completed":
                lines += [f"With fixed 10 bp stress slippage, headline annualized return fell to {stress['periods']['full']['annualized_return']:.2%}. Results are sensitive to trading costs."]
        lines += ["WBA cash and contingent-right settlement remain incomplete. There are zero 504 + 252 session windows. The 2026 holdout has already been observed.",
                  "Resolve terminal proceeds, historical industry and listing eligibility, and fixed long-history rolling evidence before testing changes. Parameters, promotion status, and Paper remain governed by the fixed protocol.",
                  "Full daily and trade-level ledgers and sizing details stay on the quantitative computer. The web report publishes aggregates, counts, fixed input versions, and source result hashes."]
    return "\n".join(lines) + "\n"


def publish(us_path, cn_path, output, config_path):
    cfg = fixed_config(config_path)
    results = {"US": json.loads(us_path.read_text(encoding="utf-8")), "CN": json.loads(cn_path.read_text(encoding="utf-8"))}
    for market, result in results.items():
        # Git's Windows CRLF checkout changes byte hashes without changing any
        # parameter. Compare the full parsed contract, retain every raw hash.
        if result["market"] != market or result["config"] != cfg:
            raise ValueError("Cannot merge different market/config versions")
    output.mkdir(parents=True, exist_ok=False)
    value = {"id": "granville-stocks-" + output.name, "strategy_id": cfg["strategy_id"],
             "status": "completed" if all(r["status"] == "completed" for r in results.values()) else "completed_with_blocks",
             "as_of_date": datetime.now(timezone.utc).date().isoformat(), "data_start": cfg["evaluation_start"], "data_end": cfg["evaluation_end"],
             "config": cfg, "config_hash": digest(config_path), "code_version": None, "market_results": results,
             "config_semantic_hash": hashlib.sha256(json.dumps(cfg, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
             "source_config_hashes": {market: result["config_hash"] for market, result in results.items()},
             "summary": "Fixed dual-market portfolio diagnostic with up to five stocks and replacement after fills. All 24 cases are retained. Retrospective research with orders disabled.",
             "source_summary_hashes": {"US": digest(us_path), "CN": digest(cn_path)},
             "data_versions": list({v["version"]: v for r in results.values() for v in r["data_versions"]}.values()),
             "input_exclusions": [v for r in results.values() for v in r["input_exclusions"]]}
    for market, source in [("US", us_path), ("CN", cn_path)]:
        shutil.copyfile(source, output / (market + "-market_summary.json"))
    value["report_md"] = render_report(value)
    (output / "report.md").write_text(value["report_md"], encoding="utf-8")
    write_json(output / "publication.json", value)
    return value


def publish_corrected_us(us_path, output, config_path):
    """Separate US evidence; never attach stale CN or pick another principal."""
    cfg = fixed_config(config_path)
    us = json.loads(us_path.read_text(encoding="utf-8"))
    from deepstock.data.membership_contract import load_effective_membership_contract
    contract, _ = load_effective_membership_contract()
    if (us.get("market") != "US" or us.get("config") != cfg or us.get("membership_contract") != contract or
            not us.get("fresh_membership_capture_version") or not us.get("price_inventory_version")):
        raise ValueError("Corrected US publication needs fixed config and effective/inventory provenance")
    if any("sizing_audit" in d for d in [us.get("diagnostics", {}), *(c.get("diagnostics", {}) for c in us["cases"])]):
        raise ValueError("Export aggregate summary first; per-entry audits stay on licensed node")
    output.mkdir(parents=True, exist_ok=False)
    value = {"id": "granville-stocks-" + output.name, "strategy_id": cfg["strategy_id"], "status": us["status"],
             "publication_scope": "US_effective_membership_correction_v1", "market_results": {"US": us},
             "as_of_date": datetime.now(timezone.utc).date().isoformat(), "data_start": cfg["evaluation_start"], "data_end": cfg["evaluation_end"],
             "config": cfg, "config_hash": digest(config_path), "code_version": us["code_provenance"]["base_commit"],
             "config_semantic_hash": hashlib.sha256(json.dumps(cfg, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
             "source_config_hashes": {"US": us["config_hash"]}, "source_summary_hashes": {"US": digest(us_path)},
             "summary": "US effective-date membership correction. All 12 original v1 cases and observed blocks retained. The headline stays fixed. A-share backtests and older reports remain unchanged. Retrospective research with orders disabled.",
             "data_versions": us["data_versions"], "input_exclusions": us["input_exclusions"]}
    shutil.copyfile(us_path, output / "US-market_summary.json")
    value["report_md"] = render_report(value)
    (output / "report.md").write_text(value["report_md"], encoding="utf-8")
    write_json(output / "publication.json", value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--market", choices=["US", "CN"])
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--benchmark", type=Path)
    parser.add_argument("--benchmark-version", help="Pin a registered US benchmark; no alias fallback")
    parser.add_argument("--us-summary", type=Path)
    parser.add_argument("--cn-summary", type=Path)
    parser.add_argument("--corrected-us-summary", type=Path, help="Separate effective-member v1 correction; do not merge stale CN")
    parser.add_argument("--config", type=Path, default=ROOT / "config/granville_portfolio_v1.json")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/research/granville-stocks" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:6]))
    args = parser.parse_args()
    if args.corrected_us_summary:
        if args.us_summary or args.cn_summary or args.market:
            parser.error("US correction cannot merge markets or launch a new run")
        result = publish_corrected_us(args.corrected_us_summary, args.output_dir, args.config)
    elif args.us_summary and args.cn_summary:
        result = publish(args.us_summary, args.cn_summary, args.output_dir, args.config)
    elif args.market and args.data_dir and args.benchmark:
        result = run(args.market, args.data_dir, args.benchmark, args.output_dir, args.config, args.benchmark_version)
    else:
        parser.error("Need market/data-dir/benchmark, or both market summaries")
    print(json.dumps({"status": result["status"], "output": str(args.output_dir)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
