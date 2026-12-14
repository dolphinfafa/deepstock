"""Date-dependent transaction cost models for A-shares and US equities.

Each model prices one order: ``order_cost(side, shares, price, day, tier)``
returns a ``CostBreakdown`` in currency. Slippage is charged as a cost on the
traded value (fills happen at the raw open; the slippage line is the modelled
price impact), so it shows separately in reports.

A-share commission rate and minimum are PROVISIONAL (owner to confirm,
2026-12-14): 0.025% with a CNY 5 minimum per order, the common retail terms.
Both are constructor parameters. Statutory schedules (stamp duty, transfer
fee) are dated and raise for dates before the schedule's first entry.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
import math

import pandas as pd

BUY, SELL = "buy", "sell"
TIERS = ("base", "stress")

# Stamp duty on A-share trades (rate, sides). Sources: Ministry of Finance / SAT announcements.
CN_STAMP_DUTY = (
    (date(2005, 1, 24), 0.001, (BUY, SELL)),
    (date(2007, 5, 30), 0.003, (BUY, SELL)),
    (date(2008, 4, 24), 0.001, (BUY, SELL)),
    (date(2008, 9, 19), 0.001, (SELL,)),
    (date(2023, 8, 28), 0.0005, (SELL,)),
)
# Transfer fee, both sides, as a share of traded value. Before 2015-08-01
# Shanghai charged 0.6 CNY per 1,000 shares (minimum CNY 1) and Shenzhen
# nothing; that rule is modelled per share below.
CN_TRANSFER_FEE = (
    (date(2015, 8, 1), 0.00002),
    (date(2022, 4, 29), 0.00001),
)
CN_SH_TRANSFER_PER_SHARE_PRE_2015 = 0.0006
CN_SH_TRANSFER_MIN_PRE_2015 = 1.0


def _scheduled(schedule, day: date):
    current = None
    for start, *rest in schedule:
        if day >= start:
            current = rest
    return current


@dataclass(frozen=True)
class CostBreakdown:
    commission: float = 0.0
    taxes: float = 0.0
    fees: float = 0.0
    slippage: float = 0.0

    @property
    def total(self) -> float:
        return self.commission + self.taxes + self.fees + self.slippage


@dataclass(frozen=True)
class CNCost:
    commission_rate: float = 0.00025      # PROVISIONAL, owner to confirm
    commission_min: float = 5.0           # PROVISIONAL, CNY per order
    slippage_bp: dict = field(default_factory=lambda: {"base": 10.0, "stress": 20.0})
    provisional: tuple = ("commission_rate", "commission_min")

    def order_cost(self, side: str, shares: float, price: float, day, tier: str = "base",
                   symbol: str = "") -> CostBreakdown:
        if side not in (BUY, SELL) or tier not in TIERS:
            raise ValueError("Unknown side or tier")
        if shares <= 0:
            return CostBreakdown()
        day = pd.Timestamp(day).date()
        value = shares * price
        commission = max(self.commission_min, value * self.commission_rate)
        stamp = _scheduled(CN_STAMP_DUTY, day)
        if stamp is None:
            raise ValueError(f"No stamp duty schedule for {day}")
        rate, sides = stamp
        taxes = value * rate if side in sides else 0.0
        transfer = _scheduled(CN_TRANSFER_FEE, day)
        if transfer is not None:
            fees = value * transfer[0]
        elif symbol.endswith(".SH"):
            fees = max(CN_SH_TRANSFER_MIN_PRE_2015, shares * CN_SH_TRANSFER_PER_SHARE_PRE_2015)
        else:
            fees = 0.0
        return CostBreakdown(commission, taxes, fees, value * self.slippage_bp[tier] / 1e4)

    def round_trip_rate(self, value: float, day, tier: str = "base") -> float:
        """Cost of buying then selling ``value`` at price 1, as a share of value (for fast paths)."""
        buy = self.order_cost(BUY, value, 1.0, day, tier)
        sell = self.order_cost(SELL, value, 1.0, day, tier)
        return (buy.total + sell.total) / value


@dataclass(frozen=True)
class USCost:
    """IBKR Pro Fixed by default: USD 0.005/share, USD 1 minimum, capped at 1% of value.

    SEC fee (sells) and FINRA TAF (sells) use current rates as an approximation
    for all dates; both are under 0.3 bp. Slippage tiers follow the SEC study.
    """
    per_share: float = 0.005
    order_min: float = 1.0
    order_max_pct: float = 0.01
    sec_fee_rate: float = 0.0000278
    finra_taf_per_share: float = 0.000166
    finra_taf_max: float = 8.30
    slippage_bp: dict = field(default_factory=lambda: {"base": 10.0, "stress": 25.0})

    def order_cost(self, side: str, shares: float, price: float, day=None, tier: str = "base",
                   symbol: str = "") -> CostBreakdown:
        if side not in (BUY, SELL) or tier not in TIERS:
            raise ValueError("Unknown side or tier")
        if shares <= 0:
            return CostBreakdown()
        value = shares * price
        commission = min(max(self.order_min, shares * self.per_share), self.order_max_pct * value)
        fees = 0.0
        if side == SELL:
            fees = value * self.sec_fee_rate + min(self.finra_taf_max, shares * self.finra_taf_per_share)
        return CostBreakdown(commission, 0.0, fees, value * self.slippage_bp[tier] / 1e4)


def lot_shares(target_value: float, price: float, lot: int, cost_rate: float = 0.0) -> int:
    """Largest whole number of lots whose value plus proportional costs fits the target."""
    if not (price > 0 and math.isfinite(price)) or target_value <= 0:
        return 0
    lots = math.floor(target_value / (price * (1.0 + cost_rate)) / lot + 1e-12)
    return max(0, lots) * lot
