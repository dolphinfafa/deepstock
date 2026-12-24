"""Evidence statistics for a simulated book against a benchmark."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from deepstock.research import stats

from .panel import Panel

DAYS = 252


def equal_weight_benchmark(panel: Panel, eligible: dict[int, np.ndarray], end: int,
                           *, terminal_haircut: float = 0.0) -> pd.Series:
    """Gross fractional book rebalanced only at the next open.

    The prior book owns the overnight move. An unavailable entry stays in
    cash. A locked exit keeps its exposure until a later rebalance or a
    terminal event. Scale buys to actual cash after realizable sales.
    """
    rows = sorted(eligible)
    if not rows or rows[0] < 0 or rows[-1] >= end or end >= len(panel.dates) or not 0 <= terminal_haircut <= 1:
        raise ValueError("Invalid benchmark window or terminal haircut")
    size = len(panel.symbols)
    positions = np.zeros(size)
    cash = nav = 1.0
    series = []
    blocked_entries = blocked_exits = 0
    adj, close = panel.marking_adjustment, panel.valuation_close
    up, down = panel["limit_up_open"], panel["limit_down_open"]
    terminal = panel.delist_date.to_numpy(dtype="datetime64[ns]")
    for d in range(rows[0] + 1, end + 1):
        gone = terminal < panel.dates[d].to_datetime64()
        liquidate = (positions > 0) & gone
        if liquidate.any():
            cash += float(positions[liquidate] @ (close[d - 1, liquidate] * adj[d - 1, liquidate])) * (1 - terminal_haircut)
            positions[liquidate] = 0
        if d - 1 in eligible:
            mask = np.asarray(eligible[d - 1])
            if mask.dtype != bool or mask.shape != (size,) or not mask.any():
                raise ValueError("Missing or malformed benchmark eligibility")
            price = panel["open"][d] * panel["adj"][d]
            can_trade = np.isfinite(price) & ~gone
            held = positions > 0
            if panel.has("limit_known") and (can_trade & (held | mask) & ~panel["limit_known"][d]).any():
                raise ValueError("Unknown price limit on benchmark execution")
            marks = np.where(can_trade, price, close[d - 1] * adj[d - 1])
            values = np.zeros(size)
            values[held] = positions[held] * marks[held]
            target = mask * ((cash + values.sum()) / mask.sum())
            sell = (values > target) & can_trade & ~down[d]
            buy = (target > values) & can_trade & ~up[d]
            blocked_exits += int(((values > target + 1e-14) & ~sell).sum())
            blocked_entries += int(((target > values + 1e-14) & ~buy).sum())
            cash += float((values[sell] - target[sell]).sum())
            positions[sell] = target[sell] / price[sell]
            buys = target[buy] - values[buy]
            if buys.size:
                buys *= min(1., max(cash, 0.) / buys.sum())
                positions[buy] += buys / price[buy]
                cash -= float(buys.sum())
        held = positions > 0
        new_nav = cash + float(positions[held] @ (close[d, held] * adj[d, held]))
        if not math.isfinite(new_nav) or new_nav <= 0 or cash < -1e-10:
            raise ValueError("Invalid benchmark mark or cash")
        series.append(new_nav / nav - 1.)
        nav = new_nav
    result = pd.Series(series, index=panel.dates[rows[0] + 1:end + 1], name="eligible_benchmark")
    result.attrs.update(blocked_entries=blocked_entries, blocked_exits=blocked_exits)
    return result


def max_drawdown(nav: pd.Series) -> float:
    return float((nav / nav.cummax() - 1.0).min())


def summarise(nav: pd.Series, benchmark: pd.Series, *, trades: pd.DataFrame | None = None) -> dict:
    """Annualised return, risk and excess versus the benchmark with HAC t-statistics."""
    if not np.isfinite(nav).all() or (nav <= 0).any() or not nav.index.is_monotonic_increasing or nav.index.has_duplicates:
        raise ValueError("NAV must be finite, positive and ordered by unique session")
    r = nav.pct_change(fill_method=None).iloc[1:]
    b = benchmark.reindex(r.index)
    if not np.isfinite(b).all():
        raise ValueError("Benchmark coverage is incomplete")
    if len(r) < stats.MIN_OBSERVATIONS:
        raise ValueError("Too few sessions to evaluate")
    excess = r - b
    lags = stats.newey_west_lags(len(r))
    mean_test = stats.ols(excess.to_numpy(), np.empty((len(r), 0)), hac_lags=lags)
    beta_fit = stats.ols(r.to_numpy(), b.to_numpy(), names=("benchmark",), hac_lags=lags)
    years = (nav.index[-1] - nav.index[0]).days / 365.25
    yearly = (1 + r).groupby(r.index.year).prod() - (1 + b).groupby(b.index.year).prod()
    out = {
        "sessions": int(len(r)),
        "cagr": float((nav.iloc[-1] / nav.iloc[0]) ** (1 / years) - 1) if years > 0 else float("nan"),
        "vol": float(r.std() * math.sqrt(DAYS)),
        "sharpe": float(r.mean() / r.std() * math.sqrt(DAYS)) if r.std() > 0 else float("nan"),
        "max_drawdown": max_drawdown(nav),
        "excess_mean_annual": float(excess.mean() * DAYS),
        "excess_t_hac": float(mean_test.t[0]),
        "excess_p": float(mean_test.p[0]),
        "tracking_error": float(excess.std() * math.sqrt(DAYS)),
        "beta": beta_fit.get("benchmark")["coef"],
        "alpha_annual": float(beta_fit.coef[0] * DAYS),
        "alpha_t_hac": float(beta_fit.t[0]),
        "yearly_excess": {int(k): v for k, v in yearly.items()},
        "positive_year_share": float((yearly > 0).mean()) if len(yearly) else float("nan"),
        "hac_lags": lags,
    }
    if trades is not None and not trades.empty:
        avg_nav = float(nav.mean())
        traded = float((trades["shares"] * trades["price"]).sum())
        out["turnover_annual"] = traded / avg_nav / years / 2.0 if years > 0 else float("nan")
        out["cost_drag_annual"] = {k: float(trades[k].sum()) / avg_nav / years
                                   for k in ("commission", "taxes", "fees", "slippage")}
        out["cost_drag_annual"]["total"] = sum(out["cost_drag_annual"].values())
    return out


def stage1_gate(summary: dict, null_percentile: float, gate: dict, *, stress_summary: dict | None = None,
                null_comparison: dict | None = None) -> dict:
    """Apply a preregistered Stage 1 gate; every criterion is reported, the pass is their conjunction."""
    checks = {
        "excess_t": summary["excess_t_hac"] >= gate["excess_t_min"],
        "net_excess_positive": summary["excess_mean_annual"] > 0,
        "null_percentile": null_percentile >= gate["null_percentile_min"],
        "positive_years": summary["positive_year_share"] >= gate["positive_year_share_min"],
    }
    if "gross_over_cost_multiple" in gate:
        drag = summary.get("cost_drag_annual", {}).get("total", math.nan)
        gross = summary["excess_mean_annual"] + drag
        checks["gross_over_cost"] = math.isfinite(drag) and drag >= 0 and gross >= gate["gross_over_cost_multiple"] * drag
    if stress_summary is not None or gate.get("require_stress"):
        stress = (stress_summary or {}).get("excess_mean_annual", math.nan)
        checks["stress_excess_positive"] = math.isfinite(stress) and stress > 0
    if "development_years" in gate:
        years = summary.get("yearly_excess") or {}
        checks["yearly_coverage"] = bool(
            len(years) == gate["development_years"] and years and all(math.isfinite(v) for v in years.values())
            and max(map(int, years)) - min(map(int, years)) + 1 == len(years)
            and len(set(map(int, years))) == len(years)
            and math.isclose(sum(v > 0 for v in years.values()) / len(years), summary["positive_year_share"])
        )
    if null_comparison is not None:
        p95 = null_comparison.get("p95", math.nan)
        checks["strict_null_quantile"] = (math.isfinite(p95) and summary["excess_mean_annual"] > p95
                                          and null_comparison.get("percentile") == null_percentile
                                          and null_comparison.get("passes_p95") is True)
    checks["valid_statistics"] = (0 <= null_percentile <= 1 and 0 <= summary["positive_year_share"] <= 1
                                  and math.isfinite(summary["excess_mean_annual"]) and math.isfinite(summary["excess_t_hac"]))
    return {"checks": checks, "passed": all(checks.values())}
