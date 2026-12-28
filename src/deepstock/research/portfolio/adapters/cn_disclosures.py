"""Targeted public-disclosure hypotheses for a detached C1 development copy only."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import math

from deepstock.data.store import DataQualityError
from ..fundamentals import local_date


# These are the reviewed discrepancy windows, not inferred legal effective dates.
@dataclass(frozen=True)
class Evidence:
    symbol: str
    first: str
    last: str
    issue: str
    document: str
    published: str
    effective: str | None
    floating: int
    issued: int


WINDOWS = (
    Evidence("002563.SZ", "20140416", "20150311", "restriction", "63850640", "20140416", None,
             70000000, 670000000),
    Evidence("002862.SZ", "20200702", "20200818", "distribution", "1207851921", "20200523", "20200529",
             64335450, 120000000),
    Evidence("002862.SZ", "20200819", "20200824", "reclassification", "1208196082", "20200819", None,
             113250000, 120000000),
    Evidence("603882.SH", "20200922", "20201020", "exercise", "1208449730", "20200917", "20200922",
             459487577, 459487577),
)
FIELDS = ("float_share", "total_share", "circ_mv", "total_mv", "turnover_rate")


@dataclass(frozen=True)
class Proposal:
    source: Evidence
    day: str
    as_of: str
    fen: int
    shares: int
    before: tuple[int, ...]
    after: tuple[int, ...]

    @property
    def changes(self) -> tuple[str, ...]:
        return tuple(k for k, a, b in zip(FIELDS, self.before, self.after, strict=True) if a != b)


def check(ok, message):
    if not ok:
        raise DataQualityError(message)


def integer(row, key, scale):
    value = row.get(key)
    check(type(value) in (int, float) and 0 < value < 10**16 and math.isfinite(value), "Invalid input")
    n = Decimal(str(value)) * scale
    check(n == int(n), "Unreported field precision")
    return int(n)


def product(price, count, amount):
    return abs(price * count - amount * 100) <= 50


def rate_fits(shares, rate, count):
    # Positive four-decimal percentage with half-up rounding. Audit exact ties independently.
    return -count <= 2 * (shares * 1000000 - rate * count) < count


def source_for(symbol: str, day: str) -> Evidence | None:
    if local_date(day).weekday() >= 5 or (symbol, day) == ("002563.SZ", "20140704"):
        return None
    matches = [w for w in WINDOWS if w.symbol == symbol and w.first <= day <= w.last]
    check(len(matches) <= 1, "Multiple disclosure hypotheses")
    return matches[0] if matches else None


def reconstruct(bar: dict, indicator: dict, *, as_of: str) -> Proposal | None:
    """Do not reveal or apply a same-day disclosure. The caller verifies the dated source manifests."""
    symbol, day = bar.get("ts_code"), bar.get("trade_date")
    check(isinstance(symbol, str) and symbol and symbol == indicator.get("ts_code")
          and isinstance(day, str) and day == indicator.get("trade_date"), "Unmatched market observation")
    check(isinstance(as_of, str) and local_date(day) <= local_date(as_of), "Future observation")
    w = source_for(symbol, day)
    if w is None or w.published >= as_of:
        return None
    check(w.effective is None or w.published < w.effective <= day, "Premature disclosure application")
    price, volume = integer(bar, "close", 100), integer(bar, "vol", 100)
    before = tuple(integer(indicator, field, 10000) for field in FIELDS)
    floating, total, cap, full, rate = before
    a, b = w.floating, w.issued
    if w.issue == "exercise":
        check(floating == a == b and total == 457884577 and a - total == 1603000
              and cap > full and product(price, total, full)
              and not rate_fits(volume, rate, total) and not rate_fits(volume, rate, a - 205000),
              "Not the exercise discrepancy")
        full = cap
    elif w.issue == "restriction":
        check(floating == total == b and b - a == 600000000 and cap == full
              and not rate_fits(volume, rate, floating), "Not the restricted category")
        check(price * a % 100 == 0, "Fractional capitalization")
        cap = price * a // 100
    else:
        check(w.issue in ("distribution", "reclassification") and total == 10*b and floating == 10*a
              and not rate_fits(volume, rate, floating) and not product(price, floating, cap)
              and not product(price, total, full), "Not the tenfold share units")
    check(a <= b and cap <= full and product(price, a, cap) and product(price, b, full)
          and rate_fits(volume, rate, a), "Unbalanced proposal")
    return Proposal(w, day, as_of, price, volume, before, (a, b, cap, full, rate))


def detached(bar: dict, indicator: dict, proposal: Proposal, *, as_of: str) -> dict:
    """Revalidate at consumption. Return only an independent daily indicator record."""
    check(isinstance(proposal, Proposal) and reconstruct(bar, indicator, as_of=as_of) == proposal,
          "Unverified proposal, different clock or changed input")
    result = indicator.copy()
    for field, value in zip(FIELDS, proposal.after, strict=True):
        if field in proposal.changes:
            result[field] = value / 10000
        check(integer(result, field, 10000) == value, "Lossy conversion")
    return result
