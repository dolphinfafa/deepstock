# -*- coding: utf-8 -*-
"""Historical Tushare minute labels for the opening-auction model."""
from __future__ import annotations

from datetime import date

import pandas as pd

from deepstock.strategies.cn.auction.providers import get_pro
from deepstock.strategies.cn.auction.tushare_minute import ENTRY_BAR_TIME, SHANGHAI


ENTRY_COLUMNS = (
    "stock_code",
    "trade_date",
    "entry_0931_open",
    "entry_0931_vwap",
    "entry_0931_volume",
    "entry_0931_close",
)


def _shanghai_timestamp(value) -> pd.Timestamp:
    timestamp = pd.to_datetime(value, errors="coerce")
    if pd.isna(timestamp):
        return pd.NaT
    if timestamp.tzinfo is None:
        return timestamp.tz_localize(SHANGHAI)
    return timestamp.tz_convert(SHANGHAI)


def normalize_tushare_stk_mins_0931(
    frame: pd.DataFrame,
    trade_date: date,
) -> pd.DataFrame:
    """Return the completed 09:30-09:31 bar in the execution-cache schema."""
    if frame is None or frame.empty:
        result = pd.DataFrame(columns=ENTRY_COLUMNS)
        result.attrs.update(getattr(frame, 'attrs', {}))
        result.attrs['normalization_audit'] = {'received_rows': 0, 'exact_0931_rows': 0,
                                             'valid_activity_rows': 0, 'valid_vwap_rows': 0, 'deduplicated_rows': 0}
        return result
    required = {
        "ts_code", "trade_time", "open", "high", "low", "close", "vol", "amount"
    }
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Tushare stk_mins response missing columns: {', '.join(missing)}")

    out = frame.copy()
    out["trade_time"] = out["trade_time"].map(_shanghai_timestamp)
    target = pd.Timestamp.combine(trade_date, ENTRY_BAR_TIME).tz_localize(SHANGHAI)
    out = out[out["trade_time"].eq(target)].copy()
    audit = {'received_rows': len(frame), 'provider_rows': frame.attrs.get('provider_rows', len(frame)),
             'exact_0931_rows': len(out)}
    for column in ("open", "high", "low", "close", "vol", "amount"):
        out[column] = pd.to_numeric(out[column], errors="coerce")
    valid_ohlc = (
        out[["open", "high", "low", "close"]].gt(0).all(axis=1)
        & out["high"].ge(out[["open", "close", "low"]].max(axis=1))
        & out["low"].le(out[["open", "close", "high"]].min(axis=1))
    )
    out = out[valid_ohlc & out["vol"].gt(0) & out["amount"].gt(0)].copy()
    audit['valid_activity_rows'] = len(out)
    out["entry_0931_vwap"] = out["amount"] / out["vol"]
    out = out[
        out["entry_0931_vwap"].between(out["low"] * 0.999, out["high"] * 1.001)
    ].copy()
    audit['valid_vwap_rows'] = len(out)
    out["stock_code"] = out["ts_code"].astype(str).str[:6].str.zfill(6)
    out["trade_date"] = trade_date
    out["entry_0931_open"] = out["open"]
    out["entry_0931_volume"] = out["vol"]
    out["entry_0931_close"] = out["close"]
    result = (
        out.loc[:, ENTRY_COLUMNS]
        .drop_duplicates(["stock_code", "trade_date"], keep="last")
        .sort_values("stock_code")
        .reset_index(drop=True)
    )
    audit['deduplicated_rows'] = len(result)
    result.attrs.update(frame.attrs)
    result.attrs['normalization_audit'] = audit
    return result


def fetch_tushare_historical_0931(
    symbols: list[str],
    trade_date: date,
    *,
    pro=None,
) -> pd.DataFrame:
    """Fetch one trading day's first completed continuous-auction minute.

    The currently subscribed ``stk_mins`` entitlement permits one request per
    hour, so callers should put the full point-in-time universe in one request.
    """
    if not symbols:
        return pd.DataFrame(columns=ENTRY_COLUMNS)
    client = pro or get_pro()
    frame = client.stk_mins(
        ts_code=",".join(symbols),
        freq="1min",
        start_date=f"{trade_date.isoformat()} 09:30:00",
        end_date=f"{trade_date.isoformat()} 09:31:00",
    )
    return normalize_tushare_stk_mins_0931(frame, trade_date)
