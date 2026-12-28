"""Cash-account ETF research on complete raw-price panels with explicit entitlements.

Use the existing ExecConfig, cost model and SimResult interface. In this path
adjusted prices are signal inputs only. The last mark is a liquidation open.
There is no retry or simulated fill for a missing open or a capacity breach.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import math
from typing import Mapping

import numpy as np
import pandas as pd

from .costs import BUY, SELL, USCost, lot_shares
from .etf_entitlements import Distribution, Entitlements, receivable_value
from .execution import ExecConfig, SimResult
from .panel import Panel


@dataclass(frozen=True)
class Split:
    symbol: str
    effective: date
    multiple: int

    def __post_init__(self):
        if not self.symbol or type(self.multiple) is not int or self.multiple < 2:
            raise ValueError("Only explicit integer forward splits are supported")


@dataclass
class EtfResult:
    account: SimResult
    boundaries: pd.Series
    receivables: pd.Series
    transfers: list[dict]

    def periods(self):
        return self.boundaries.pct_change(fill_method=None).iloc[1:]


def simulate_etfs(panel: Panel, targets: list[tuple[int, np.ndarray]], cfg: ExecConfig,
                  costs: USCost, *, end: int, actions: tuple[Distribution, ...] = (),
                  splits: tuple[Split, ...] = (), child_exits: Mapping[str, date] | None = None,
                  fraction_prices: Mapping[str, Decimal] | None = None) -> EtfResult:
    """Size at each prior close, release receivables, trade and mark once per session."""
    rows = [i for i, _ in targets]
    if (not rows or rows != sorted(set(rows)) or rows[0] < 0 or rows[-1] + 1 >= end
            or end >= len(panel.dates) or cfg.lot != 1 or cfg.fractional or cfg.persistent_exits
            or cfg.max_retry_sessions != 1 or panel.manifest.get("market") != "US"):
        raise ValueError("Expected a US whole-share book, ordered decisions and a separate exit open")
    if panel.delist_date.notna().any() or any(panel.has(k) and panel[k].any()
                                             for k in ("limit_up_open", "limit_down_open", "suspended")):
        raise ValueError("Unsupported ETF trading restriction or terminal event")
    symbols = tuple(panel.symbols)
    order = sorted(symbols)
    index = {s: j for j, s in enumerate(symbols)}
    start = rows[0]
    days = tuple(panel.dates.date)
    sessions = days[start + 1:end + 1]
    active = tuple(a for a in actions if sessions[0] <= a.ex <= sessions[-1])
    exits = dict(child_exits or {})
    children = {a.child for a in active if a.child}
    if (not children <= exits.keys() or not exits.keys() <= index.keys()
            or any(a.symbol not in index or a.symbol in exits for a in active)
            or any(exits[a.child] <= a.payable or exits[a.child] not in sessions
                   for a in active if a.child)):
        raise ValueError("Unsupported parent or missing child disposition")
    changes = {}
    for split in splits:
        key = (split.effective, split.symbol)
        if (split.symbol not in index or split.symbol in exits or split.effective not in sessions
                or key in changes or any((a.ex, a.symbol) == key for a in active)):
            raise ValueError("Unsupported split or conflicting event")
        changes[key] = split.multiple
    plans = {}
    for t, weights in targets:
        w = np.asarray(weights, dtype=float)
        if (w.shape != (len(index),) or not np.isfinite(w).all() or (w < 0).any()
                or w.sum() > 1 + 1e-12 or any(w[index[s]] for s in exits)):
            raise ValueError("Invalid target or direct allocation to a distribution child")
        plans[t] = {s: float(w[index[s]]) for s in order if w[index[s]] > 0}

    ledger = Entitlements(sessions, active)
    opens, closes, volume = panel["open"], panel["close"], panel["volume"]
    cash = float(cfg.capital)
    positions, pending, holdings = {}, {}, {}
    trades, missed, transfers = [], [], []
    nav, cash_path, claims_path = [cash], [cash], [0.]
    boundaries = {}
    claims = ()

    def quote(values, d, symbol):
        p = float(values[d, index[symbol]])
        if not math.isfinite(p) or p <= 0:
            raise ValueError("Missing or invalid ETF quote")
        return p

    def mark(values, d):
        value = math.fsum(q * quote(values, d, s) for s, q in positions.items())
        credit = 0.
        if claims:
            marks = {c.action.child: Decimal(str(quote(values, d, c.action.child)))
                     for c in claims if c.action.child}
            credit = float(receivable_value(claims, marks))
        return cash + value + credit, credit

    def fill(s, delta, d):
        nonlocal cash
        side = BUY if delta > 0 else SELL
        qty = wanted = abs(delta)
        px = quote(opens, d, s)
        if qty > cfg.capacity_fraction * quote(volume, d - 1, s):
            raise ValueError("Order exceeds prior-volume cap")
        if side == BUY:
            qty = min(wanted, int(cash / px))
            while qty and qty * px + costs.order_cost(side, qty, px, days[d], cfg.tier, s).total > cash:
                qty -= 1
            if qty < wanted:
                missed.append(dict(date=days[d], symbol=s, side=BUY, shares=wanted - qty,
                                   reason="cash", attempt=1))
        if not qty:
            return
        charge = costs.order_cost(side, qty, px, days[d], cfg.tier, s)
        if not math.isfinite(charge.total) or charge.total < 0:
            raise ValueError("Invalid costs")
        signed = qty if side == BUY else -qty
        cash -= signed * px + charge.total
        positions[s] = positions.get(s, 0) + signed
        if positions[s] < 0 or not math.isfinite(cash) or cash < -1e-8:
            raise ValueError("Invalid cash or short position")
        if not positions[s]:
            del positions[s]
        reason = "child" if s in exits else "liquidation" if d == end else "rebalance"
        trades.append(dict(date=days[d], symbol=s, side=side, shares=qty, price=px,
                           reason=reason, **vars(charge)))

    for d in range(start + 1, end + 1):
        day = days[d]
        # Freeze quantities in the previous close's units before ex-date processing.
        rebalance = d - 1 in plans
        if rebalance or d == end:
            pending = {s: lot_shares(w * nav[-1], quote(closes, d - 1, s), 1, cfg.sizing_cost_buffer)
                       for s, w in plans.get(d - 1, {}).items()}
        settlement = ledger.before_open(day, positions, fraction_prices=fraction_prices)
        claims = settlement.unresolved
        cash += float(settlement.cash)
        for s, q in settlement.shares.items():
            positions[s] = positions.get(s, 0) + q
        if settlement.cash or settlement.shares or settlement.fractions:
            transfers.append(dict(date=day, cash=str(settlement.cash), shares=settlement.shares,
                                  fractions={c.action.child: str(c.units) for c in settlement.fractions}))
        if changes:
            for s in order:
                multiple = changes.get((day, s), 1)
                if s in positions:
                    positions[s] *= multiple
                if s in pending:
                    pending[s] *= multiple
        if rebalance:
            boundaries[panel.dates[d]] = mark(opens, d)[0]
        if rebalance or d == end or day in exits.values():
            deltas = {}
            for s in order:
                current = positions.get(s, 0)
                if s in exits:
                    if current and day == exits[s]:
                        deltas[s] = -current
                elif rebalance or d == end:
                    delta = pending.get(s, 0) - current
                    if delta:
                        deltas[s] = delta
            for buy in (False, True):
                for s, delta in deltas.items():
                    if (delta > 0) == buy:
                        fill(s, delta, d)
            holdings[panel.dates[d]] = dict(positions)
        if d == end:
            if positions or claims:
                raise ValueError("Unliquidated exposure or outstanding claim")
            boundaries[panel.dates[d]] = cash
        wealth, credit = mark(opens if d == end else closes, d)
        if not math.isfinite(wealth) or wealth <= 0:
            raise ValueError("Invalid book value")
        nav.append(wealth)
        cash_path.append(cash)
        claims_path.append(credit)

    dates = panel.dates[start:end + 1]
    account = SimResult(pd.Series(nav, index=dates), pd.Series(cash_path, index=dates),
                        pd.DataFrame(trades), pd.DataFrame(missed), holdings)
    return EtfResult(account, pd.Series(boundaries), pd.Series(claims_path, index=dates), transfers)
