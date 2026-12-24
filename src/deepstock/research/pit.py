"""Point-in-time guards. Each raises instead of returning a warning."""
from __future__ import annotations

from datetime import date

import pandas as pd


class LeakageError(AssertionError):
    pass


def assert_available_before(frame: pd.DataFrame, available_col: str, cutoff_col: str) -> None:
    """Every feature's availability time must be strictly before its decision cutoff."""
    available = pd.to_datetime(frame[available_col], utc=True)
    cutoff = pd.to_datetime(frame[cutoff_col], utc=True)
    if available.isna().any() or cutoff.isna().any():
        raise LeakageError(f"Missing {available_col} or {cutoff_col}")
    late = available >= cutoff
    if late.any():
        raise LeakageError(f"{int(late.sum())} rows use {available_col} at or after {cutoff_col}")


def assert_prices_not_before(price_dates, entry_session) -> None:
    """Return prices used for an outcome must be on or after the entry session."""
    entry = pd.Timestamp(entry_session).normalize()
    early = [d for d in pd.to_datetime(list(price_dates)) if d.normalize() < entry]
    if early:
        raise LeakageError(f"Outcome uses prices before entry {entry.date()}: {early[:3]}")


def is_member(intervals: list[dict], day) -> bool:
    """True if ``day`` lies in one of the inclusive ``{'start','end'}`` intervals."""
    # datetime and pandas.Timestamp subclass date but do not compare to
    # date-only interval endpoints. Session labels use the local date.
    if pd.isna(day):
        return False
    if type(day) is not date:
        day = pd.Timestamp(day).date()
        if pd.isna(day):
            return False
    for interval in intervals:
        if date.fromisoformat(interval["start"]) <= day <= date.fromisoformat(interval["end"]):
            return True
    return False


def assert_members(frame: pd.DataFrame, membership: dict[str, list[dict]], *, symbol_col: str = "symbol",
                   session_col: str = "session") -> None:
    """Every event firm must be an index member on its decision session."""
    bad = [(s, d) for s, d in zip(frame[symbol_col], frame[session_col]) if not is_member(membership.get(s, []), d)]
    if bad:
        raise LeakageError(f"{len(bad)} events are not PIT members on their session, e.g. {bad[:3]}")
