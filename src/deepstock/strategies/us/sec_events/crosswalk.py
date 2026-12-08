"""Point-in-time map between SEC CIKs and Norgate symbols.

Neither source carries the other's identifier, so the map is built from
evidence and every decision is recorded:

1. ``ticker``: the Norgate base symbol equals a ticker SEC lists for the CIK,
   and the CIK filed while the symbol was quoted.
2. ``name``: the normalised Norgate security name equals a normalised SEC
   name (current, former, or as printed in the daily index) used by the CIK
   while the symbol was quoted.
3. ``override``: a reviewed manual entry with a reason.

A symbol with more than one surviving CIK is ``ambiguous`` and stays
unmapped until an override resolves it. Nothing is guessed.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re

import pandas as pd

from deepstock.research.pit import is_member

SUFFIXES = {"INC", "INCORPORATED", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "LIMITED", "PLC", "LLC",
            "LP", "L P", "NV", "N V", "SA", "AG", "THE", "HOLDINGS", "HOLDING", "GROUP", "TRUST", "COS"}
STATE_TAG = re.compile(r"/[A-Z]{2,3}/?|\\[A-Z]{2,3}\\?")
DELISTED_SUFFIX = re.compile(r"-\d{6}$")
SHARE_CLASS = re.compile(r"\b(CLASS|CL|SERIES|SER)\s+[A-Z]\b|\bCOMMON STOCK\b|\bCOMMON SHARES\b|\bORDINARY SHARES\b")


def normalise_name(name: str | None) -> str:
    text = str(name or "").upper()
    text = STATE_TAG.sub(" ", text)
    text = SHARE_CLASS.sub(" ", text)
    text = text.replace("&", " AND ")
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    words = [w for w in text.split() if w not in SUFFIXES]
    return " ".join(words)


def base_symbol(symbol: str) -> str:
    """Norgate delisted symbols carry a ``-YYYYMM`` suffix; class shares use '.' or '-'."""
    return DELISTED_SUFFIX.sub("", symbol.upper()).replace("-", ".").replace("/", ".")


def normalise_ticker(ticker: str) -> str:
    return str(ticker or "").upper().replace("-", ".").replace("/", ".")


@dataclass(frozen=True)
class CikEvidence:
    cik: int
    names: dict[str, tuple[date, date]]   # normalised name -> (first, last) date it was used
    tickers: frozenset[str]
    first_filing: date
    last_filing: date


def evidence_from_index(index_rows: pd.DataFrame, submissions_meta: dict[int, dict] | None = None) -> dict[int, CikEvidence]:
    """Build per-CIK evidence from daily-index rows (cik, company, date_filed) and optional submissions metadata."""
    out: dict[int, CikEvidence] = {}
    frame = index_rows.assign(date_filed=pd.to_datetime(index_rows["date_filed"]).dt.date,
                              norm=index_rows["company"].map(normalise_name))
    for cik, group in frame.groupby("cik"):
        names = {n: (g["date_filed"].min(), g["date_filed"].max()) for n, g in group.groupby("norm")}
        tickers: set[str] = set()
        meta = (submissions_meta or {}).get(int(cik))
        if meta:
            tickers.update(normalise_ticker(t) for t in meta.get("tickers") or [])
            for former in meta.get("former_names") or []:
                start = pd.Timestamp(former["from"]).date() if former.get("from") else group["date_filed"].min()
                end = pd.Timestamp(former["to"]).date() if former.get("to") else group["date_filed"].max()
                key = normalise_name(former.get("name"))
                prior = names.get(key)
                names[key] = (min(start, prior[0]), max(end, prior[1])) if prior else (start, end)
        out[int(cik)] = CikEvidence(int(cik), names, frozenset(tickers), group["date_filed"].min(), group["date_filed"].max())
    return out


def _overlaps(a: tuple[date, date], b: tuple[date, date]) -> bool:
    return a[0] <= b[1] and b[0] <= a[1]


def build_crosswalk(securities: pd.DataFrame, evidence: dict[int, CikEvidence],
                    overrides: dict[str, dict] | None = None) -> pd.DataFrame:
    """One row per Norgate symbol: status matched/ambiguous/unmatched, CIK and method.

    ``securities`` columns: symbol, security_name, first_quote, last_quote.
    """
    by_ticker: dict[str, set[int]] = {}
    by_name: dict[str, set[int]] = {}
    for cik, ev in evidence.items():
        for ticker in ev.tickers:
            by_ticker.setdefault(ticker, set()).add(cik)
        for name in ev.names:
            by_name.setdefault(name, set()).add(cik)
    rows = []
    for record in securities.to_dict("records"):
        symbol = record["symbol"]
        life = (pd.Timestamp(record["first_quote"]).date(), pd.Timestamp(record["last_quote"]).date())
        if overrides and symbol in overrides:
            entry = overrides[symbol]
            rows.append({"symbol": symbol, "status": "matched", "cik": int(entry["cik"]), "method": "override",
                         "candidates": str(entry["cik"]), "reason": entry.get("reason", "")})
            continue
        ticker_hits = {c for c in by_ticker.get(base_symbol(symbol), ())
                       if _overlaps(life, (evidence[c].first_filing, evidence[c].last_filing))}
        name = normalise_name(record.get("security_name"))
        name_hits = {c for c in by_name.get(name, ()) if _overlaps(life, evidence[c].names[name])} if name else set()
        both = ticker_hits & name_hits
        if len(both) == 1:
            cik, method = next(iter(both)), "ticker+name"
        elif not both and len(ticker_hits) == 1 and not name_hits:
            cik, method = next(iter(ticker_hits)), "ticker"
        elif not both and len(name_hits) == 1 and not ticker_hits:
            cik, method = next(iter(name_hits)), "name"
        else:
            cik, method = None, None
        candidates = sorted(ticker_hits | name_hits)
        status = "matched" if cik is not None else ("ambiguous" if candidates else "unmatched")
        rows.append({"symbol": symbol, "status": status, "cik": cik, "method": method,
                     "candidates": ",".join(map(str, candidates)), "reason": ""})
    return pd.DataFrame(rows)


def coverage(crosswalk: pd.DataFrame, membership: dict[str, list[dict]], sessions: list) -> dict:
    """Share of index member-sessions whose symbol is mapped (the M2 acceptance metric, target >= 98%)."""
    mapped = set(crosswalk.loc[crosswalk["status"] == "matched", "symbol"])
    total = hit = 0
    unmapped: dict[str, int] = {}
    for symbol, intervals in membership.items():
        days = sum(is_member(intervals, d) for d in sessions)
        total += days
        if symbol in mapped:
            hit += days
        elif days:
            unmapped[symbol] = days
    worst = sorted(unmapped.items(), key=lambda kv: -kv[1])[:50]
    return {"member_sessions": total, "mapped_member_sessions": hit,
            "share": hit / total if total else float("nan"), "unmapped_symbols": len(unmapped),
            "largest_unmapped": worst}


def symbol_for_event(cik: int, session, crosswalk: pd.DataFrame, membership: dict[str, list[dict]],
                     liquidity: dict[str, float] | None = None) -> tuple[str | None, str]:
    """The index-member symbol for a CIK on a session; dual classes pick the most liquid member."""
    symbols = crosswalk.loc[(crosswalk["status"] == "matched") & (crosswalk["cik"] == cik), "symbol"].tolist()
    members = [s for s in symbols if is_member(membership.get(s, []), session)]
    if not members:
        return None, "not_member_or_unmapped"
    if len(members) == 1:
        return members[0], "unique"
    ranked = sorted(members, key=lambda s: (-(liquidity or {}).get(s, 0.0), s))
    return ranked[0], "multi_class"
