"""Fast rebalance-period path and the constrained random-portfolio null.

The fast path scores a sequence of selections with rebalance-period returns
(open of each execution session to the next, on the total-return price)
minus a proportional cost on the names changed. It is diagnostic only.
Use the full cash-account path for decisions that require matched fills.

Random portfolios use the same rebalance rows, the same eligible masks
(including the lot-affordability rule), the same book size and the same hold
buffer: only the scores are random.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import construct, execution
from .panel import Panel


def period_returns(panel: Panel, rows: list[int], end: int) -> np.ndarray:
    """Matrix (rebalances x symbols): return from open of row+1 to open of the next execution (or close of ``end``)."""
    if not rows or rows != sorted(set(rows)) or rows[0] < 0 or rows[-1] >= end or end >= len(panel.dates):
        raise ValueError("Invalid control window")
    up, down = panel["limit_up_open"], panel["limit_down_open"]
    def at_open(d, blocked):
        price = panel["open"][d] * panel["adj"][d]
        allowed = ~blocked[d]
        if panel.has("limit_known"):
            allowed &= panel["limit_known"][d]
        return np.where(allowed, price, np.nan)
    out = np.full((len(rows), len(panel.symbols)), np.nan)
    for k, t in enumerate(rows):
        entry = at_open(t + 1, up)
        if k + 1 < len(rows):
            exit_ = at_open(rows[k + 1] + 1, down)
        else:
            exit_ = panel["close"][end] * panel["adj"][end]
        out[k] = exit_ / entry - 1.0
    return out


def fast_path(returns: np.ndarray, selections: list[np.ndarray], eligible: list[np.ndarray],
              cost_rate: float, n: int) -> dict:
    """Per-period book and equal-weight-universe returns, net of a round-trip cost on replaced names."""
    book, bench = [], []
    if (len(returns) != len(selections) or len(eligible) != len(selections)
            or n < 1 or not np.isfinite(cost_rate) or cost_rate < 0):
        raise ValueError("Invalid diagnostic inputs")
    previous = np.zeros(returns.shape[1], dtype=bool)
    for k, chosen in enumerate(selections):
        r = returns[k]
        if not np.isfinite(r[eligible[k]]).all() or not eligible[k].any() or (chosen & ~eligible[k]).any():
            raise ValueError("Use full execution for missing or blocked control prices")
        gross = float(r[chosen].sum() / max(int(chosen.sum()), n)) if chosen.any() else 0.0
        changed = int((chosen & ~previous).sum())
        book.append(gross - cost_rate * changed / n)
        bench.append(float(r[eligible[k]].mean()) if eligible[k].any() else 0.0)
        previous = chosen
    book, bench = np.array(book), np.array(bench)
    return {"book": book, "benchmark": bench, "excess_mean": float((book - bench).mean())}


def random_selections(eligible: list[np.ndarray], symbols, rule: construct.BookRule,
                      rng: np.random.Generator) -> list[np.ndarray]:
    held = np.zeros(len(symbols), dtype=bool)
    out = []
    for mask in eligible:
        chosen = construct.select(rng.random(len(symbols)), mask, symbols, held, rule)
        out.append(chosen)
        held = chosen
    return out


def null_distribution(returns: np.ndarray, eligible: list[np.ndarray], symbols, rule: construct.BookRule,
                      cost_rate: float, draws: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.array([fast_path(returns, random_selections(eligible, symbols, rule, rng), eligible,
                               cost_rate, rule.n)["excess_mean"] for _ in range(draws)])


def null_percentile(observed: float, null: np.ndarray) -> float:
    """Share of null draws strictly below the observed statistic."""
    if not np.isfinite(observed) or null.ndim != 1 or not len(null) or not np.isfinite(null).all():
        raise ValueError("A finite observation and complete null draws are required")
    return float((null < observed).mean())


def compare(observed: float, null: np.ndarray) -> dict:
    """Compare against the actual linear quantile. Ties at the threshold fail."""
    percentile = null_percentile(observed, null)
    threshold = float(np.quantile(null, .95, method="linear"))
    return {"draws": len(null), "percentile": percentile, "p95": threshold,
            "passes_p95": bool(observed > threshold),
            "empirical_p": float((1 + np.count_nonzero(null >= observed)) / (len(null) + 1))}


def simulated_distribution(panel: Panel, eligible: dict[int, np.ndarray], rule: construct.BookRule,
                           benchmark: pd.Series, cfg: execution.ExecConfig, costs, *, draws: int,
                           seed: int, end: int | None = None) -> np.ndarray:
    """Independent scores with identical account constraints and annualized arithmetic excess."""
    rows = sorted(eligible)
    end = len(panel.dates) - 1 if end is None else end
    if (type(draws) is not int or draws < 1 or not rows or rows[0] < 0 or rows[-1] >= end
            or end >= len(panel.dates) or not benchmark.index.equals(panel.dates[rows[0] + 1:end + 1])
            or not np.isfinite(benchmark.to_numpy()).all()):
        raise ValueError("The control benchmark must match every simulated session")
    masks = [np.asarray(eligible[t]) for t in rows]
    if any(x.shape != (len(panel.symbols),) or x.dtype != bool or not x.any() for x in masks):
        raise ValueError("A nonempty eligibility mask is required on every rebalance")
    rng = np.random.default_rng(seed)
    values = np.empty(draws)
    for i in range(draws):
        chosen = random_selections(masks, panel.symbols, rule, rng)
        targets = [(t, construct.weights(selected, rule)) for t, selected in zip(rows, chosen, strict=True)]
        result = execution.simulate(panel, targets, cfg, costs, end=end)
        nav = result.nav.to_numpy()
        if not np.isfinite(nav).all() or (nav <= 0).any():
            raise ValueError("Invalid simulated control account")
        values[i] = 252 * np.mean(nav[1:] / nav[:-1] - 1 - benchmark.to_numpy())
    return values
