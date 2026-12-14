"""Rebalance calendar and the signal -> universe -> selection loop.

``build_targets`` produces the (signal row, weights) list for the simulator
and keeps, for every rebalance, the eligible mask and the universe report,
so benchmarks and nulls use exactly the same eligible sets.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from . import construct, universe
from .asof import AsOf, Fundamentals
from .panel import Panel

Signal = Callable[[AsOf], np.ndarray]


def month_end_rows(dates: pd.DatetimeIndex, start=None, end=None) -> list[int]:
    """Rows of the last session of each month inside [start, end] that have a following session."""
    frame = pd.Series(np.arange(len(dates)), index=dates)
    if start is not None:
        frame = frame[frame.index >= pd.Timestamp(start)]
    if end is not None:
        frame = frame[frame.index <= pd.Timestamp(end)]
    rows = frame.groupby([frame.index.year, frame.index.month]).max().tolist()
    return [r for r in rows if r + 1 < len(dates)]


@dataclass
class Plan:
    rows: list[int]
    targets: list[tuple[int, np.ndarray]]
    eligible: dict[int, np.ndarray]
    selected: dict[int, np.ndarray]
    reports: dict[int, list[dict]]


def build_targets(panel: Panel, signal: Signal, steps: list[universe.Step], rule: construct.BookRule,
                  rows: list[int], *, fundamentals: Fundamentals | None = None,
                  cutoff: Callable[[pd.Timestamp], pd.Timestamp] | None = None) -> Plan:
    held = np.zeros(len(panel.symbols), dtype=bool)
    plan = Plan(list(rows), [], {}, {}, {})
    for t in rows:
        view = AsOf(panel, t, fundamentals, cutoff(panel.dates[t]) if cutoff else None)
        eligible, report = universe.apply(view, steps)
        scores = np.asarray(signal(view), dtype=float)
        if scores.shape != (len(panel.symbols),):
            raise ValueError("Signal must return one score per panel symbol")
        chosen = construct.select(scores, eligible, panel.symbols, held, rule)
        plan.targets.append((t, construct.weights(chosen, rule)))
        plan.eligible[t], plan.selected[t], plan.reports[t] = eligible, chosen, report
        held = chosen
    return plan
