"""Attribute a saved Defensive report locally. No optimizer, new decisions or order clients."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from deepstock.data.store import ROOT, DataQualityError, digest, read_clean_csv
from deepstock.defensive import frozen_defensive_config, require_frozen_config
from deepstock.strategy_governance import evaluate_snapshot, load_registry


DEFAULT = ROOT / "artifacts/research/defensive-review-20261225"
GROUPS = {"equities": ["SPY", "QQQ", "IWM"], "duration": ["TLT", "IEF"],
          "gold": ["GLD"], "short_treasury": ["SHY"]}
PINS = {
    "strategy-governance/adaptive-defensive-snapshot.json":
        "f3a89e875d3686c19a5d18175264b3a6f716dd9f62f389fd6a57ac3714979fb7",
    "strategy-governance/adaptive-defensive-latest/summary.json":
        "e3e9ed0fd55d3eec1a3aff32c2e85693f949aa83c295c09dd3443e3a4a10828a",
    "strategy-governance/adaptive-defensive-walkforward/manifest.json":
        "3a9c8442939c7248757846951357326356b9533b6ef7474ccf345be26070b2d8",
    "strategy-governance/adaptive-defensive-walkforward/walkforward_results.csv":
        "f9d74e833b6c72a0627356eea62efe9b7a751252e523b355cd3d07c994e485bf",
    "strategy-governance/adaptive-defensive-latest/daily_results.csv":
        "dce0a89795f4df598e8db6beaa352d199a4d7c6a6a47d50563e467992a84e625",
    "strategy-governance/adaptive-defensive-latest/target_weights.csv":
        "f609d5f9b0408cdb26115b75917a16b11cf13d1f95bad3de6d0e8af0991dbecc",
    "strategy-governance/adaptive-defensive-latest/executed_weights.csv":
        "83b45c67a50d08667911e36cc2455d4733a764eea67a03e19ef213de5e985fc5",
    "norgate/defensive_etf_prices.csv":
        "066deef4cd4add729be7fccf418dca7152f1ddb90e6d387fe5a16b92e98ac69a",
}


def verify(left, right, label):
    if not np.allclose(left, right, atol=1e-10, rtol=1e-10, equal_nan=False):
        raise DataQualityError("Inconsistent " + label)


def daily_components(prices, targets, executed, daily):
    """Prove timing, weights, turnover, fees and net returns from recorded artifacts."""
    policy = frozen_defensive_config()
    dates = daily.index
    if (not dates.is_unique or not dates.is_monotonic_increasing or dates.hasnans or len(dates) < 2
            or any(not x.index.equals(dates) for x in (targets, executed, prices))
            or any(set(x) != set(policy.symbols) or not x.columns.is_unique
                   for x in (targets, executed, prices))
            or any(not np.isfinite(x.to_numpy()).all() for x in (targets, executed, daily, prices))
            or (prices <= 0).any().any() or (targets < 0).any().any()):
        raise DataQualityError("Invalid calendars or values in the saved Defensive files")
    verify(targets.sum(axis=1), 1, "target sums")
    if (targets.drop(columns=[policy.safe_asset]) > policy.max_position_weight + 1e-10).any().any():
        raise DataQualityError("Excess risk weight")
    verify(targets.shift(1, fill_value=0)[executed.columns], executed, "execution lag")
    traded = executed.diff().abs().sum(axis=1)
    verify(traded / 2, daily["turnover"], "turnover")
    fees = traded * policy.transaction_cost_bps / 10000
    verify(fees, daily["transaction_cost"], "trading costs")
    changes = prices.pct_change(fill_method=None)
    changes.iloc[0] = 0
    contributions = executed * changes
    gross = contributions.sum(axis=1)
    net = gross - fees
    verify(gross, daily["portfolio_gross_return"], "gross returns")
    verify(net, daily["portfolio_net_return"], "net returns")
    verify((1 + net).cumprod(), daily["portfolio_equity"], "net wealth")
    verify((1 + changes["SPY"]).cumprod(), daily["benchmark_equity"], "benchmark wealth")
    pieces = pd.DataFrame({key: contributions[cols].sum(axis=1) for key, cols in GROUPS.items()})
    return pieces.assign(fees=-fees, net=net, benchmark=changes["SPY"])


def summarize(data):
    """Scale each contribution by prior net wealth at the start of that session."""
    net, benchmark = data["net"], data["benchmark"]
    equity = (1 + net).cumprod()
    prior = equity.shift(1, fill_value=1.0)
    terms = data[[*GROUPS, "fees"]].mul(prior, axis=0).sum()
    total = float(equity.iloc[-1] - 1)
    verify(terms.sum(), total, "linked contributions")
    vol = net.std(ddof=0)
    return {"from": str(net.index[0].date()), "through": str(net.index[-1].date()),
            "sessions": len(net), "net": total, "gross": float((1 + net - data["fees"]).prod() - 1),
            "benchmark": float((1 + benchmark).prod() - 1), "contribution": terms.to_dict(),
            "sharpe": float(net.mean() / vol * np.sqrt(252)) if vol > 0 else 0.0,
            "max_drawdown": float((equity / equity.cummax() - 1).min())}


def windows(data, table):
    expected = (len(data) - 504) // 252
    if len(table) != expected or expected < 1:
        raise DataQualityError("Unexpected window count")
    result = []
    for i, row in enumerate(table.to_dict("records")):
        start = 504 + 252 * i
        part = summarize(data.iloc[start:start + 252])
        expected_dates = (str(data.index[start - 504].date()), str(data.index[start - 1].date()),
                          part["from"], part["through"])
        if ((row["window"], row["trading_days"]) != (i, 252)
                or tuple(row[x] for x in ("train_start", "train_end", "test_start", "test_end")) != expected_dates):
            raise DataQualityError("Unexpected walk-forward dates")
        for key, field in (("net", "total_return"), ("benchmark", "benchmark_total_return"),
                           ("max_drawdown", "maximum_drawdown"), ("sharpe", "sharpe_ratio")):
            verify(part[key], row[field], field)
        result.append(dict(window=i, **part))
    return result


def benchmark_context(verified):
    """Describe all saved windows by SPY sign, without weighting or reselecting them."""
    result = {}
    for label, sign in (("down", -1), ("flat", 0), ("up", 1)):
        selected = [row for row in verified if np.sign(row["benchmark"]) == sign]
        result[label] = {
            "windows": len(selected),
            "negative_net": sum(row["net"] < 0 for row in selected),
            "negative_gross": sum(row["gross"] < 0 for row in selected),
            "ahead": sum(row["net"] > row["benchmark"] for row in selected),
        }
    if sum(v["windows"] for v in result.values()) != len(verified):
        raise DataQualityError("Missing window benchmark")
    return result


def audit(root):
    paths = {Path(name).name: root / name for name in PINS}

    def validate():
        for name, expected in PINS.items():
            if digest(root / name) != expected:
                raise DataQualityError(f"Changed Defensive evidence in {name}")

    validate()
    snap, wf, summary = [json.loads(paths[key].read_bytes()) for key in
                         ("adaptive-defensive-snapshot.json", "manifest.json", "summary.json")]
    versions = summary["data_versions"]
    for item, field in ((snap, "data_date"), (wf, "actual_to"), (summary, "end")):
        if (item[field] != "2026-12-24" or item["data_versions"] != versions
                or item["config_hash"] != require_frozen_config(item.get("config", summary["config"]))):
            raise DataQualityError("Unmatched observation or policy")
    if summary["daily_sha256"] != digest(paths["daily_results.csv"]):
        raise DataQualityError("Daily hash mismatch")
    source, = versions
    raw = read_clean_csv(paths["defensive_etf_prices.csv"], version=source["version"], parse_dates=["date"])
    prices = raw.pivot(index="date", columns="symbol", values="adjusted_close")
    prices = prices[list(frozen_defensive_config().symbols)].dropna().sort_index()
    tg, ex, daily = [pd.read_csv(paths[f"{name}.csv"], index_col="date", parse_dates=["date"])
                     for name in ("target_weights", "executed_weights", "daily_results")]
    data = daily_components(prices, tg, ex, daily)
    all_windows = windows(data, pd.read_csv(paths["walkforward_results.csv"]))
    failed = [row for row in all_windows if row["net"] < 0]
    last = summarize(data.tail(252))
    if (len(all_windows) != wf["window_count"] or len(failed) != snap["negative_walk_forward_windows"]
            or last["through"] != snap["data_date"] or len(all_windows) != snap["walk_forward_windows"]):
        raise DataQualityError("Summary count or dates differ from the snapshot")
    for key in ("sharpe", "max_drawdown", "sessions"):
        verify(last[key], snap["rolling_oos_" + key], key)
    checks = evaluate_snapshot(snap, load_registry(ROOT / "config/strategy_registry.json"))["checks"]
    validate()
    return {"verified_windows": len(all_windows), "negative": failed, "trailing": last,
            "benchmark_context": benchmark_context(all_windows),
            "failed_checks": sorted(k for k, ok in checks.items() if not ok),
            "source_version": source["version"], "policy": snap["config_hash"],
            "diagnostic_only": True, "orders_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    print(json.dumps(audit(parser.parse_args().root), allow_nan=False, sort_keys=True))


if __name__ == "__main__":
    main()
