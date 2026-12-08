"""Calendar-time portfolios of open event positions and factor-model alpha."""
from __future__ import annotations

import numpy as np
import pandas as pd

from deepstock.research.stats import newey_west_lags, ols


def daily_position_returns(prices: dict[str, pd.DataFrame], symbol: str, entry, exit_) -> pd.Series:
    """Entry day open-to-close, then close-to-close through the exit session (TR-adjusted)."""
    frame = prices[symbol]
    entry, exit_ = pd.Timestamp(entry).normalize(), pd.Timestamp(exit_).normalize()
    window = frame.loc[(frame.index >= entry) & (frame.index <= exit_)]
    if window.empty or entry not in window.index:
        return pd.Series(dtype=float)
    closes = window["adjusted_close"].astype(float)
    returns = closes.pct_change(fill_method=None)
    returns.iloc[0] = closes.iloc[0] / float(window.at[entry, "adjusted_open"]) - 1.0
    return returns.dropna()


def portfolio_returns(positions: pd.DataFrame, prices: dict[str, pd.DataFrame], *, min_positions: int = 1) -> pd.DataFrame:
    """Equal-weight daily return of all open positions, signed by ``direction``.

    ``positions`` needs symbol, session (entry), exit_session and direction.
    Days with fewer than ``min_positions`` open positions are dropped.
    """
    pieces = []
    for record in positions.to_dict("records"):
        series = daily_position_returns(prices, record["symbol"], record["session"], record["exit_session"])
        if len(series):
            pieces.append(pd.DataFrame({"date": series.index, "ret": record["direction"] * series.to_numpy()}))
    if not pieces:
        return pd.DataFrame(columns=["ret", "positions"])
    stacked = pd.concat(pieces, ignore_index=True)
    grouped = stacked.groupby("date")["ret"].agg(["mean", "count"]).rename(columns={"mean": "ret", "count": "positions"})
    return grouped[grouped["positions"] >= min_positions]


def factor_alpha(portfolio: pd.Series, factors: pd.DataFrame, columns=("Mkt-RF",), *, subtract_rf: bool = True,
                 periods_per_year: int = 252) -> dict:
    """Regress daily portfolio (excess) returns on factor columns with Newey-West errors."""
    joined = pd.concat([portfolio.rename("ret"), factors], axis=1, join="inner").dropna()
    y = joined["ret"] - (joined["RF"] if subtract_rf else 0.0)
    result = ols(y.to_numpy(), joined[list(columns)].to_numpy(), list(columns),
                 hac_lags=newey_west_lags(len(joined)))
    alpha = result.get("const")
    return {"alpha_daily": alpha["coef"], "alpha_t": alpha["t"], "alpha_p": alpha["p"],
            "alpha_annual": alpha["coef"] * periods_per_year, "n_days": result.n,
            "loadings": {c: result.get(c)["coef"] for c in columns}}


def sharpe_per_period(returns) -> float:
    x = np.asarray(returns, dtype=float)
    sd = float(np.std(x, ddof=1))
    return float(np.mean(x)) / sd if sd > 0 else float("nan")
