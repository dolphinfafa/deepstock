"""Capital-aware daily execution simulator for a long-only cash account.

Timeline: a book decided on signal session ``t`` (using data up to its close)
is sized with ``close[t]`` and NAV at that close, and traded at the open of
session ``t+1``. Sells run before buys. An order that can't fill (no open
price, open at the limit, T+1, capacity) is retried at later opens for at most
``max_retry_sessions`` sessions and every block is logged; a new rebalance
replaces pending orders. With persistent_exits a full liquidation survives
both the retry limit and later rebalances until filled or delisted.

Holdings use whole lots unless fractional sizing is enabled. Corporate actions apply through the
adjustment factor ratio, so splits and bonus shares scale the share count and
cash dividends are reinvested as fractional shares (dividend tax and odd-lot
handling of dividends are not modelled in Phase 1). A holding past its
delisting date is closed at its last valid close, less ``terminal_haircut``.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .costs import BUY, SELL, lot_shares
from .panel import Panel


@dataclass(frozen=True)
class ExecConfig:
    capital: float
    lot: int = 100
    tier: str = "base"
    max_retry_sessions: int = 5
    capacity_fraction: float = 0.01     # of the prior session's share volume
    terminal_haircut: float = 0.0       # adverse haircut on delisting (stress: 0.3)
    sizing_cost_buffer: float = 0.003   # cash kept for costs when sizing buys
    persistent_exits: bool = False
    fractional: bool = False

    def __post_init__(self):
        if (not np.isfinite(self.capital) or self.capital <= 0 or type(self.lot) is not int or self.lot < 1
                or type(self.max_retry_sessions) is not int or self.max_retry_sessions < 1
                or not 0 < self.capacity_fraction <= 1 or not 0 <= self.terminal_haircut <= 1
                or type(self.persistent_exits) is not bool or type(self.fractional) is not bool
                or not 0 <= self.sizing_cost_buffer < 1 or self.tier not in ("base", "stress")):
            raise ValueError("Invalid execution capital, lot, tier, capacity, retry or haircut")


@dataclass
class SimResult:
    nav: pd.Series
    cash: pd.Series
    trades: pd.DataFrame
    blocked: pd.DataFrame
    holdings: dict = field(default_factory=dict)  # signal date -> {symbol: shares} after fills settle

    def cost_totals(self) -> dict:
        if self.trades.empty:
            return {"commission": 0.0, "taxes": 0.0, "fees": 0.0, "slippage": 0.0}
        return {k: float(self.trades[k].sum()) for k in ("commission", "taxes", "fees", "slippage")}

    def traded_value(self) -> float:
        return 0.0 if self.trades.empty else float((self.trades["shares"] * self.trades["price"]).sum())


def simulate(panel: Panel, targets: list[tuple[int, np.ndarray]], cfg: ExecConfig, costs, *, end: int | None = None) -> SimResult:
    """Run the book. ``targets`` is a list of (signal row, weight vector) in increasing row order."""
    if not targets:
        raise ValueError("At least one rebalance is required")
    rows = [t for t, _ in targets]
    if rows != sorted(set(rows)):
        raise ValueError("Rebalance rows must be strictly increasing")
    T, N = panel.shape
    end = T - 1 if end is None else end
    if rows[0] < 0 or end >= T or rows[-1] + 1 > end:
        raise ValueError("The last rebalance has no execution session inside the run")
    open_, close, volume = panel["open"], panel["close"], panel["volume"]
    close_ff = panel.valuation_close
    adj_ff = panel.marking_adjustment
    lim_up, lim_down = panel["limit_up_open"], panel["limit_down_open"]
    symbols = panel.symbols.astype(str).to_numpy()
    delist = panel.delist_date.values.astype("datetime64[ns]")
    dates = panel.dates

    cash = float(cfg.capital)
    shares = np.zeros(N)
    pending: dict[int, tuple[float, int]] = {}   # symbol index -> (signed shares outstanding, sessions tried)
    trades, blocked, holdings = [], [], {}
    nav_values, cash_values = [], []
    by_row = dict(targets)
    start = rows[0]

    def mark(d: int) -> float:
        held = shares > 0
        marks = close_ff[d, held]
        if not np.isfinite(marks).all():
            raise ValueError("An open holding lacks a verified valuation")
        return cash + float(shares[held] @ marks)

    def log_trade(d, j, side, qty, price, cb, reason):
        trades.append({"date": dates[d], "symbol": symbols[j], "side": side, "shares": qty, "price": price,
                       "commission": cb.commission, "taxes": cb.taxes, "fees": cb.fees, "slippage": cb.slippage,
                       "reason": reason})

    for d in range(start, end + 1):
        if d > start:
            # terminal events: holdings past their delisting date
            gone = ~np.isnat(delist) & (delist < np.datetime64(dates[d].to_datetime64()))
            for j in np.flatnonzero(gone & (shares > 0)):
                price = close_ff[d - 1, j]
                proceeds = shares[j] * price * (1.0 - cfg.terminal_haircut)
                cash += proceeds
                trades.append({"date": dates[d], "symbol": symbols[j], "side": SELL, "shares": shares[j],
                               "price": price * (1.0 - cfg.terminal_haircut), "commission": 0.0, "taxes": 0.0,
                               "fees": 0.0, "slippage": 0.0, "reason": "terminal"})
                shares[j] = 0.0
                pending.pop(j, None)
            ratio = adj_ff[d] / adj_ff[d - 1]
            ok = np.isfinite(ratio) & (shares > 0)
            shares[ok] *= ratio[ok]
            for j in list(pending):
                qty, tries = pending[j]
                if gone[j]:
                    blocked.append({"date": dates[d], "symbol": symbols[j], "side": BUY if qty > 0 else SELL,
                                    "shares": abs(qty), "reason": "delisted", "attempt": tries + 1})
                    pending.pop(j)
                elif np.isfinite(ratio[j]) and ratio[j] != 1.0:
                    # Pending quantities use signal-date share units, including a full exit.
                    adjusted = qty * ratio[j]
                    if qty > 0 and not cfg.fractional:
                        adjusted = np.floor(adjusted / cfg.lot) * cfg.lot
                    if adjusted:
                        pending[j] = (adjusted, tries)
                    else:
                        pending.pop(j)
            # execute orders at this open
            bought_today = np.zeros(N, dtype=bool)
            cap = cfg.capacity_fraction * np.nan_to_num(volume[d - 1], nan=0.0)
            for side in (SELL, BUY):
                for j in sorted(pending):
                    qty, tries = pending[j]
                    if (qty < 0) != (side == SELL):
                        continue
                    liquidation = cfg.persistent_exits and side == SELL and -qty >= shares[j] - 1e-9
                    expire = not liquidation and tries + 1 >= cfg.max_retry_sessions
                    price = open_[d, j]
                    reason = None
                    if not np.isfinite(price):
                        reason = "no_open"
                    elif panel.has("limit_known") and not panel["limit_known"][d, j]:
                        raise ValueError("Cannot simulate an open with unknown price limits")
                    elif side == BUY and lim_up[d, j]:
                        reason = "limit_up"
                    elif side == SELL and lim_down[d, j]:
                        reason = "limit_down"
                    want = abs(qty)
                    if reason is None:
                        if side == SELL:
                            fill = min(want, shares[j], cap[j]) if not bought_today[j] else 0.0
                            if not cfg.fractional and fill < shares[j] - 1e-9:
                                fill = np.floor(fill / cfg.lot) * cfg.lot
                            if fill <= 0:
                                reason = "t_plus_1" if bought_today[j] else "capacity"
                        elif cfg.fractional:
                            fill = min(want, cap[j])
                            if fill > 0:
                                cb = costs.order_cost(BUY, fill, price, dates[d], cfg.tier, symbols[j])
                                if fill * price + cb.total > cash:
                                    lo, hi = 0., fill
                                    for _ in range(48):
                                        mid = (lo + hi) / 2
                                        fee = costs.order_cost(BUY, mid, price, dates[d], cfg.tier, symbols[j])
                                        if mid * price + fee.total <= cash:
                                            lo = mid
                                        else:
                                            hi = mid
                                    fill = lo
                            if fill <= 1e-9:
                                reason = "cash" if cap[j] > 0 else "capacity"
                        else:
                            fill = np.floor(min(want, cap[j]) / cfg.lot) * cfg.lot
                            while fill > 0:
                                cb = costs.order_cost(BUY, fill, price, dates[d], cfg.tier, symbols[j])
                                if fill * price + cb.total <= cash:
                                    break
                                fill -= cfg.lot
                            if fill <= 0:
                                reason = "cash" if cap[j] >= cfg.lot else "capacity"
                    if reason is not None:
                        blocked.append({"date": dates[d], "symbol": symbols[j], "side": side, "shares": want,
                                        "reason": reason, "attempt": tries + 1})
                        if expire:
                            blocked.append({"date": dates[d], "symbol": symbols[j], "side": side, "shares": want,
                                            "reason": "dropped_after_retries", "attempt": tries + 1})
                            pending.pop(j)
                        else:
                            pending[j] = (qty, tries + 1)
                        continue
                    cb = costs.order_cost(side, fill, price, dates[d], cfg.tier, symbols[j])
                    if side == SELL:
                        cash += fill * price - cb.total
                        shares[j] -= fill
                        if shares[j] < 1e-9:
                            shares[j] = 0.0
                    else:
                        cash -= fill * price + cb.total
                        shares[j] += fill
                        bought_today[j] = True
                    log_trade(d, j, side, fill, price, cb, "rebalance" if tries == 0 else "retry")
                    remaining = want - fill
                    if ((cfg.fractional and remaining > 1e-9)
                            or (remaining > 1e-9 and side == SELL and shares[j] > 0
                         and (remaining >= cfg.lot or remaining >= shares[j] - 1e-9))
                            or (remaining >= cfg.lot and side == BUY)):
                        blocked.append({"date": dates[d], "symbol": symbols[j], "side": side,
                                        "shares": remaining, "attempt": tries + 1,
                                        "reason": "dropped_after_retries" if expire else "partial_fill"})
                        if expire:
                            pending.pop(j)
                        else:
                            pending[j] = (remaining if side == BUY else -remaining, tries + 1)
                    else:
                        pending.pop(j, None)
        nav = mark(d)
        nav_values.append(nav)
        cash_values.append(cash)
        if d in by_row and d < end:
            weights = np.asarray(by_row[d], dtype=float)
            if (weights.shape != (N,) or not np.isfinite(weights).all()
                    or (weights < 0).any() or weights.sum() > 1.0 + 1e-9):
                raise ValueError("Weights must be a non-negative vector summing to at most 1")
            pending = {j: (-shares[j], tries) for j, (qty, tries) in pending.items()
                       if cfg.persistent_exits and shares[j] > 0 and -qty >= shares[j] - 1e-9}
            ref = close[d]
            if np.any((weights > 0) & ~np.isfinite(ref)):
                raise ValueError("A positive target requires an observed signal close")
            for j in np.flatnonzero((weights > 0) | (shares > 0)):
                if j in pending:
                    continue
                current = shares[j]
                if weights[j] > 0 and np.isfinite(ref[j]):
                    if cfg.fractional:
                        target = weights[j] * nav / (ref[j] * (1 + cfg.sizing_cost_buffer))
                    else:
                        target = lot_shares(weights[j] * nav, ref[j], cfg.lot, cfg.sizing_cost_buffer)
                    # don't churn a holding for less than one lot of difference
                    if not cfg.fractional and current > 0 and target > 0:
                        # Reinvested distributions can leave fractional units.
                        # Rebalance in whole lots and preserve the residual until liquidation.
                        target = current + np.trunc((target - current) / cfg.lot) * cfg.lot
                else:
                    target = 0.0
                if abs(target - current) > 1e-9:
                    pending[j] = (target - current, 0)
            holdings[dates[d]] = {symbols[j]: float(shares[j]) for j in np.flatnonzero(shares > 0)}
    index = dates[start: end + 1]
    columns = ["date", "symbol", "side", "shares", "price", "commission", "taxes", "fees", "slippage", "reason"]
    return SimResult(pd.Series(nav_values, index=index, name="nav"), pd.Series(cash_values, index=index, name="cash"),
                     pd.DataFrame(trades, columns=columns),
                     pd.DataFrame(blocked, columns=["date", "symbol", "side", "shares", "reason", "attempt"]),
                     holdings)
