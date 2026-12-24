"""Synthetic panels with a known cross-sectional premium (validation only, never evidence).

Daily log return of stock i on day d:
    r = beta_i * market_d + gamma/252 * z_i(d) + idio_i(d)
where ``z`` is a standardised characteristic that is redrawn partly each
month (AR(1) with ``persistence``), published in the panel as field ``z`` at
each month's last close and applied to returns from the next session. A long-only top-N book on ``z`` therefore
earns about ``gamma * (mean z of the book - mean z of the universe)`` a year
over the equal-weight universe. With ``gamma = 0`` there is no premium.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .panel import Panel


def business_days(n: int, start: str = "2015-01-02") -> pd.DatetimeIndex:
    return pd.bdate_range(start, periods=n)


def make_panel(n_symbols: int = 200, n_days: int = 1008, *, gamma: float = 0.0, persistence: float = 0.8,
               idio_vol: float = 0.30, market_vol: float = 0.18, seed: int = 0, price_range=(3.0, 60.0),
               start: str = "2015-01-02", board: str = "main") -> Panel:
    rng = np.random.default_rng(seed)
    dates = business_days(n_days, start)
    symbols = pd.Index([f"{600000 + i:06d}.SH" for i in range(n_symbols)])
    month = dates.year * 12 + dates.month
    z = np.empty((n_days, n_symbols))
    current = rng.standard_normal(n_symbols)
    for d in range(n_days):
        # A new value is published at each month's last close and drives the next month's returns,
        # so a month-end signal sees exactly the characteristic that earns the coming premium.
        z[d] = current
        if d + 1 < n_days and month[d + 1] != month[d]:
            current = persistence * current + np.sqrt(1 - persistence ** 2) * rng.standard_normal(n_symbols)
            z[d] = current
    beta = rng.uniform(0.7, 1.3, n_symbols)
    market = rng.standard_normal(n_days) * market_vol / np.sqrt(252)
    idio = rng.standard_normal((n_days, n_symbols)) * idio_vol / np.sqrt(252)
    # the premium earned on day d uses the characteristic published at the previous close
    z_prev = np.vstack([z[:1], z[:-1]])
    log_r = beta * market[:, None] + gamma / 252 * z_prev + idio
    del z_prev, idio
    first = rng.uniform(*price_range, n_symbols)
    close = first * np.exp(np.cumsum(log_r, axis=0))
    del log_r
    gap = rng.standard_normal((n_days, n_symbols)) * 0.002
    open_ = np.vstack([first[None, :], close[:-1]]) * np.exp(gap)
    del gap
    volume = np.full((n_days, n_symbols), 1e9)
    fields = {"open": open_, "close": close, "adj": np.ones_like(close), "volume": volume,
              "amount": volume * close, "z": z, "float_mcap": np.tile(rng.lognormal(22, 1, n_symbols), (n_days, 1))}
    list_date = pd.Series(pd.Timestamp("2005-01-04"), index=symbols)
    delist_date = pd.Series(pd.NaT, index=symbols, dtype="datetime64[ns]")
    return Panel(dates, symbols, fields, list_date, delist_date, pd.Series(board, index=symbols),
                 {"synthetic": True, "seed": seed, "gamma": gamma})


def z_signal(view) -> np.ndarray:
    return view.row("z")


def trailing_return_signal(lookback: int = 60):
    """A signal built only from past prices (used to show the null has no look-ahead bias)."""
    def signal(view) -> np.ndarray:
        closes = view.history("close", lookback + 1)
        if len(closes) < lookback + 1:
            return np.zeros(closes.shape[1])
        return closes[-1] / closes[0] - 1.0
    return signal


class ZeroCost:
    def order_cost(self, side, shares, price, day=None, tier="base", symbol=""):
        from .costs import CostBreakdown
        return CostBreakdown()
