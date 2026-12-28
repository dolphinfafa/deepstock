"""Strict, registered US ETF development panels. No inference from missing quotes."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

import numpy as np
import pandas as pd

from deepstock.data.store import DataStore, read_clean_csv, root_for
from ..etf_entitlements import Distribution
from ..panel import Panel, PanelError


def registered_frame(source, version):
    store = DataStore(root_for(source))
    manifest = store.resolve_pinned(source, version)
    if (manifest["market"] != "US" or manifest["preview_allowed"] or manifest["quality"]["issues"]
            or manifest["quality"]["modified_rows"] or manifest["quality"]["imputed_rows"]
            or manifest["contract"].get("endpoint") != "sector_etf_development_v1"):
        raise PanelError("ETF input version or quality failure")
    return read_clean_csv(source, version=version, keep_default_na=False, float_precision="round_trip",
                          dtype={"units": "string", "payable": "string", "child": "string"})


def etf_panel(frame, days, funds, child, child_days, sources):
    """Construct exactly the fixed cohort and a separately masked distribution asset."""
    names = pd.Index([*funds, child])
    dates = pd.DatetimeIndex(days, dtype="datetime64[ns]")
    required = pd.MultiIndex.from_tuples([(d, s) for d in days for s in funds]
                                         + [(d, child) for d in child_days])
    if (not names.is_unique or not set(child_days) <= set(days) or not child_days
            or len(required) != len(frame) or frame.duplicated(["date", "symbol"]).any()):
        raise PanelError("Unexpected ETF dimensions or duplicate row")
    data = frame.set_index(["date", "symbol"])
    if len(required.difference(data.index)):
        raise PanelError("Missing or unexpected ETF date and identity")
    for key in ("close", "open", "high", "low", "volume", "turnover", "adjusted_close", "adjusted_open"):
        if not np.isfinite(data[key]).all() or (data[key] <= 0).any():
            raise PanelError("ETF prices and activity must be positive")
    if ((data.low > data[["open", "close"]].min(axis=1)).any()
            or (data.high < data[["open", "close"]].max(axis=1)).any()):
        raise PanelError("Invalid ETF range")
    scale = data.adjusted_close / data.close
    if (abs(data.adjusted_open / scale - data.open) > .001).any():
        raise PanelError("Inconsistent ETF adjustment scale")
    actions = []
    for r in frame.loc[frame.units.ne("") | frame.payable.ne("") | frame.child.ne("")].itertuples():
        if r.symbol == child or (r.child and r.child != child):
            raise PanelError("Undeclared child exposure")
        actions.append(Distribution(r.symbol, date.fromisoformat(r.date), date.fromisoformat(r.payable),
                                    Decimal(r.units), r.child or None))
    data["adj"] = scale
    fields = {k: data[col].unstack("symbol").loc[list(days), names].to_numpy(dtype=float)
              for k, col in (("open", "open"), ("close", "close"), ("volume", "volume"),
                             ("amount", "turnover"), ("adj", "adj"))}
    # The archival Trust list establishes availability. Do not invent exchange listing dates.
    unknown = pd.Series(pd.NaT, index=names, dtype="datetime64[ns]")
    metadata = dict(market="US", asset="ETF", data_versions=sources, calendar="XNYS",
                    child_only=child, scope="development", price_padding=False)
    return (Panel(dates, names, fields, unknown, unknown, pd.Series("ETF", index=names), metadata),
            tuple(actions))
