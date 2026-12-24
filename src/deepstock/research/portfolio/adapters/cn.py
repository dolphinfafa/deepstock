"""Tushare normalization for independent mainland panel admission, without returns."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import time
import math
import re
import unicodedata

import numpy as np

from deepstock.data.cn_panel import DAILY, MAINLAND
from deepstock.data.store import DataQualityError
from ..fundamentals import local_date


FLOATS = ("open", "close", "volume", "amount", "adj", "turnover", "total_mcap", "float_mcap")
FLAGS = ("limit_up_open", "limit_down_open", "limit_known", "suspended")
_ST = re.compile(r"^(?:XD|XR|DR)?S?\*?ST")
# The current master key is an internal join key only. The listed security
# kept its identity on the documented effective dates. See the issuer notices
# linked in docs/research/cn-monthly-identity-20261224.md.
CODE_CHANGES = {"000022.SZ": ("001872.SZ", "20181226"),
                "000043.SZ": ("001914.SZ", "20191216")}


def exchange_symbol(symbol: str, day: str) -> str:
    """Resolve the historic exchange code for point-in-time display and ties."""
    local_date(day)
    for old, (current, effective) in CODE_CHANGES.items():
        if symbol == current and day < effective:
            return old
    return symbol


def status_history(symbol: str, days: list[str], rows: list[dict]) -> tuple[np.ndarray, np.ndarray]:
    """Return the ST flag and a separate known mask for dated, public names.

    Observational data must establish exactly one treatment for the session.
    An interval without an effective start cannot be placed on the calendar.
    """
    state = np.zeros(len(days), dtype=np.uint8)
    for row in rows:
        if row["ts_code"] != symbol:
            raise DataQualityError("Name history belongs to a different issuer")
        start, stop, announced = row["start_date"], row["end_date"], row["ann_date"]
        if not start:
            state[:] |= 4
            continue
        if stop and local_date(stop) < local_date(start):
            raise DataQualityError("Reversed name interval")
        local_date(start)
        left = bisect_left(days, start)
        right = bisect_right(days, stop) if stop else len(days)
        if right <= left:
            continue
        name = "".join(unicodedata.normalize("NFKC", row["name"] or "").upper().split())
        if not announced or not name:
            state[left:right] |= 4
            continue
        local_date(announced)
        public = max(left, bisect_right(days, announced))
        state[left:min(public, right)] |= 4
        state[public:right] |= 2 if _ST.match(name) else 1
    return state == 2, (state == 1) | (state == 2)


def _valid(value, *, zero=False) -> bool:
    return (type(value) in (float, int) and math.isfinite(value)
            and (value >= 0 if zero else value > 0))


def _opening_issue(notices, suspended, resumed):
    """Any quoted session needs positive evidence that a 09:30 open is possible."""
    if suspended:
        return "unknown_halt_timing" if resumed else "halt_quote_conflict"
    opening = time(9, 30)
    delayed = False
    for row in notices:
        timing = row.get("suspend_timing")
        if row["suspend_type"] == "R" and not timing:
            continue
        if row["suspend_type"] != "S" or not isinstance(timing, str):
            return "unknown_halt_timing"
        parts = [s.strip() for s in timing.split("-")]
        if len(parts) != 2 or any(not re.fullmatch(r"[0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?", s) for s in parts):
            return "unknown_halt_timing"
        try:
            start, stop = (time(*map(int, s.split(":"))) for s in parts)
        except ValueError:
            return "unknown_halt_timing"
        if start >= stop:
            return "unknown_halt_timing"
        delayed |= start <= opening < stop
    return "delayed_open" if delayed else None


def _join(day: str, data: dict, master: set[str], audit: Counter):
    indexed = {}
    halts = defaultdict(list)
    for source in DAILY:
        indexed[source] = {}
        raw_seen = set()
        for row in data[source]:
            code = row["ts_code"]
            if row["trade_date"] != day:
                raise DataQualityError(f"{source} session mismatch")
            if not MAINLAND.fullmatch(code):
                continue
            if source != "suspend_d" and code in raw_seen:
                raise DataQualityError(f"Ambiguous duplicate in {source}")
            raw_seen.add(code)
            if code in CODE_CHANGES:
                current, effective = CODE_CHANGES[code]
                if day < effective and current in master:
                    if code in master:
                        raise DataQualityError("Both sides of a security code change appear in the master")
                    code = current
                    audit["alias_rows"] += 1
                elif day >= effective:
                    audit["obsolete_code"] += 1
            if source == "suspend_d":
                halts[code].append(row)
            elif code in indexed[source]:
                prior = indexed[source][code]
                if prior["ts_code"] == row["ts_code"] or {**prior, "ts_code": row["ts_code"]} != row:
                    raise DataQualityError(f"Ambiguous duplicate in {source}")
                audit["matched_alias_pairs"] += 1
            else:
                indexed[source][code] = row
    for code, rows in halts.items():
        if len({row["ts_code"] for row in rows}) > 1:
            by_alias = defaultdict(set)
            for row in rows:
                by_alias[row["ts_code"]].add((row["suspend_type"], row.get("suspend_timing")))
            if len({frozenset(v) for v in by_alias.values()}) > 1:
                raise DataQualityError("Inconsistent historical halt aliases")
    return indexed, halts


def status_exceptions(day, master, alive, daily, suspensions):
    """Separate absent quotes from quoted halt disputes for offline diagnostics."""
    local_date(day)
    if not alive <= master:
        raise DataQualityError("Unknown listed security")
    data = {api: [] for api in DAILY}
    data.update(daily=daily, suspend_d=suspensions)
    audit = Counter()
    indexed, halts = _join(day, data, master, audit)
    quotes = indexed["daily"].keys()
    if audit["obsolete_code"] or quotes - alive:
        raise DataQualityError("Quote outside the historical listing interval")
    flagged = {s for s, rows in halts.items()
               if any(r["suspend_type"] == "S" and not r.get("suspend_timing") for r in rows)
               and not any(r["suspend_type"] == "R" for r in rows)}
    return alive - quotes - flagged, alive & quotes & flagged


def normalize_session(day: str, symbols: list[str], active: np.ndarray,
                      data: dict[str, list[dict]]) -> tuple[dict[str, np.ndarray], Counter]:
    """Join by identity, never by row order. Keep unverified fields missing."""
    local_date(day)
    n = len(symbols)
    if active.shape != (n,) or active.dtype != bool or len(set(symbols)) != n:
        raise DataQualityError("Invalid mainland symbol axis")
    f = {k: np.full(n, np.nan) for k in FLOATS}
    f.update({k: np.zeros(n, dtype=bool) for k in FLAGS})
    audit = Counter(expected=int(active.sum()))
    indexed, halts = _join(day, data, set(symbols), audit)
    daily = indexed["daily"]
    audit["outside_master"] = len(daily.keys() - set(symbols))
    for j, symbol in enumerate(symbols):
        bar = daily.get(symbol)
        if not active[j]:
            audit["outside_lifetime"] += int(bar is not None)
            continue
        notices = halts.get(symbol, ())
        suspended = any(r["suspend_type"] == "S" and not r.get("suspend_timing") for r in notices)
        resumed = any(r["suspend_type"] == "R" for r in notices)
        factor = indexed["adj_factor"].get(symbol, {}).get("adj_factor")
        if _valid(factor):
            f["adj"][j] = factor
        if bar is None:
            if suspended and not resumed:
                audit["confirmed_halt"] += 1
                f["suspended"][j] = True
                f["turnover"][j] = 0.0
            else:
                audit["unexplained_absence"] += 1
            continue
        audit["quoted"] += 1
        opening_issue = _opening_issue(notices, suspended, resumed)
        if opening_issue:
            audit[opening_issue] += 1
        if not _valid(factor):
            audit["invalid_adjustment"] += 1
        if (not all(_valid(bar.get(k)) for k in ("open", "close", "high", "low", "vol", "amount"))
                or not bar["low"] <= min(bar["open"], bar["close"]) <= max(bar["open"], bar["close"]) <= bar["high"]):
            audit["invalid_bar"] += 1
            continue
        f["open"][j], f["close"][j] = bar["open"], bar["close"]
        f["volume"][j], f["amount"][j] = bar["vol"] * 100, bar["amount"] * 1000
        if opening_issue:
            # Keep the observed close and activity, withholding only the unverified entry.
            f["open"][j] = np.nan
            audit["withheld_opens"] += 1
        basic = indexed["daily_basic"].get(symbol, {})
        if (_valid(basic.get("total_mv")) and _valid(basic.get("circ_mv"))
                and basic["total_mv"] >= basic["circ_mv"] and _valid(basic.get("turnover_rate"), zero=True)):
            f["total_mcap"][j], f["float_mcap"][j] = basic["total_mv"] * 10000, basic["circ_mv"] * 10000
            f["turnover"][j] = basic["turnover_rate"] / 100
        else:
            audit["invalid_basic"] += 1
        band = indexed["stk_limit"].get(symbol, {})
        up, down = band.get("up_limit"), band.get("down_limit")
        if not (_valid(up) and _valid(down) and down < up):
            audit["missing_limits"] += 1
        elif not down - 1e-6 <= bar["open"] <= up + 1e-6:
            audit["outside_limits"] += 1
        else:
            f["limit_known"][j] = True
            f["limit_up_open"][j] = abs(f["open"][j] - up) < 1e-6
            f["limit_down_open"][j] = abs(f["open"][j] - down) < 1e-6
    audit["open_at_upper_limit"] = int(f["limit_up_open"].sum())
    audit["open_at_lower_limit"] = int(f["limit_down_open"].sum())
    if audit["expected"] != audit["quoted"] + audit["confirmed_halt"] + audit["unexplained_absence"]:
        raise DataQualityError("Session accounting mismatch")
    return f, audit
