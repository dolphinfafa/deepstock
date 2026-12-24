"""Evidence statistics for a simulated book against a benchmark."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from deepstock.research import stats

from .panel import Panel, last_valid

DAYS = 252


def equal_weight_benchmark(panel: Panel, eligible: dict[int, np.ndarray], end: int) -> pd.Series:
    """Daily equal-weight total return of each rebalance's eligible set, held from the next session.

    Returns are close-to-close on the total-return price; a name with no close
    that day contributes zero (suspension) and drops out after delisting.
    """
    tr = last_valid(panel.total_return_price())
    daily = tr[1:] / tr[:-1] - 1.0
    rows = sorted(eligible)
    out = pd.Series(np.nan, index=panel.dates)
    for i, t in enumerate(rows):
        stop = rows[i + 1] if i + 1 < len(rows) else end
        members = eligible[t]
        if not members.any():
            continue
        for d in range(t + 1, stop + 1):
            r = daily[d - 1, members]
            out.iloc[d] = float(np.nanmean(np.where(np.isfinite(r), r, 0.0)))
    return out.iloc[rows[0] + 1: end + 1]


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


def stage1_gate(summary: dict, null_percentile: float, gate: dict, *, stress_summary: dict | None = None) -> dict:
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
    checks["valid_statistics"] = (0 <= null_percentile <= 1 and 0 <= summary["positive_year_share"] <= 1
                                  and math.isfinite(summary["excess_mean_annual"]) and math.isfinite(summary["excess_t_hac"]))
    return {"checks": checks, "passed": all(checks.values())}
