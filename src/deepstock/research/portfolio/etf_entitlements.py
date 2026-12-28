"""Distribution accounting for research-only US ETF simulations.

Use prior-close units before any ex-date fills. Keep cash unavailable through
the payable day's open. Fractional child shares need independent settlement
evidence and must not be silently credited as cash or as units of the parent.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Mapping


@dataclass(frozen=True)
class Distribution:
    symbol: str
    ex: date
    payable: date
    per_share: Decimal
    child: str | None = None

    def __post_init__(self):
        if (not self.symbol or self.child in ("", self.symbol) or self.payable < self.ex
                or not self.per_share.is_finite() or self.per_share <= 0):
            raise ValueError("Invalid distribution")


@dataclass(frozen=True)
class Claim:
    action: Distribution
    units: Decimal


@dataclass(frozen=True)
class Settlement:
    cash: Decimal
    shares: dict[str, int]
    unresolved: tuple[Claim, ...]
    fractions: tuple[Claim, ...] = ()


class Entitlements:
    """Replay an ordered session calendar with one ex-date snapshot per session."""

    def __init__(self, sessions: tuple[date, ...], actions: tuple[Distribution, ...]):
        if not sessions or tuple(sorted(set(sessions))) != sessions:
            raise ValueError("Expected unique ordered sessions")
        self._sessions = iter(sessions)
        self._next = next(self._sessions)
        self._due = {}
        self._pending = []
        calendar = set(sessions)
        for action in actions:
            events = self._due.setdefault(action.ex, {})
            if action.ex not in calendar or action.symbol in events:
                raise ValueError("Invalid or duplicate ex-date")
            events[action.symbol] = action

    def before_open(self, session: date, prior: Mapping[str, int], *,
                    fraction_prices: Mapping[str, Decimal] | None = None) -> Settlement:
        """An explicit scenario price resolves a delivered fraction exactly once."""
        if session != self._next or self._next is None:
            raise ValueError("Skipped or repeated session")
        if any(type(q) is not int or q < 0 for q in prior.values()):
            raise ValueError("Expected whole prior-close holdings")
        fraction_prices = fraction_prices or {}
        if any(not price.is_finite() or price < 0 for price in fraction_prices.values()):
            raise ValueError("Invalid cash-in-lieu price")
        for symbol, action in self._due.get(session, {}).items():
            if prior.get(symbol, 0):
                self._pending.append(Claim(action, action.per_share * prior[symbol]))
        cash, shares, remaining, fractions = Decimal(0), {}, [], []
        for claim in self._pending:
            child = claim.action.child
            if session <= claim.action.payable:
                remaining.append(claim)
            elif child is None:
                cash += claim.units
            else:
                whole = int(claim.units)
                if whole:
                    shares[child] = shares.get(child, 0) + whole
                if claim.units != whole:
                    dust = Claim(claim.action, claim.units - whole)
                    if child in fraction_prices:
                        cash += dust.units * fraction_prices[child]
                        fractions.append(dust)
                    else:
                        remaining.append(dust)
        self._pending = remaining
        self._next = next(self._sessions, None)
        return Settlement(cash, shares, tuple(remaining), tuple(fractions))


def receivable_value(claims: tuple[Claim, ...], marks: Mapping[str, Decimal]) -> Decimal:
    value = Decimal(0)
    for claim in claims:
        child = claim.action.child
        if child is None:
            value += claim.units
        else:
            price = marks.get(child)
            if price is None or not price.is_finite() or price <= 0:
                raise ValueError("Missing child valuation")
            value += claim.units * price
    return value
