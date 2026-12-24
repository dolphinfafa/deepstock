"""Immutable daily panel: dates x symbols matrices plus per-symbol attributes.

Contract (all matrices shape ``(len(dates), len(symbols))``):

* ``open`` and ``close``: raw (unadjusted) prices in the trading currency.
  NaN means no trade that session (suspended, not yet listed or delisted).
  Prices are never forward-filled here.
* ``adj``: cumulative adjustment factor such that ``close * adj`` is a
  total-return price (splits, bonus shares and cash dividends reinvested).
* ``volume``: shares traded (adapters convert provider lots to shares).
* ``amount``: traded value in currency.
* Optional boolean flags: ``limit_up_open`` and ``limit_down_open`` (the open
  printed at the daily limit), ``st`` (special treatment on that session).
* Optional ``float_mcap`` (currency) for size filters.

Per-symbol attributes: ``list_date`` and ``delist_date`` (last trading
session, NaT if still listed) and ``board`` (free text such as ``main``,
``chinext``, ``star``, ``bse``).

A panel is built once by an adapter from registered data versions and saved
as ``.npz`` plus a JSON manifest carrying those versions and the file hash.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cached_property
import hashlib
import json
from pathlib import Path
from types import MappingProxyType

import numpy as np
import pandas as pd

PRICE_FIELDS = ("open", "close", "adj", "volume", "amount")
FLAG_FIELDS = ("limit_up_open", "limit_down_open", "st", "st_known", "limit_known", "suspended")
OPTIONAL_FIELDS = ("float_mcap",)


class PanelError(ValueError):
    pass


@dataclass(frozen=True)
class Panel:
    dates: pd.DatetimeIndex
    symbols: pd.Index
    fields: dict[str, np.ndarray]
    list_date: pd.Series
    delist_date: pd.Series
    board: pd.Series
    manifest: dict = field(default_factory=dict)

    def __post_init__(self):
        self.validate()
        fields = {}
        for name, values in self.fields.items():
            owned = np.array(values, copy=True)
            owned.setflags(write=False)
            fields[name] = owned
        object.__setattr__(self, "fields", MappingProxyType(fields))
        object.__setattr__(self, "manifest", MappingProxyType(dict(self.manifest)))
        for name in ("list_date", "delist_date", "board"):
            series = getattr(self, name).copy(deep=True)
            series.values.setflags(write=False)
            object.__setattr__(self, name, series)

    @property
    def shape(self) -> tuple[int, int]:
        return len(self.dates), len(self.symbols)

    def __getitem__(self, name: str) -> np.ndarray:
        if name in self.fields:
            return self.fields[name]
        if name in FLAG_FIELDS:
            return np.zeros(self.shape, dtype=bool)
        raise KeyError(name)

    def has(self, name: str) -> bool:
        return name in self.fields

    def validate(self) -> None:
        if not isinstance(self.dates, pd.DatetimeIndex) or not self.dates.is_monotonic_increasing or self.dates.has_duplicates:
            raise PanelError("Dates must be a strictly increasing DatetimeIndex")
        if (self.dates.empty or self.dates.hasnans or self.dates.tz is not None
                or not self.dates.equals(self.dates.normalize())):
            raise PanelError("Panel sessions must be nonempty local trading dates")
        if self.symbols.empty or self.symbols.hasnans or self.symbols.has_duplicates:
            raise PanelError("Symbols must be unique")
        missing = [f for f in PRICE_FIELDS if f not in self.fields]
        if missing:
            raise PanelError(f"Panel lacks required fields {missing}")
        for name, values in self.fields.items():
            if values.shape != self.shape:
                raise PanelError(f"Field {name} has shape {values.shape}, expected {self.shape}")
            if name in FLAG_FIELDS:
                if values.dtype != bool:
                    raise PanelError(f"Flag {name} must be boolean")
                continue
            if np.isinf(values).any():
                raise PanelError(f"Field {name} contains infinities")
            if name in ("amount", "volume", "float_mcap") and (values < 0).any():
                raise PanelError(f"Field {name} contains negative values")
        for name in ("open", "close", "adj"):
            values = self.fields[name]
            if (values[np.isfinite(values)] <= 0).any():
                raise PanelError(f"Field {name} must be positive where present")
        observed = np.isfinite(self.fields["open"]) | np.isfinite(self.fields["close"])
        if np.any(observed & ~np.isfinite(self.fields["adj"])):
            raise PanelError("Observed prices require an adjustment factor")
        if "suspended" in self.fields and np.any(observed & self.fields["suspended"]):
            raise PanelError("Full-session suspension conflicts with observed prices")
        for name, series in (("list_date", self.list_date), ("delist_date", self.delist_date), ("board", self.board)):
            if not series.index.equals(self.symbols):
                raise PanelError(f"{name} must be indexed by the panel symbols")

    def position(self, day) -> int:
        """Index of a session; raises if the date is not a panel session."""
        loc = self.dates.get_indexer([pd.Timestamp(day)])[0]
        if loc < 0:
            raise PanelError(f"{pd.Timestamp(day).date()} is not a panel session")
        return int(loc)

    def total_return_price(self) -> np.ndarray:
        return self.fields["close"] * self.fields["adj"]

    @cached_property
    def marking_adjustment(self) -> np.ndarray:
        raw = self["adj"]
        if np.isfinite(raw).all():
            return raw
        values = last_valid(raw)
        values.setflags(write=False)
        return values

    @cached_property
    def valuation_close(self) -> np.ndarray:
        """Prior marked value in today's share units. Never use this for a fill or signal."""
        if np.isfinite(self["close"]).all():
            return self["close"]
        marks = last_valid(self.total_return_price()) / self.marking_adjustment
        marks.setflags(write=False)
        return marks

    def save(self, path: Path) -> dict:
        """Write ``<path>.npz`` and ``<path>.json``; returns the manifest with the npz SHA-256."""
        path = Path(path)
        arrays = {f"f_{k}": v for k, v in self.fields.items()}
        arrays["dates"] = self.dates.values.astype("datetime64[ns]").astype(np.int64)
        arrays["symbols"] = np.array([str(x) for x in self.symbols], dtype=str)
        arrays["list_date"] = self.list_date.values.astype("datetime64[ns]").astype(np.int64)
        arrays["delist_date"] = self.delist_date.values.astype("datetime64[ns]").astype(np.int64)
        arrays["board"] = np.array([str(x) for x in self.board], dtype=str)
        npz = path.with_suffix(".npz")
        with npz.open("wb") as handle:
            np.savez_compressed(handle, **arrays)
        manifest = {**self.manifest, "npz": npz.name,
                    "npz_sha256": hashlib.sha256(npz.read_bytes()).hexdigest(),
                    "shape": list(self.shape), "fields": sorted(self.fields),
                    "first_date": str(self.dates[0].date()), "last_date": str(self.dates[-1].date())}
        path.with_suffix(".json").write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")
        return manifest

    @classmethod
    def load(cls, path: Path) -> "Panel":
        """Load a saved panel, refusing it if the npz hash differs from its manifest."""
        path = Path(path)
        manifest = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        npz = path.with_suffix(".npz")
        if hashlib.sha256(npz.read_bytes()).hexdigest() != manifest.get("npz_sha256"):
            raise PanelError("Panel file differs from its manifest hash")
        data = np.load(npz, allow_pickle=False)
        symbols = pd.Index(data["symbols"].astype(str))
        fields = {k[2:]: data[k] for k in data.files if k.startswith("f_")}
        nat = np.iinfo(np.int64).min
        def dates_of(raw):
            return pd.to_datetime(np.where(raw == nat, np.datetime64("NaT", "ns"), raw.astype("datetime64[ns]")))
        return cls(pd.DatetimeIndex(pd.to_datetime(data["dates"])), symbols, fields,
                   pd.Series(dates_of(data["list_date"]), index=symbols),
                   pd.Series(dates_of(data["delist_date"]), index=symbols),
                   pd.Series(data["board"].astype(str), index=symbols), manifest)


def last_valid(values: np.ndarray) -> np.ndarray:
    """Forward-filled copy for marking only (never for signals or fills)."""
    frame = pd.DataFrame(values)
    return frame.ffill().to_numpy()
