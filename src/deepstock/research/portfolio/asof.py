"""Point-in-time views of the panel and of announced fundamentals.

A signal receives an ``AsOf`` for its signal session ``t`` (the session whose
close it may use). Reading any later session raises ``LeakageError``.
Fundamentals are visible only when announced strictly before the cutoff,
which defaults to the local exchange close. US panels use the XNYS
calendar, including short sessions. Timestamps are exchange-local.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from deepstock.research.pit import LeakageError

from .panel import Panel

FUNDAMENTAL_COLUMNS = ("symbol", "field", "period_end", "announced_at", "value")


class AsOf:
    """Read-only window onto panel rows ``0..t`` inclusive."""

    def __init__(self, panel: Panel, t: int, fundamentals: "Fundamentals | None" = None,
                 cutoff: pd.Timestamp | None = None):
        if not 0 <= t < len(panel.dates):
            raise LeakageError(f"Signal index {t} outside the panel")
        self._panel = panel
        self.t = int(t)
        self.date = panel.dates[t]
        self.symbols = panel.symbols
        self._fundamentals = fundamentals
        market = panel.manifest.get("market", "CN")
        if market == "CN":
            close = self.date.replace(hour=15)
        elif market == "US":
            import exchange_calendars as xcals
            calendar = xcals.get_calendar("XNYS", start=panel.dates[0], end=panel.dates[-1])
            close = calendar.session_close(self.date).tz_convert("America/New_York").tz_localize(None)
        else:
            raise ValueError("Specify a single CN or US panel market")
        self.cutoff = pd.Timestamp(cutoff) if cutoff is not None else close
        if self.cutoff.tz is not None or self.cutoff.normalize() != self.date or self.cutoff > close:
            raise LeakageError("Cutoff must be exchange-local on the signal day, no later than the close")

    def history(self, name: str, lookback: int) -> np.ndarray:
        """Rows ``t-lookback+1..t`` of a field (fewer at the panel start)."""
        if lookback < 1:
            raise ValueError("Lookback must be at least one session")
        return self._panel[name][max(0, self.t - lookback + 1): self.t + 1]

    def row(self, name: str, offset: int = 0) -> np.ndarray:
        """Row ``t - offset``; a negative offset (the future) is refused."""
        if offset < 0:
            raise LeakageError("A signal may not read sessions after its signal date")
        if self.t - offset < 0:
            return np.full(len(self.symbols), np.nan)
        return self._panel[name][self.t - offset]

    def at(self, name: str, index: int) -> np.ndarray:
        """Absolute row access, refused beyond the signal session."""
        if not 0 <= index <= self.t:
            raise LeakageError(f"Row {index} is outside the visible history through row {self.t}")
        return self._panel[name][index]

    def listed_days(self) -> np.ndarray:
        listed = self._panel.list_date.values.astype("datetime64[ns]")
        days = (np.datetime64(self.date.to_datetime64()) - listed).astype("timedelta64[D]").astype(float)
        days[np.isnat(listed)] = np.nan
        return days

    def delisted(self) -> np.ndarray:
        delist = self._panel.delist_date.values.astype("datetime64[ns]")
        return ~np.isnat(delist) & (delist <= np.datetime64(self.date.to_datetime64()))

    def fundamental(self, field: str) -> np.ndarray:
        """Latest value announced strictly before the cutoff, per panel symbol (NaN if none)."""
        if self._fundamentals is None:
            raise LeakageError("No fundamentals store was provided")
        return self._fundamentals.as_of(field, self.cutoff).reindex(self.symbols).to_numpy(dtype=float)


@dataclass(frozen=True)
class Fundamentals:
    """Long PIT table. Rows without an announcement time are refused, never inferred."""

    table: pd.DataFrame

    def __post_init__(self):
        missing = [c for c in FUNDAMENTAL_COLUMNS if c not in self.table.columns]
        if missing:
            raise ValueError(f"Fundamentals lack columns {missing}")
        table = self.table.loc[:, list(FUNDAMENTAL_COLUMNS)].copy()
        for key in ("announced_at", "period_end"):
            table[key] = pd.to_datetime(table[key], errors="coerce", format="mixed")
            if table[key].isna().any() or table[key].dt.tz is not None:
                raise LeakageError(f"Missing or non-local {key} in fundamentals")
        if table[["symbol", "field"]].isna().any().any() or (table.period_end > table.announced_at).any():
            raise LeakageError("Fundamentals need an identity and a valid period before announcement")
        table["value"] = pd.to_numeric(table["value"], errors="raise")
        if np.isinf(table["value"]).any():
            raise ValueError("Infinite fundamental value")
        keys = ["symbol", "field", "period_end", "announced_at"]
        table = table.drop_duplicates()
        if table.duplicated(keys).any():
            raise LeakageError("Conflicting values for one statement at the same announcement time")
        object.__setattr__(self, "table", table.sort_values(keys))

    def as_of(self, field: str, cutoff: pd.Timestamp) -> pd.Series:
        """Per symbol, the value of the latest period announced strictly before ``cutoff``.

        Restatements are separate rows with their own announcement time, so a
        restated value becomes visible only after it was published. Among rows
        visible at the cutoff, the latest period wins; for the same period the
        latest announcement wins.
        """
        frame = self.table[self.table["field"] == field]
        frame = frame[frame["announced_at"] < pd.Timestamp(cutoff)]
        if frame.empty:
            return pd.Series(dtype=float)
        # GroupBy.last skips missing values and can revive a superseded report.
        return frame.drop_duplicates("symbol", keep="last").set_index("symbol")["value"].astype(float)
