"""Statistics for a fixed, open-to-open US ETF development comparison."""
from __future__ import annotations

import numpy as np

from deepstock.research import stats
from . import nulls
from .evaluate import max_drawdown


def account_summary(result):
    book, boundaries = result.account, result.boundaries
    periods = len(boundaries) - 1
    if (periods < 1 or not boundaries.index.is_monotonic_increasing or not boundaries.index.is_unique
            or not np.isfinite(boundaries).all() or (boundaries <= 0).any()
            or abs(book.nav.iloc[0] - boundaries.iloc[0]) > 1e-6
            or abs(book.nav.iloc[-1] - boundaries.iloc[-1]) > 1e-6
            or not np.isfinite(book.nav).all() or (book.nav <= 0).any()
            or not np.isfinite(book.cash).all() or (book.cash < -1e-8).any()):
        raise ValueError("Invalid book or opening boundaries")
    multiple = float(boundaries.iloc[-1] / boundaries.iloc[0])
    average = float(book.nav.iloc[1:-1].mean())
    costs = {k: float(v) for k, v in book.cost_totals().items()}
    return dict(final_usd=float(boundaries.iloc[-1]), total=multiple - 1,
                cagr=multiple ** (12 / periods) - 1, drawdown=max_drawdown(book.nav),
                mean_cash_weight=float((book.cash / book.nav).iloc[1:-1].mean()),
                min_cash=float(book.cash.min()), fills=len(book.trades), shortfalls=len(book.blocked),
                costs=costs, cost_usd=sum(costs.values()), two_sided_usd=book.traded_value(),
                turnover_one_way_pa=.5 * book.traded_value() / average * 12 / periods)


def primary_test(book, reference, lags):
    if not book.boundaries.index.equals(reference.boundaries.index):
        raise ValueError("Mismatched opening boundaries")
    x = book.periods().to_numpy()
    y = reference.periods().to_numpy()
    diff = x - y
    test = stats.ols(diff, np.empty((len(diff), 0)), hac_lags=lags).get("const")
    if not np.isfinite(test["t"]) or test["se"] <= 0:
        raise ValueError("Undefined mean difference statistic")
    years = book.boundaries.index[:-1].year
    folds = {}
    for year in sorted(set(years)):
        mask = years == year
        a, b = float(np.prod(1 + x[mask]) - 1), float(np.prod(1 + y[mask]) - 1)
        folds[str(year)] = dict(intervals=int(mask.sum()), rotation=a, equal=b, difference=a-b)
    mean, se = 12 * test["coef"], 12 * test["se"]
    return dict(n=len(diff), arithmetic_excess_pa=mean, hac_se_pa=se, hac_t=test["t"],
                approx_p=test["p"], approx_ci95_pa=[mean - 1.96 * se, mean + 1.96 * se],
                folds=folds, positive_years=sum(f["difference"] > 0 for f in folds.values()))


def diagnostics(result, reference, factors, trial_count):
    active = (result.periods() - reference.periods()).to_numpy()
    if trial_count != 1:
        raise ValueError("Diagnostic defined only for the single registered study")
    z = (active - active.mean()) / active.std()
    dsr = stats.deflated_sharpe(float(active.mean() / active.std(ddof=1)), len(active),
                                trial_count, 0., float(np.mean(z ** 3)), float(np.mean(z ** 4)))
    # First observation covers the cash-to-entry day. The last exit is an open, not a close.
    net = result.account.nav.pct_change(fill_method=None).iloc[1:-1]
    if not net.index.equals(factors.index):
        raise ValueError("Risk-control dates do not align")
    x = factors.drop(columns="RF")
    fit = stats.ols(net - factors.RF, x, names=list(x), hac_lags=stats.newey_west_lags(len(net)))
    return dict(daily_sessions=len(net), alpha_pa=fit.get("const")["coef"] * 252,
                alpha_t=fit.get("const")["t"], market_beta=fit.get("Mkt-RF")["coef"],
                momentum_loading=fit.get("MOM")["coef"], single_trial_dsr=dsr)


def decision(cases, primary, randomized, spec):
    g = spec["gates"]
    if (len(randomized) != spec["controls"]["draws"] or primary["n"] != spec["intervals"]
            or set(cases) != set(g["positive_cagr_edge_vs_both"])
            or set(primary["folds"]) != set(map(str, range(2015, 2025)))
            or g["strict_null_quantile"] != .95):
        raise ValueError("Incomplete development comparison")
    base = cases["base"]
    match = nulls.compare(primary["arithmetic_excess_pa"], np.array(randomized))
    match["median"] = float(np.median(randomized))
    checks = {
        "mean_excess_t": primary["hac_t"] >= g["primary_min_t"],
        "annual_consistency": primary["positive_years"] >= g["positive_calendar_years"],
        "matched_random": match["passes_p95"],
        "drawdown": base["rotation"]["drawdown"] >= base["spy"]["drawdown"] - g["base_max_drawdown_gap_to_spy"],
    }
    for name, books in cases.items():
        for control in ("equal", "spy"):
            checks[f"{name}_over_{control}"] = books["rotation"]["cagr"] > books[control]["cagr"]
    return dict(checks=checks, matched=match, outcome="review_only" if all(checks.values()) else "shelve")
