"""Point-in-time trailing earnings for the mainland monthly panel."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, time
from functools import lru_cache
import math

from deepstock.data.store import DataQualityError

EARNINGS_TTM = "earnings_ttm_cny"
QUARTERS = {"0331", "0630", "0930", "1231"}


@lru_cache(maxsize=50000)
def local_date(raw: str) -> date:
    if isinstance(raw, str) and len(raw) == 8 and raw.isascii() and raw.isdigit():
        try:
            return date.fromisoformat(raw)
        except ValueError:
            pass
    raise DataQualityError("Invalid mainland calendar date")


def _ttm(visible: dict[str, float], period: str) -> float:
    current = visible[period]
    if period.endswith("1231"):
        return current
    prior = str(int(period[:4]) - 1)
    return current + visible.get(prior + "1231", math.nan) - visible.get(prior + period[4:], math.nan)


def earnings_vintages(symbol: str, rows: list[dict], through: str) -> tuple[list[dict], Counter]:
    """Use observable vintages only, including changes to an older TTM component.

    A new period with missing components invalidates the previous estimate.
    The update flag describes the extract, not what was known at the cutoff.
    """
    local_date(through)
    stats = Counter(income_rows=len(rows))
    versions = defaultdict(set)
    for row in rows:
        if row["ts_code"] != symbol:
            raise DataQualityError("Statement belongs to a different issuer")
        if str(row["report_type"]) != "1":
            stats["other_type"] += 1
            continue
        actual = row.get("f_ann_date")
        if not actual:
            stats["missing_actual"] += 1
            continue
        if local_date(actual) > local_date(through):
            stats["outside_window"] += 1
            continue
        period = row["end_date"]
        if local_date(period) >= local_date(actual) or period[4:] not in QUARTERS:
            raise DataQualityError("Invalid fiscal period or announcement chronology")
        raw = row.get("n_income_attr_p")
        if raw is not None and (type(raw) not in (int, float) or not math.isfinite(raw)):
            raise DataQualityError("Invalid consolidated net income")
        key = (actual, period)
        if raw in versions[key]:
            stats["identical_duplicates"] += 1
        versions[key].add(raw)
    updates = defaultdict(dict)
    for (actual, period), values in versions.items():
        if len(values) > 1:
            stats["conflicting_vintages"] += 1
        value = next(iter(values)) if len(values) == 1 else None
        updates[actual][period] = math.nan if value is None else float(value)
    records, visible = [], {}
    for actual in sorted(updates):
        stats["revisions"] += len(visible.keys() & updates[actual].keys())
        visible.update(updates[actual])
        latest = max(visible)
        ttm = _ttm(visible, latest)
        if math.isinf(ttm):
            raise DataQualityError("Trailing income overflow")
        stats["available_ttm" if math.isfinite(ttm) else "missing_component"] += 1
        records.append({"symbol": symbol, "field": EARNINGS_TTM, "period_end": local_date(latest),
                        "announced_at": datetime.combine(local_date(actual), time.max), "value": ttm})
    return records, stats
