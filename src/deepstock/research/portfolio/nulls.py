"""Fast rebalance-period path and the constrained random-portfolio null.

The fast path scores a sequence of selections with rebalance-period returns
(open of each execution session to the next, on the total-return price)
minus a proportional cost on the names changed. It is used for the null
distribution, where the exact simulator would be too slow for 1,000 draws;
``tests`` confirm that it tracks the exact simulator.

Random portfolios use the same rebalance rows, the same eligible masks
(including the lot-affordability rule), the same book size and the same hold
buffer: only the scores are random.
"""
from __future__ import annotations

import numpy as np

from . import construct
from .panel import Panel, last_valid


def period_returns(panel: Panel, rows: list[int], end: int) -> np.ndarray:
    """Matrix (rebalances x symbols): return from open of row+1 to open of the next execution (or close of ``end``)."""
    tr_open = panel["open"] * panel["adj"]
    tr_close = last_valid(panel.total_return_price())
    tr_open_ff = np.where(np.isfinite(tr_open), tr_open, np.nan)
    out = np.full((len(rows), len(panel.symbols)), np.nan)
    for k, t in enumerate(rows):
        entry = tr_open_ff[t + 1]
        entry = np.where(np.isfinite(entry), entry, tr_close[t])   # suspended at entry: priced at last close
        if k + 1 < len(rows):
            nxt = tr_open_ff[rows[k + 1] + 1]
            exit_ = np.where(np.isfinite(nxt), nxt, tr_close[rows[k + 1]])
        else:
            exit_ = tr_close[end]
        out[k] = exit_ / entry - 1.0
    return out


def fast_path(returns: np.ndarray, selections: list[np.ndarray], eligible: list[np.ndarray],
              cost_rate: float, n: int) -> dict:
    """Per-period book and equal-weight-universe returns, net of a round-trip cost on replaced names."""
    book, bench = [], []
    previous = np.zeros(returns.shape[1], dtype=bool)
    for k, chosen in enumerate(selections):
        r = np.nan_to_num(returns[k], nan=0.0)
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
    return float((null < observed).mean())
