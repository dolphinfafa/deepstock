"""Point-in-time map between SEC CIKs and Norgate symbols, with validity windows.

Neither source carries the other's identifier, so the map is built from
dated evidence and every decision is recorded:

* ``ticker`` evidence uses the tickers SEC lists today, which describe current
  listings only. It is therefore admitted only for Norgate symbols that are
  still quoted (no ``-YYYYMM`` delisting suffix and quoted within
  ``CURRENT_GRACE_DAYS`` of the build date) and only for CIKs still filing.
  A reused ticker can never attach a delisted company to today's issuer.
* ``name`` evidence compares the normalised Norgate security name with the
  names a CIK actually used on dated filings (daily index) or in SEC's dated
  former-name list, and requires the name's usage period to overlap the
  symbol's quote life.
* ``override``: a reviewed manual entry with a reason and optional window.

Evidence only identifies the CIK. Each mapping row then carries
``valid_from``/``valid_to``: the CIK's filing span (renames included) within
the symbol's quote life, plus a few days so a filing's decision session falls
inside. A symbol whose candidate CIKs used the name in disjoint periods (for
example a holding-company reorganisation) gets one row per period
(``sequential``), each ending where the next CIK's evidence starts. Overlapping candidates are ``ambiguous`` and stay
unmapped. Every mapped window must contain at least one filing by the CIK,
and CIKs that keep filing long after a delisted symbol stopped trading are
flagged for review. Nothing is guessed.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import re

import pandas as pd

from deepstock.research.pit import is_member

SUFFIXES = {"INC", "INCORPORATED", "CORP", "CORPORATION", "CO", "COMPANY", "LTD", "LIMITED", "PLC", "LLC",
            "LP", "NV", "SA", "AG", "THE", "HOLDINGS", "HOLDING", "GROUP", "TRUST", "COS"}
STATE_TAG = re.compile(r"/[A-Z]{2,3}/?|\\[A-Z]{2,3}\\?")
DELISTED_SUFFIX = re.compile(r"-\d{6}$")
SHARE_CLASS = re.compile(r"\b(CLASS|CL|SERIES|SER)\s+[A-Z]\b|\bCOMMON STOCK\b|\bCOMMON SHARES\b|\bORDINARY SHARES\b")
NORGATE_COMMON_SUFFIX = re.compile(r"\s+common\s*$", re.IGNORECASE)
CURRENT_GRACE_DAYS = 10
ACTIVE_FILER_DAYS = 400
OUTLIVES_DAYS = 400
SEQUENTIAL_OVERLAP_DAYS = 31
SESSION_GRACE_DAYS = 7


def normalise_name(name: str | None) -> str:
    text = str(name or "").upper()
    text = STATE_TAG.sub(" ", text)
    text = SHARE_CLASS.sub(" ", text)
    text = text.replace("&", " AND ")
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    return " ".join(w for w in text.split() if w not in SUFFIXES)


def base_symbol(symbol: str) -> str:
    """Norgate delisted symbols carry a ``-YYYYMM`` suffix; class shares use '.' or '-'."""
    return DELISTED_SUFFIX.sub("", symbol.upper()).replace("-", ".").replace("/", ".")


def normalise_ticker(ticker: str) -> str:
    return str(ticker or "").upper().replace("-", ".").replace("/", ".")


@dataclass(frozen=True)
class CikEvidence:
    cik: int
    names: dict[str, tuple[date, date]]   # normalised name -> (first, last) dated usage
    tickers: frozenset[str]               # SEC's current tickers (current listings only)
    filing_dates: tuple[date, ...]        # sorted dates of every indexed filing

    @property
    def first_filing(self) -> date:
        return self.filing_dates[0]

    @property
    def last_filing(self) -> date:
        return self.filing_dates[-1]

    def filed_between(self, start: date, end: date) -> bool:
        import bisect
        i = bisect.bisect_left(self.filing_dates, start)
        return i < len(self.filing_dates) and self.filing_dates[i] <= end


def evidence_from_index(index_rows: pd.DataFrame, submissions_meta: dict[int, dict] | None = None) -> dict[int, CikEvidence]:
    """Per-CIK evidence from daily-index rows (cik, company, date_filed) and optional submissions metadata."""
    out: dict[int, CikEvidence] = {}
    frame = index_rows.assign(date_filed=pd.to_datetime(index_rows["date_filed"]).dt.date,
                              norm=index_rows["company"].map(normalise_name))
    for cik, group in frame.groupby("cik"):
        names = {n: (g["date_filed"].min(), g["date_filed"].max()) for n, g in group.groupby("norm") if n}
        tickers: set[str] = set()
        meta = (submissions_meta or {}).get(int(cik))
        if meta:
            tickers.update(normalise_ticker(t) for t in meta.get("tickers") or [])
            for former in meta.get("former_names") or []:
                if not (former.get("from") and former.get("to")):
                    continue  # undated former names are not point-in-time evidence
                key = normalise_name(former.get("name"))
                start, end = pd.Timestamp(former["from"]).date(), pd.Timestamp(former["to"]).date()
                prior = names.get(key)
                names[key] = (min(start, prior[0]), max(end, prior[1])) if prior else (start, end)
        out[int(cik)] = CikEvidence(int(cik), names, frozenset(tickers), tuple(sorted(set(group["date_filed"]))))
    return out


def _intersect(a: tuple[date, date], b: tuple[date, date]) -> tuple[date, date] | None:
    start, end = max(a[0], b[0]), min(a[1], b[1])
    return (start, end) if start <= end else None


def _disjoint(windows: list[tuple[date, date]]) -> bool:
    ordered = sorted(windows)
    return all((ordered[i + 1][0] - ordered[i][1]).days > -SEQUENTIAL_OVERLAP_DAYS for i in range(len(ordered) - 1))


def _mapping_windows(chosen: list[int], id_windows: dict[int, tuple[date, date]], evidence: dict[int, CikEvidence],
                     life: tuple[date, date]) -> dict[int, tuple[date, date]]:
    """Validity windows for identified CIKs.

    Evidence identifies the CIK; the CIK's identity then holds over its whole
    filing span (renames included) within the symbol's quote life, plus
    ``SESSION_GRACE_DAYS`` so a filing's decision session falls inside. When
    several CIKs follow each other, each window ends the day before the next
    CIK's dated evidence begins.
    """
    grace = timedelta(days=SESSION_GRACE_DAYS)
    ordered = sorted(chosen, key=lambda c: id_windows[c][0])
    out = {}
    for i, cik in enumerate(ordered):
        ev = evidence[cik]
        start = max(life[0], ev.first_filing) if i == 0 else max(life[0], id_windows[cik][0])
        end = min(life[1], ev.last_filing + grace)
        if i + 1 < len(ordered):
            end = min(end, id_windows[ordered[i + 1]][0] - timedelta(days=1))
        if start <= end:
            out[cik] = (start, end)
    return out


def build_crosswalk(securities: pd.DataFrame, evidence: dict[int, CikEvidence], *, as_of: date,
                    overrides: dict[str, dict] | None = None) -> pd.DataFrame:
    """Mapping rows: symbol, status, cik, method, valid_from, valid_to, candidates, warnings.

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
        first = pd.to_datetime(record["first_quote"], errors="coerce")
        last_value = record["last_quote"]
        last = pd.to_datetime(last_value, errors="coerce")
        delisted_symbol = bool(DELISTED_SUFFIX.search(symbol))
        # Norgate returns no terminal date for an ongoing quote lifetime.
        # Use the study's as-of bound for matching; retain the missing source value.
        has_terminal_date = pd.notna(last)
        open_lifetime = (pd.isna(last_value) or str(last_value).strip().lower() in {"", "none", "nat"}) and not delisted_symbol
        first_date = first.date() if pd.notna(first) else None
        last_date = last.date() if has_terminal_date else None
        base = {"symbol": symbol, "first_quote": first_date, "last_quote": last_date, "delisted": delisted_symbol}
        if first_date is None or (last_date is None and not open_lifetime) or (last_date and last_date < first_date):
            rows.append({**base, "status": "review", "cik": None, "method": None, "valid_from": None,
                         "valid_to": None, "candidates": "", "warnings": "invalid_quote_lifetime", "reason": ""})
            continue
        life = (first_date, last_date or as_of)
        delisted = delisted_symbol or life[1] < as_of - timedelta(days=CURRENT_GRACE_DAYS)
        base["delisted"] = delisted
        if overrides and symbol in overrides:
            for entry in overrides[symbol] if isinstance(overrides[symbol], list) else [overrides[symbol]]:
                window = (pd.Timestamp(entry.get("valid_from", life[0])).date(), pd.Timestamp(entry.get("valid_to", life[1])).date())
                rows.append({**base, "status": "matched", "cik": int(entry["cik"]), "method": "override",
                             "valid_from": window[0], "valid_to": window[1], "candidates": str(entry["cik"]),
                             "warnings": "", "reason": entry.get("reason", "")})
            continue
        windows: dict[int, tuple[date, date]] = {}
        methods: dict[int, set[str]] = {}
        if not delisted:
            for cik in by_ticker.get(base_symbol(symbol), ()):
                ev = evidence[cik]
                if (as_of - ev.last_filing).days > ACTIVE_FILER_DAYS:
                    continue
                window = _intersect(life, (ev.first_filing, ev.last_filing))
                if window:
                    windows[cik] = window
                    methods.setdefault(cik, set()).add("ticker")
        name = normalise_name(NORGATE_COMMON_SUFFIX.sub("", str(record.get("security_name") or "")))
        for cik in by_name.get(name, ()) if name else ():
            window = _intersect(life, evidence[cik].names[name])
            if window:
                prior = windows.get(cik)
                windows[cik] = (min(window[0], prior[0]), max(window[1], prior[1])) if prior else window
                methods.setdefault(cik, set()).add("name")
        candidates = sorted(windows)
        confirmed = [c for c in candidates if methods[c] == {"ticker", "name"}]
        if len(confirmed) == 1 and len(candidates) > 1 and not _disjoint([windows[c] for c in candidates]):
            candidates = confirmed  # ticker and dated name agree on one CIK; others are name-only collisions
        chosen: list[int] = []
        if len(candidates) == 1:
            chosen = candidates
        elif len(candidates) > 1 and _disjoint([windows[c] for c in candidates]):
            chosen = candidates
        if not chosen:
            rows.append({**base, "status": "ambiguous" if candidates else "unmatched", "cik": None, "method": None,
                         "valid_from": None, "valid_to": None, "candidates": ",".join(map(str, sorted(windows))),
                         "warnings": "", "reason": ""})
            continue
        for cik, window in _mapping_windows(chosen, windows, evidence, life).items():
            ev = evidence[cik]
            warnings = []
            if not ev.filed_between(*window):
                warnings.append("no_filing_in_window")
            if delisted and (ev.last_filing - life[1]).days > OUTLIVES_DAYS:
                warnings.append("cik_outlives_symbol")
            method = "+".join(sorted(methods[cik], reverse=True)) + ("_sequential" if len(chosen) > 1 else "")
            status = "review" if "no_filing_in_window" in warnings or "cik_outlives_symbol" in warnings else "matched"
            rows.append({**base, "status": status, "cik": cik, "method": method, "valid_from": window[0],
                         "valid_to": window[1], "candidates": ",".join(map(str, sorted(windows))),
                         "warnings": ",".join(warnings), "reason": ""})
    table = pd.DataFrame(rows)
    return _flag_shared_ciks(table)


