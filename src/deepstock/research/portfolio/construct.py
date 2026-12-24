"""Long-only top-N selection with a hold buffer, equal or capped weights.

Ranking is by descending score with ties broken by symbol, so results are
deterministic. A current holding is kept while it stays eligible and its rank
is at most ``exit_rank``; empty slots are filled with the best-ranked eligible
names not held. Long-short books are out of scope for Phase 1.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class BookRule:
    n: int
    exit_rank: int | None = None   # None means no buffer (exit_rank = n)
    max_weight: float | None = None

    def __post_init__(self):
        if self.n < 1:
            raise ValueError("Book size must be positive")
        if self.exit_rank is not None and self.exit_rank < self.n:
            raise ValueError("exit_rank must be at least n")
        if self.max_weight is not None and not 0 < self.max_weight <= 1:
            raise ValueError("A maximum weight must be in (0, 1]")


def ranks(scores: np.ndarray, eligible: np.ndarray, symbols) -> np.ndarray:
    """Rank 1 = best; ineligible or non-finite scores get rank inf."""
    scores = np.asarray(scores, dtype=float)
    ok = eligible & np.isfinite(scores)
    out = np.full(len(scores), np.inf)
    idx = np.flatnonzero(ok)
    if len(idx):
        names = np.asarray(symbols, dtype=str)[idx]
        order = np.lexsort((names, -scores[idx]))
        out[idx[order]] = np.arange(1, len(idx) + 1)
    return out


def select(scores: np.ndarray, eligible: np.ndarray, symbols, held: np.ndarray, rule: BookRule) -> np.ndarray:
    """Boolean mask of the names to hold after this rebalance."""
    rank = ranks(scores, eligible, symbols)
    exit_rank = rule.exit_rank or rule.n
    keep = held & (rank <= exit_rank)
    if keep.sum() > rule.n:  # buffer can't exceed the book size: keep the best-ranked
        kept_idx = np.flatnonzero(keep)
        keep[:] = False
        keep[kept_idx[np.argsort(rank[kept_idx], kind="stable")[: rule.n]]] = True
    free = rule.n - int(keep.sum())
    if free > 0:
        candidates = np.flatnonzero(~keep & np.isfinite(rank))
        chosen = candidates[np.argsort(rank[candidates], kind="stable")[:free]]
        keep[chosen] = True
    return keep


def weights(selected: np.ndarray, rule: BookRule) -> np.ndarray:
    """Equal weights over the selected names, capped at ``max_weight`` (excess stays in cash)."""
    w = np.zeros(len(selected))
    k = int(selected.sum())
    if k == 0:
        return w
    w[selected] = 1.0 / max(k, rule.n)  # a short book leaves cash rather than concentrating
    if rule.max_weight is not None:
        w = np.minimum(w, rule.max_weight)
    return w
