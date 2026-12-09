"""Event-time returns with point-in-time beta, v1 cost tiers and explicit failure statuses.

Conventions (frozen by ``us_sec_event_shadow_v1`` and reused by the history policy):

* Entry is the official open of the decision session t; exit is the official
  close of session t + hold - 1 (hold=5 gives close of t+4).
* Returns use Norgate TOTALRETURN-adjusted open/close; gaps use raw prices.
* Benchmark: stock return minus beta x SPY return over the same open-to-close
  span. Beta uses the ``beta_window`` daily close-to-close returns ending at
  session t-1, shrunk ``weight`` x estimate + (1 - weight) x ``prior``.
* A missing entry bar or insufficient beta history is a status, never a zero.
  An exit after the last available bar (delisting) is truncated at the last
  close and flagged; ``event_study`` adds a separate terminal-stress figure.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
import math
from pathlib import Path

import numpy as np
import pandas as pd

PRICE_COLUMNS = ("open", "close", "adjusted_open", "adjusted_close")


@dataclass(frozen=True)
class CostPolicy:
    commission_bp: float = 2.5
    open_slippage_base_bp: float = 10.0
    open_slippage_stress_bp: float = 25.0
    open_slippage_large_gap_bp: float = 50.0
    large_gap_threshold: float = 0.05
    exit_slippage_base_bp: float = 5.0
    exit_slippage_stress_bp: float = 15.0
    short_borrow_bp_per_year: float = 50.0

    @classmethod
    def from_policy(cls, costs: dict) -> "CostPolicy":
        return cls(
            commission_bp=costs["commission_bp"],
            open_slippage_base_bp=costs["open_slippage_bp_per_side_base"],
            open_slippage_stress_bp=costs["open_slippage_bp_per_side_stress"],
            open_slippage_large_gap_bp=costs["open_slippage_bp_large_gap"],
            large_gap_threshold=costs["large_gap_abs_threshold"],
            exit_slippage_base_bp=costs["exit_slippage_bp_base"],
            exit_slippage_stress_bp=costs["exit_slippage_bp_stress"],
            short_borrow_bp_per_year=costs.get("short_borrow_bp_per_year", 50.0),
        )

    def round_trip(self, tier: str, large_gap: bool, hold: int, short: bool) -> float:
        """Round-trip cost as a return fraction for one tier."""
        if tier == "base":
            entry = self.open_slippage_large_gap_bp if large_gap else self.open_slippage_base_bp
            exit_ = self.exit_slippage_base_bp
        elif tier == "stress":
            entry = max(self.open_slippage_stress_bp, self.open_slippage_large_gap_bp if large_gap else 0.0)
            exit_ = self.exit_slippage_stress_bp
        else:
            raise ValueError(f"Unknown cost tier {tier}")
        borrow = self.short_borrow_bp_per_year * hold / 252.0 if short else 0.0
        return (entry + exit_ + 2 * self.commission_bp + borrow) / 10_000.0


@dataclass(frozen=True)
class BetaPolicy:
    window: int = 60
    weight: float = 0.67
    prior: float = 1.0
    min_obs: int = 60


def load_inventory_prices(folder: Path, symbols) -> dict[str, pd.DataFrame]:
    """Read per-symbol Norgate inventory files (``prices/<symbol>.csv.gz``)."""
    panel = {}
    for symbol in symbols:
        path = Path(folder) / "prices" / f"{symbol}.csv.gz"
        frame = pd.read_csv(path, parse_dates=["date"])
        panel[symbol] = prepare_prices(frame)
    return panel


def prepare_prices(frame: pd.DataFrame) -> pd.DataFrame:
    missing = set(PRICE_COLUMNS).difference(frame.columns)
    if missing:
        raise ValueError(f"Price frame lacks {sorted(missing)}")
    out = frame.copy()
    out["date"] = pd.to_datetime(out["date"]).dt.normalize()
    out = out.set_index("date").sort_index()
    if out.index.has_duplicates:
        raise ValueError("Duplicate price dates")
    return out


def shrunk_beta(stock: pd.DataFrame, market: pd.DataFrame, sessions: pd.DatetimeIndex, entry_pos: int,
                policy: BetaPolicy = BetaPolicy()) -> tuple[float | None, int]:
    """Shrunk beta from returns on the ``window`` sessions ending at sessions[entry_pos - 1]."""
    if entry_pos - policy.window - 1 < 0:
        return None, 0
    span = sessions[entry_pos - policy.window - 1: entry_pos]
    s = stock["adjusted_close"].reindex(span)
    m = market["adjusted_close"].reindex(span)
    rs = s.pct_change(fill_method=None).iloc[1:]
    rm = m.pct_change(fill_method=None).iloc[1:]
    ok = rs.notna() & rm.notna()
    n = int(ok.sum())
    if n < policy.min_obs:
        return None, n
    x, y = rm[ok].to_numpy(), rs[ok].to_numpy()
    var = float(np.var(x, ddof=1))
    if var <= 0:
        return None, n
    estimate = float(np.cov(x, y, ddof=1)[0, 1] / var)
    return policy.weight * estimate + (1.0 - policy.weight) * policy.prior, n


@dataclass
class EventReturn:
    status: str
    symbol: str
    session: str
    exit_session: str | None = None
    hold_sessions: int | None = None
    beta: float | None = None
    beta_obs: int | None = None
    stock_return: float | None = None
    market_return: float | None = None
    abnormal: float | None = None
    open_gap: float | None = None
    large_gap: bool | None = None
    truncated: bool = False
    exit_shifted: bool = False


def event_return(prices: dict[str, pd.DataFrame], symbol: str, session, *, hold: int = 5,
                 market_symbol: str = "SPY", beta_policy: BetaPolicy = BetaPolicy()) -> EventReturn:
    """Beta-adjusted open(t)-to-close(t+hold-1) return for one event."""
    session = pd.Timestamp(session).normalize()
    result = EventReturn("ok", symbol, session.date().isoformat())
    market = prices.get(market_symbol)
    stock = prices.get(symbol)
    if market is None:
        raise ValueError("Market prices required")
    sessions = market.index
    if session not in sessions:
        result.status = "not_a_market_session"
        return result
    if stock is None:
        result.status = "no_price_history"
        return result
    pos = sessions.get_loc(session)
    if session not in stock.index or not (stock.at[session, "adjusted_open"] > 0):
        result.status = "unpriceable_entry"
        return result
    beta, n = shrunk_beta(stock, market, sessions, pos, beta_policy)
    result.beta, result.beta_obs = beta, n
    if beta is None:
        result.status = "beta_insufficient"
        return result
    target_pos = pos + hold - 1
    if target_pos >= len(sessions):
        result.status = "horizon_incomplete"
        return result
    target = sessions[target_pos]
    available = stock.loc[(stock.index >= session) & (stock.index <= target), "adjusted_close"].dropna()
    exit_session = available.index.max()
    if exit_session < target:
        later = stock.index[stock.index > target]
        if len(later):
            result.exit_shifted = True  # halted on the exit session; last close before it is used
        else:
            result.truncated = True     # delisted or stopped trading inside the horizon
    entry_open = float(stock.at[session, "adjusted_open"])
    stock_ret = float(available.loc[exit_session]) / entry_open - 1.0
    market_ret = float(market.at[exit_session, "adjusted_close"]) / float(market.at[session, "adjusted_open"]) - 1.0
    prior = stock.index[stock.index < session]
    gap = None
    if len(prior) and prior.max() == sessions[pos - 1]:
        gap = float(stock.at[session, "open"]) / float(stock.at[prior.max(), "close"]) - 1.0
    result.exit_session = exit_session.date().isoformat()
    result.hold_sessions = int(sessions.get_loc(exit_session) - pos + 1)
    result.stock_return, result.market_return = stock_ret, market_ret
    result.abnormal = stock_ret - beta * market_ret
    result.open_gap = gap
    result.large_gap = bool(gap is not None and abs(gap) > 0.05)
    return result


def event_study(events: pd.DataFrame, prices: dict[str, pd.DataFrame], *, hold: int = 5, direction: int = 1,
                costs: CostPolicy = CostPolicy(), market_symbol: str = "SPY",
                beta_policy: BetaPolicy = BetaPolicy(), large_gap_threshold: float | None = None,
                terminal_haircut: float = 0.30) -> pd.DataFrame:
    """Per-event results with gross and net signed abnormal returns for both cost tiers.

    ``events`` needs ``symbol`` and ``session`` columns; other columns pass through.
    ``direction`` is +1 for long and -1 for short (the predicted sign).
    """
    if direction not in (1, -1):
        raise ValueError("direction must be +1 or -1")
    threshold = costs.large_gap_threshold if large_gap_threshold is None else large_gap_threshold
    rows = []
    for record in events.to_dict("records"):
        r = asdict(event_return(prices, record["symbol"], record["session"], hold=hold,
                                market_symbol=market_symbol, beta_policy=beta_policy))
        r.pop("symbol"), r.pop("session")
        rows.append({**record, **r})
    out = pd.DataFrame(rows)
    ok = out["status"] == "ok"
    out["large_gap"] = ok & pd.to_numeric(out["open_gap"], errors="coerce").abs().gt(threshold).fillna(False)
    out["signed_gross"] = np.where(ok, direction * out["abnormal"].astype(float), np.nan)
    for tier in ("base", "stress"):
        cost = [costs.round_trip(tier, bool(g), int(h) if h == h and h is not None else hold, direction < 0)
                for g, h in zip(out["large_gap"], out["hold_sessions"])]
        out[f"signed_net_{tier}"] = out["signed_gross"] - np.where(ok, cost, np.nan)
    # Terminal stress: a position truncated by delisting loses ``terminal_haircut`` of its
    # stock leg in the adverse direction (down for longs, up for shorts), at stress cost.
    truncated = ok & out["truncated"].astype(bool)
    adverse = (1.0 + out["stock_return"].astype(float)) * (1.0 - direction * terminal_haircut) - 1.0
    stressed = np.where(truncated, adverse - out["beta"].astype(float) * out["market_return"].astype(float),
                        out["abnormal"].astype(float))
    out["signed_terminal_stress_net"] = np.where(ok, direction * stressed, np.nan) - (
        out["signed_gross"] - out["signed_net_stress"])
    return out


def window_abnormal_return(prices: dict[str, pd.DataFrame], symbol: str, start_session, end_session,
                           beta: float, market_symbol: str = "SPY") -> float | None:
    """Close-to-close beta-adjusted return from the close of ``start_session`` to the close of ``end_session``.

    Used for the earnings-announcement return (EAR) surprise proxy, whose
    window must end before the trade's entry open.
    """
    stock, market = prices.get(symbol), prices[market_symbol]
    start, end = pd.Timestamp(start_session).normalize(), pd.Timestamp(end_session).normalize()
    if stock is None or start not in stock.index or end not in stock.index:
        return None
    rs = float(stock.at[end, "adjusted_close"]) / float(stock.at[start, "adjusted_close"]) - 1.0
    rm = float(market.at[end, "adjusted_close"]) / float(market.at[start, "adjusted_close"]) - 1.0
    value = rs - beta * rm
    return value if math.isfinite(value) else None
