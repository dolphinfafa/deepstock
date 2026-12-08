"""Placebo nulls for event studies: pseudo-event dates and size-matched random firms."""
from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd


def pseudo_event_sessions(events: pd.DataFrame, sessions: pd.DatetimeIndex, exclusions: dict[str, set],
                          rng: np.random.Generator, *, radius: int = 250, guard: int = 10) -> pd.DataFrame:
    """One placebo draw: each event moves to a random session of the same firm.

    The placebo session lies within ``radius`` sessions of the real one and more
    than ``guard`` sessions from every session in ``exclusions[symbol]`` (all
    same-family events of that firm). Events with no admissible session are
    dropped from the draw and counted in ``attrs['dropped']``.
    """
    sessions = pd.DatetimeIndex(sessions)
    position = {day: i for i, day in enumerate(sessions)}
    blocked_cache: dict[str, np.ndarray] = {}
    rows, dropped = [], 0
    for record in events.to_dict("records"):
        symbol = record["symbol"]
        center = position.get(pd.Timestamp(record["session"]).normalize())
        if center is None:
            dropped += 1
            continue
        if symbol not in blocked_cache:
            mask = np.zeros(len(sessions), dtype=bool)
            for day in exclusions.get(symbol, ()):
                i = position.get(pd.Timestamp(day).normalize())
                if i is not None:
                    mask[max(0, i - guard): i + guard + 1] = True
            blocked_cache[symbol] = mask
        lo, hi = max(0, center - radius), min(len(sessions) - 1, center + radius)
        candidates = np.flatnonzero(~blocked_cache[symbol][lo: hi + 1]) + lo
        if not len(candidates):
            dropped += 1
            continue
        rows.append({**record, "session": sessions[int(rng.choice(candidates))], "real_session": record["session"]})
    out = pd.DataFrame(rows, columns=[*events.columns, "real_session"])
    out.attrs["dropped"] = dropped
    return out


def random_firm_draw(events: pd.DataFrame, candidates_for: Callable[[dict], list[str]],
                     rng: np.random.Generator) -> pd.DataFrame:
    """One placebo draw: same session, a random firm from ``candidates_for(event)``.

    The callable returns PIT universe members on that session in the event
    firm's size decile, excluding firms with a same-family event nearby.
    """
    rows, dropped = [], 0
    for record in events.to_dict("records"):
        pool = [s for s in candidates_for(record) if s != record["symbol"]]
        if not pool:
            dropped += 1
            continue
        rows.append({**record, "symbol": pool[int(rng.integers(len(pool)))], "real_symbol": record["symbol"]})
    out = pd.DataFrame(rows, columns=[*events.columns, "real_symbol"])
    out.attrs["dropped"] = dropped
    return out


def null_distribution(statistic: Callable[[pd.DataFrame], float], draw: Callable[[np.random.Generator], pd.DataFrame],
                      *, draws: int = 1000, seed: int = 20261208) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.array([statistic(draw(rng)) for _ in range(draws)], dtype=float)


def null_percentile(observed: float, null: np.ndarray, direction: int = 1) -> dict:
    """Where the observed statistic falls in the null; passes if beyond the 95th percentile."""
    values = direction * np.asarray(null, dtype=float)
    values = values[np.isfinite(values)]
    if not len(values):
        raise ValueError("Empty null distribution")
    signed = direction * observed
    p95 = float(np.quantile(values, 0.95))
    return {"observed": observed, "null_p95_signed": p95, "empirical_p": float((1 + (values >= signed).sum()) / (1 + len(values))),
            "passes_p95": bool(signed > p95), "draws": int(len(values))}
