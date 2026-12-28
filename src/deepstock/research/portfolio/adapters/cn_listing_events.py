"""Visibility of historical suspensions of listing. No price, trading or portfolio state."""
from __future__ import annotations

from dataclasses import dataclass
import re

from deepstock.data.cn_panel import MAINLAND
from deepstock.data.store import DataQualityError
from ..fundamentals import local_date


ENDINGS = frozenset({"resumption", "delisting", "delisting_trading"})


@dataclass(frozen=True)
class ListingEvent:
    symbol: str
    effective: str
    published: str
    kind: str
    evidence: str

    def __post_init__(self):
        local_date(self.effective)
        local_date(self.published)
        if (not MAINLAND.fullmatch(self.symbol) or self.kind not in ENDINGS | {"start"}
                or not re.fullmatch(r"[0-9a-f]{64}", self.evidence)):
            raise DataQualityError("Invalid listing event")


def visible(events, day: str, *, as_of: str) -> list[ListingEvent]:
    """Select only prior publications and effective dates. A repeated start can corroborate the first one."""
    if local_date(day) > local_date(as_of):
        raise DataQualityError("Future listing observation")
    independent, seen = {}, set()
    for event in events:
        if event.published >= as_of or event.effective > day:
            continue
        key = event.symbol, event.effective
        source = key, event.published
        if source in seen:
            raise DataQualityError("Repeated issuer event on a publication date")
        seen.add(source)
        other = independent.get(key)
        if other is not None:
            if other.kind != event.kind or event.kind != "start":
                raise DataQualityError("Ambiguous dated listing notices")
            if event.published > other.published:
                continue
        independent[key] = event
    return [independent[k] for k in sorted(independent)]


def suspended_listings(events, day: str, *, as_of: str) -> dict[str, ListingEvent]:
    """Only affirmative, visible suspensions. Absence from the result establishes no trading rights."""
    active = {}
    terminal = set()
    for event in visible(events, day, as_of=as_of):
        name = event.symbol
        if event.kind == "start":
            if name in active or name in terminal:
                raise DataQualityError("Overlapping or post-delisting start")
            active[name] = event
        else:
            if name not in active:
                raise DataQualityError("Ending without a visible start")
            active.pop(name)
            if event.kind in ("delisting", "delisting_trading"):
                terminal.add(name)
    return active


def missing_states(notices, absent, quoted, halted):
    """Label existing absences only. A listing suspension never supplies a zero-turnover observation."""
    if absent & (quoted | halted) or quoted & halted or not notices.keys() <= absent:
        raise DataQualityError("Listing evidence conflicts with observed session status")
    if any(v.symbol != s or v.kind != "start" for s, v in notices.items()):
        raise DataQualityError("Different listing or event type")
    return {s: notices.get(s) for s in sorted(absent)}