def _flag_shared_ciks(table: pd.DataFrame) -> pd.DataFrame:
    """Flag a CIK mapped to several symbols with overlapping windows (dual classes or an error)."""
    table = table.copy()
    table["shared_cik_overlap"] = False
    matched = table[table["status"] == "matched"]
    for cik, group in matched.groupby("cik"):
        if len(group) < 2:
            continue
        spans = [(r.valid_from, r.valid_to, i) for i, r in group.iterrows()]
        for a in spans:
            for b in spans:
                if a[2] != b[2] and a[0] <= b[1] and b[0] <= a[1]:
                    table.loc[a[2], "shared_cik_overlap"] = True
    return table


def _covers(rows: pd.DataFrame, day: date) -> bool:
    return bool(((rows["valid_from"] <= day) & (rows["valid_to"] >= day)).any())


def coverage(crosswalk: pd.DataFrame, membership: dict[str, list[dict]], sessions: list) -> dict:
    """Share of index member-sessions covered by a matched mapping window (M2 target >= 98%)."""
    matched = crosswalk[crosswalk["status"] == "matched"]
    groups = {s: g for s, g in matched.groupby("symbol")}
    total = hit = 0
    unmapped: dict[str, int] = {}
    for symbol, intervals in membership.items():
        rows = groups.get(symbol)
        for day in sessions:
            if not is_member(intervals, day):
                continue
            total += 1
            if rows is not None and _covers(rows, day):
                hit += 1
            else:
                unmapped[symbol] = unmapped.get(symbol, 0) + 1
    worst = sorted(unmapped.items(), key=lambda kv: -kv[1])[:50]
    return {"member_sessions": total, "mapped_member_sessions": hit,
            "share": hit / total if total else float("nan"), "unmapped_symbols": len(unmapped),
            "largest_unmapped": worst}


def symbol_for_event(cik: int, session, crosswalk: pd.DataFrame, membership: dict[str, list[dict]],
                     liquidity: dict[str, float] | None = None) -> tuple[str | None, str]:
    """The index-member symbol mapped to a CIK on a session; dual classes pick the most liquid member."""
    day = pd.Timestamp(session).date()
    rows = crosswalk[(crosswalk["status"] == "matched") & (crosswalk["cik"] == cik)
                     & (crosswalk["valid_from"] <= day) & (crosswalk["valid_to"] >= day)]
    members = sorted({s for s in rows["symbol"] if is_member(membership.get(s, []), day)})
    if not members:
        return None, "not_member_or_unmapped"
    if len(members) == 1:
        return members[0], "unique"
    return sorted(members, key=lambda s: (-(liquidity or {}).get(s, 0.0), s))[0], "multi_class"


def read_crosswalk(path) -> pd.DataFrame:
    table = pd.read_csv(path)
    for column in ("valid_from", "valid_to"):
        table[column] = pd.to_datetime(table[column]).dt.date
    table["cik"] = table["cik"].astype("Int64")
    return table
