"""Calendar-time event books (costs, cash, realistic exits) and factor-model alpha."""
from __future__ import annotations

import numpy as np
import pandas as pd

from deepstock.research.stats import newey_west_lags, ols


def simulate_book(positions: pd.DataFrame, prices: dict[str, pd.DataFrame], rf: pd.Series, *,
                  slot_weight: float, costs, tier: str = "base", market_symbol: str = "SPY",
                  terminal_haircut: float = 0.30) -> pd.DataFrame:
    """Daily NAV of a cash-funded event book, the input to calendar-time alpha.

    * Capital starts at 1.0 in cash earning ``rf`` (daily decimal; every
      session in the span must have a value).
    * Each position opens at the official open of its entry session with
      notional ``slot_weight`` x the prior close NAV, paying the tier's entry
      cost (slippage, 50 bp for large gaps, commission). If cash is short the
      position is skipped and counted, never levered.
    * Positions are held as shares (no daily rebalancing) and marked at the
      close; a missing bar (halt) keeps the last mark.
    * Exit at the official close of ``exit_session`` (the last traded close for
      delisted names) paying exit slippage and commission. Under the
      ``stress`` tier a truncated (delisted) position also loses
      ``terminal_haircut`` in the adverse direction.
    * Shorts post their notional as collateral, carry daily borrow cost and
      return notional + shares x (entry - exit) on closing.
    * Sessions with no open position are cash days and stay in the series.

    ``positions`` columns: symbol, session, exit_session, direction, large_gap, truncated.
    """
    if not 0 < slot_weight <= 1:
        raise ValueError("slot_weight must be in (0, 1]")
    calendar = prices[market_symbol].index
    book = positions.assign(session=pd.to_datetime(positions["session"]).dt.normalize(),
                            exit_session=pd.to_datetime(positions["exit_session"]).dt.normalize())
    if book.empty:
        raise ValueError("No positions")
    span = calendar[(calendar >= book["session"].min()) & (calendar <= book["exit_session"].max())]
    rates = rf.reindex(span)
    if rates.isna().any():
        raise ValueError(f"Risk-free rate missing on {int(rates.isna().sum())} sessions")
    entries = {d: g.to_dict("records") for d, g in book.groupby("session")}
    cash, nav_prev = 1.0, 1.0
    open_positions: list[dict] = []
    rows, skipped = [], 0
    borrow_daily = costs.short_borrow_bp_per_year / 10_000.0 / 252.0
    for day in span:
        cash *= 1.0 + float(rates.loc[day])
        for record in entries.get(day, []):
            frame = prices.get(record["symbol"])
            if frame is None or day not in frame.index or not frame.at[day, "adjusted_open"] > 0:
                skipped += 1
                continue
            notional = slot_weight * nav_prev
            entry_cost = notional * _entry_cost_rate(costs, tier, bool(record.get("large_gap")))
            if cash < notional + entry_cost:
                skipped += 1
                continue
            cash -= notional + entry_cost
            price = float(frame.at[day, "adjusted_open"])
            open_positions.append({"symbol": record["symbol"], "direction": int(record["direction"]),
                                   "notional": notional, "entry": price, "shares": notional / price, "mark": price,
                                   "exit": record["exit_session"], "truncated": bool(record.get("truncated"))})
        still_open = []
        for pos in open_positions:
            frame = prices[pos["symbol"]]
            if day in frame.index and frame.at[day, "adjusted_close"] > 0:
                pos["mark"] = float(frame.at[day, "adjusted_close"])
            if pos["direction"] < 0:
                cash -= pos["notional"] * borrow_daily
            if day >= pos["exit"]:
                price = pos["mark"]
                if tier == "stress" and pos["truncated"]:
                    price *= 1.0 - pos["direction"] * terminal_haircut
                gross = _equity(pos, price)
                cash += gross - pos["shares"] * price * _exit_cost_rate(costs, tier)
            else:
                still_open.append(pos)
        open_positions = still_open
        invested = sum(_equity(p, p["mark"]) for p in open_positions)
        nav = cash + invested
        rows.append({"date": day, "nav": nav, "ret": nav / nav_prev - 1.0, "cash": cash,
                     "invested": invested / nav if nav else 0.0, "positions": len(open_positions)})
        nav_prev = nav
    out = pd.DataFrame(rows).set_index("date")
    out.attrs.update(skipped=skipped, tier=tier, slot_weight=slot_weight)
    return out


def _equity(pos: dict, price: float) -> float:
    if pos["direction"] > 0:
        return pos["shares"] * price
    return pos["notional"] + pos["shares"] * (pos["entry"] - price)


def _entry_cost_rate(costs, tier: str, large_gap: bool) -> float:
    if tier == "base":
        slip = costs.open_slippage_large_gap_bp if large_gap else costs.open_slippage_base_bp
    elif tier == "stress":
        slip = max(costs.open_slippage_stress_bp, costs.open_slippage_large_gap_bp if large_gap else 0.0)
    else:
        raise ValueError(f"Unknown cost tier {tier}")
    return (slip + costs.commission_bp) / 10_000.0


def _exit_cost_rate(costs, tier: str) -> float:
    slip = costs.exit_slippage_base_bp if tier == "base" else costs.exit_slippage_stress_bp
    return (slip + costs.commission_bp) / 10_000.0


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
