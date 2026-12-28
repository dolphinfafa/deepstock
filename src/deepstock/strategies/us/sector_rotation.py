"""Independent US sector ETF development hypothesis. No operational entry points."""
from __future__ import annotations

import numpy as np

from deepstock.research.portfolio import book, construct
from deepstock.research.portfolio.asof import AsOf


def leadership(panel, rows, spec):
    """At month t compare the last close of t-1 with the last close of t-12."""
    names = panel.symbols
    universe = spec["universe"]
    if (panel.manifest.get("market") != "US" or not set(universe) <= set(names)
            or len(set(universe)) != 9 or spec["child_only"] in universe or spec["reference"] in universe):
        raise ValueError("Expected the registered US fund cohort")
    complete = book.month_end_rows(panel.dates)
    by_month = {panel.dates[i].to_period("M"): i for i in complete}
    if not rows or rows != sorted(set(rows)) or not set(rows) <= set(complete):
        raise ValueError("Require distinct, completed signal months")
    eligible = names.isin(universe)
    rule = construct.BookRule(spec["signal"]["size"])
    empty = np.zeros(len(names), dtype=bool)
    picks = []
    for t in rows:
        view = AsOf(panel, t)
        month = panel.dates[t].to_period("M")

        def adjusted(offset):
            i = by_month.get(month - offset)
            if i is None or i >= t:
                raise ValueError("Missing historical month-end")
            return view.at("close", i)[eligible] * view.at("adj", i)[eligible]

        values = adjusted(spec["signal"]["numerator_months_ago"]) / adjusted(
            spec["signal"]["denominator_months_ago"])
        if not np.isfinite(values).all() or (values <= 0).any():
            raise ValueError("Unusable historical price")
        scores = np.full(len(names), np.nan)
        scores[eligible] = values
        mask = construct.select(scores, eligible, names, empty, rule)
        picks.append(tuple(np.flatnonzero(mask).tolist()))
    return picks


def matched_random(observed, population, rng):
    """Condition on the number of retained funds, never on their realized performance."""
    result = []
    for i, selection in enumerate(observed):
        if not i:
            chosen = rng.choice(population, size=len(selection), replace=False)
        else:
            keep = len(set(selection).intersection(observed[i - 1]))
            previous = result[-1]
            other = [j for j in population if j not in previous]
            chosen = [*rng.choice(previous, size=keep, replace=False),
                      *rng.choice(other, size=len(selection) - keep, replace=False)]
        result.append(tuple(sorted(int(j) for j in chosen)))
    return result


def equal_targets(rows, selections, width):
    targets = []
    for row, group in zip(rows, selections, strict=True):
        if not group or len(set(group)) != len(group) or min(group) < 0 or max(group) >= width:
            raise ValueError("Empty, duplicate or invalid group")
        w = np.zeros(width)
        w[list(group)] = 1 / len(group)
        targets.append((row, w))
    return targets
