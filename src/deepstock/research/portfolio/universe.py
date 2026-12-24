"""Composable point-in-time universe filters evaluated on an ``AsOf`` view.

Each filter returns a boolean mask over panel symbols. ``apply`` runs them in
order and records how many symbols each one removed, so every rebalance can
report why names were excluded.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Callable

import numpy as np

from .asof import AsOf

Filter = Callable[[AsOf], np.ndarray]

# Owner decision 2026-12-14: the A-share account has no ChiNext permission, and
# STAR and BSE need CNY 500k in assets. All three boards are excluded.
CN_EXCLUDED_BOARDS = ("chinext", "star", "bse")
_CN_BOARD_PATTERNS = (
    ("star", re.compile(r"^(688|689)\d{3}\.SH$")),
    ("chinext", re.compile(r"^(300|301|302)\d{3}\.SZ$")),
    ("bse", re.compile(r"^(4\d{5}|8\d{5}|920\d{3})\.BJ$")),
    ("main", re.compile(r"^(60\d{4}\.SH|00\d{4}\.SZ)$")),
)


def cn_board(symbol: str) -> str:
    """Board of an A-share code (``main``, ``chinext``, ``star``, ``bse`` or ``other``)."""
    for board, pattern in _CN_BOARD_PATTERNS:
        if pattern.match(symbol):
            return board
    return "other"


@dataclass(frozen=True)
class Step:
    name: str
    rule: Filter


def present(view: AsOf) -> np.ndarray:
    """Has a close on the signal session and is not past its delisting date."""
    return np.isfinite(view.row("close")) & ~view.delisted()


def listed_at_least(days: int) -> Filter:
    def rule(view: AsOf) -> np.ndarray:
        listed = view.listed_days()
        return np.nan_to_num(listed, nan=-1) >= days
    return rule


def not_st(view: AsOf) -> np.ndarray:
    if not view._panel.has("st"):
        raise ValueError("ST exclusion needs explicit point-in-time flags")
    normal = ~view.row("st")
    if view._panel.has("st_known"):
        normal &= view.row("st_known")
    return normal


def boards_excluded(boards=CN_EXCLUDED_BOARDS) -> Filter:
    def rule(view: AsOf) -> np.ndarray:
        board = view._panel.board.reindex(view.symbols).to_numpy(dtype=str)
        return ~np.isin(board, list(boards))
    return rule


def min_price(floor: float) -> Filter:
    def rule(view: AsOf) -> np.ndarray:
        return np.nan_to_num(view.row("close"), nan=0.0) >= floor
    return rule


def min_adv(floor: float, lookback: int = 20) -> Filter:
    """Mean traded value over the lookback (missing sessions count as zero)."""
    def rule(view: AsOf) -> np.ndarray:
        amounts = np.nan_to_num(view.history("amount", lookback), nan=0.0)
        return amounts.mean(axis=0) >= floor
    return rule


def size_percentile_above(pct: float, field: str = "float_mcap") -> Filter:
    """Drop the smallest ``pct`` share of the symbols that pass the earlier steps (see ``apply``)."""
    if not 0 <= pct < 1:
        raise ValueError("Size percentile must be in [0, 1)")
    def rule(view: AsOf) -> np.ndarray:
        return np.nan_to_num(view.row(field), nan=-np.inf)
    rule.relative_percentile = pct  # type: ignore[attr-defined]
    return rule


def lot_affordable(target_value: float, lot: int = 100, max_lot_share: float = 0.25) -> Filter:
    """One lot may cost at most ``max_lot_share`` of the target position (owner rule: 25%)."""
    def rule(view: AsOf) -> np.ndarray:
        close = np.nan_to_num(view.row("close"), nan=np.inf)
        return close * lot <= max_lot_share * target_value
    return rule


def apply(view: AsOf, steps: list[Step]) -> tuple[np.ndarray, list[dict]]:
    """Run filters in order; returns the final mask and per-step exclusion counts."""
    mask = np.ones(len(view.symbols), dtype=bool)
    report = []
    for step in steps:
        before = int(mask.sum())
        values = np.asarray(step.rule(view))
        if values.shape != mask.shape:
            raise ValueError(f"Filter {step.name} must return one value per symbol")
        pct = getattr(step.rule, "relative_percentile", None)
        if pct is not None:
            valid = np.isfinite(values) & (values > 0)
            candidates = values[mask & valid]
            threshold = np.quantile(candidates, pct) if len(candidates) and pct else 0
            values = valid & (values > threshold)
        elif values.dtype != bool:
            raise ValueError(f"Filter {step.name} must return a boolean mask")
        mask &= np.asarray(values, dtype=bool)
        report.append({"step": step.name, "removed": before - int(mask.sum()), "remaining": int(mask.sum())})
    return mask, report
