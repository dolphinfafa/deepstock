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

Amendment A3 (``config/us_sec_event_crosswalk_amendment_a3.json``) adds:

* SEC's bulk current ticker file as a second carrier of the same current
  ticker evidence, so a still-listed issuer whose first-pass name differs
  (SEC conformed names such as ``PRICE T ROWE GROUP INC`` or ``MOODYS CORP``)
  becomes a candidate and gets its submissions (former names) fetched.
* ``name_loose``: a fallback key, used only when the exact normalised name
  finds no dated candidate, that ignores word order, possessive apostrophes,
  dotted initials and a fixed list of abbreviations. It obeys the same dated
  overlap and ambiguity rules.
* dated delisting records (Forms 25-NSE, 25, 15) near the symbol's last quote:
  they break a tie among overlapping candidates for a delisted symbol and
  clear ``cik_outlives_symbol`` when the CIK was demonstrably delisted then.
* still-listed symbols whose CIK is still filing keep their mapping to the
  end of the quote life instead of stopping a week after the last filing.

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
DELISTING_MATCH_DAYS = 45
LOOSE_DROP = SUFFIXES | {"AND", "OF", "SHARES", "SHARE", "STOCK", "COMMON", "ORDINARY", "BENEFICIAL", "INTEREST",
                         "REGISTERED", "DEPOSITARY", "ADR", "ADS", "SBI"}
ABBREVIATIONS = {"INTL": "INTERNATIONAL", "INTERNATL": "INTERNATIONAL", "SVCS": "SERVICES", "SVC": "SERVICE",
                 "MFG": "MANUFACTURING", "HLDGS": "HOLDINGS", "HLDG": "HOLDING", "CTRS": "CENTERS",
                 "PPTYS": "PROPERTIES", "RLTY": "REALTY", "FINL": "FINANCIAL", "LABS": "LABORATORIES",
                 "INDS": "INDUSTRIES", "PHARMS": "PHARMACEUTICALS", "SYS": "SYSTEMS", "ENTMT": "ENTERTAINMENT",
                 "BANCORPORATION": "BANCORP", "CORPORATON": "CORPORATION", "COMPANIES": "COS"}
MIN_LOOSE_KEY_CHARS = 4


def normalise_name(name: str | None) -> str:
    text = str(name or "").upper()
    text = STATE_TAG.sub(" ", text)
    text = SHARE_CLASS.sub(" ", text)
    text = text.replace("&", " AND ")
    text = re.sub(r"[^A-Z0-9 ]", " ", text)
    return " ".join(w for w in text.split() if w not in SUFFIXES)


def _merge_initials(tokens: list[str]) -> list[str]:
    """``J M SMUCKER`` -> ``JM SMUCKER``: runs of single letters are one initialism."""
    out: list[str] = []
    run = ""
    for token in tokens + [""]:
        if len(token) == 1 and token.isalpha():
            run += token
            continue
        if run:
            out.append(run)
            run = ""
        if token:
            out.append(token)
    return out


def loose_keys(name: str | None) -> frozenset[str]:
    """Order-free fallback keys for one name (A3 ``name_loose``); empty when too short to be specific."""
    text = NORGATE_COMMON_SUFFIX.sub("", str(name or "")).upper()
    text = STATE_TAG.sub(" ", text)
    text = SHARE_CLASS.sub(" ", text)
    text = re.sub(r"['\u2019`]", "", text)
    keys = set()
    for variant in (text.replace(".", ""), text.replace(".", " ")):
        variant = re.sub(r"[^A-Z0-9 ]", " ", variant.replace("&", " AND "))
        tokens = [ABBREVIATIONS.get(t, t) for t in variant.split()]
        tokens = _merge_initials([t for t in tokens if t not in LOOSE_DROP])
        key = " ".join(sorted(tokens))
        if len(key.replace(" ", "")) >= MIN_LOOSE_KEY_CHARS:
            keys.add(key)
    return frozenset(keys)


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
    loose_names: dict[str, tuple[date, date]] = None  # A3 loose key -> (first, last) dated usage
    raw_names: dict[str, str] = None      # normalised name -> one SEC spelling (diagnostics only)
    delistings: tuple[date, ...] | None = None  # dated Forms 25/15; None when not fetched

    @property
    def first_filing(self) -> date:
        return self.filing_dates[0]

    @property
    def last_filing(self) -> date:
        return self.filing_dates[-1]

    def delisted_near(self, day: date, days: int = DELISTING_MATCH_DAYS) -> bool:
        return bool(self.delistings) and any(abs((d - day).days) <= days for d in self.delistings)

    def filed_between(self, start: date, end: date) -> bool:
        import bisect
        i = bisect.bisect_left(self.filing_dates, start)
        return i < len(self.filing_dates) and self.filing_dates[i] <= end


def _widen(spans: dict, key: str, start: date, end: date) -> None:
    prior = spans.get(key)
    spans[key] = (min(start, prior[0]), max(end, prior[1])) if prior else (start, end)


def evidence_from_index(index_rows: pd.DataFrame, submissions_meta: dict[int, dict] | None = None,
                        sec_tickers: dict[int, set[str]] | None = None) -> dict[int, CikEvidence]:
    """Per-CIK evidence from daily-index rows (cik, company, date_filed), optional submissions metadata
    and SEC's bulk current ticker file (``sec_tickers``: cik -> tickers)."""
    out: dict[int, CikEvidence] = {}
    frame = index_rows.assign(date_filed=pd.to_datetime(index_rows["date_filed"]).dt.date,
                              norm=index_rows["company"].map(normalise_name))
    for cik, group in frame.groupby("cik"):
        names, loose, raw = {}, {}, {}
        for (norm, company), g in group.groupby(["norm", "company"]):
            first, last = g["date_filed"].min(), g["date_filed"].max()
            if norm:
                _widen(names, norm, first, last)
                raw.setdefault(norm, company)
            for key in loose_keys(company):
                _widen(loose, key, first, last)
        tickers: set[str] = {normalise_ticker(t) for t in (sec_tickers or {}).get(int(cik), ())}
        meta = (submissions_meta or {}).get(int(cik))
        delistings = None
        if meta:
            tickers.update(normalise_ticker(t) for t in meta.get("tickers") or [])
            for former in meta.get("former_names") or []:
                if not (former.get("from") and former.get("to")):
                    continue  # undated former names are not point-in-time evidence
                key = normalise_name(former.get("name"))
                start, end = pd.Timestamp(former["from"]).date(), pd.Timestamp(former["to"]).date()
                if key:
                    _widen(names, key, start, end)
                    raw.setdefault(key, former.get("name"))
                for loose_key in loose_keys(former.get("name")):
                    _widen(loose, loose_key, start, end)
            if "delisting_filings" in meta:
                delistings = tuple(sorted({pd.Timestamp(d["filing_date"]).date() for d in meta["delisting_filings"]}))
        out[int(cik)] = CikEvidence(int(cik), names, frozenset(tickers), tuple(sorted(set(group["date_filed"]))),
                                    loose, raw, delistings)
    return out


def _intersect(a: tuple[date, date], b: tuple[date, date]) -> tuple[date, date] | None:
    start, end = max(a[0], b[0]), min(a[1], b[1])
    return (start, end) if start <= end else None


def _disjoint(windows: list[tuple[date, date]]) -> bool:
    ordered = sorted(windows)
    return all((ordered[i + 1][0] - ordered[i][1]).days > -SEQUENTIAL_OVERLAP_DAYS for i in range(len(ordered) - 1))


def _mapping_windows(chosen: list[int], id_windows: dict[int, tuple[date, date]], evidence: dict[int, CikEvidence],
                     life: tuple[date, date], *, listed: bool = False, as_of: date | None = None,
                     delisting_confirmed: set[int] = frozenset()) -> dict[int, tuple[date, date]]:
    """Validity windows for identified CIKs.

    Evidence identifies the CIK; the CIK's identity then holds over its whole
    filing span (renames included) within the symbol's quote life, plus
    ``SESSION_GRACE_DAYS`` so a filing's decision session falls inside. When
    several CIKs follow each other, each window ends the day before the next
    CIK's dated evidence begins.

    A3: for a still-listed symbol the last CIK keeps the mapping to the end of
    the quote life while it is still an active filer (identity does not lapse
    between filings). For a delisted symbol whose CIK has a dated delisting
    record near the last quote, the mapping ends at the last quote even if the
    CIK kept filing (for example as a debt-only filer).
    """
    grace = timedelta(days=SESSION_GRACE_DAYS)
    ordered = sorted(chosen, key=lambda c: id_windows[c][0])
    out = {}
    for i, cik in enumerate(ordered):
        ev = evidence[cik]
        start = max(life[0], ev.first_filing) if i == 0 else max(life[0], id_windows[cik][0])
        end = min(life[1], ev.last_filing + grace)
        last_cik = i + 1 == len(ordered)
        if last_cik and listed and as_of is not None and (as_of - ev.last_filing).days <= ACTIVE_FILER_DAYS:
            end = life[1]
        if last_cik and cik in delisting_confirmed:
            end = life[1]
        if i + 1 < len(ordered):
            end = min(end, id_windows[ordered[i + 1]][0] - timedelta(days=1))
        if start <= end:
            out[cik] = (start, end)
    return out


def build_crosswalk(securities: pd.DataFrame, evidence: dict[int, CikEvidence], *, as_of: date,
                    overrides: dict[str, dict] | None = None,
                    identity_filings: dict[int, list] | None = None) -> pd.DataFrame:
    """Mapping rows: symbol, status, cik, method, valid_from, valid_to, candidates, warnings.

    ``securities`` columns: symbol, security_name, first_quote, last_quote.
    """
    by_ticker: dict[str, set[int]] = {}
    by_name: dict[str, set[int]] = {}
    by_loose: dict[str, set[int]] = {}
    for cik, ev in evidence.items():
        for ticker in ev.tickers:
            by_ticker.setdefault(ticker, set()).add(cik)
        for name in ev.names:
            by_name.setdefault(name, set()).add(cik)
        for key in ev.loose_names or {}:
            by_loose.setdefault(key, set()).add(cik)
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
        base = {"symbol": symbol, "first_quote": first_date, "last_quote": last_date, "delisted": delisted_symbol,
                "notes": ""}
        if first_date is None or (last_date is None and not open_lifetime) or (last_date and last_date < first_date):
            rows.append({**base, "status": "review", "cik": None, "method": None, "valid_from": None,
                         "valid_to": None, "candidates": "", "warnings": "invalid_quote_lifetime", "reason": ""})
            continue
        life = (first_date, last_date or as_of)
        delisted = delisted_symbol or life[1] < as_of - timedelta(days=CURRENT_GRACE_DAYS)
        base["delisted"] = delisted
        if overrides and symbol in overrides:
            rows.extend(_override_rows(base, overrides[symbol], life, evidence, identity_filings or {}))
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
        security_name = str(record.get("security_name") or "")
        name = normalise_name(NORGATE_COMMON_SUFFIX.sub("", security_name))
        exact_name = False
        for cik in by_name.get(name, ()) if name else ():
            window = _intersect(life, evidence[cik].names[name])
            if window:
                exact_name = True
                prior = windows.get(cik)
                windows[cik] = (min(window[0], prior[0]), max(window[1], prior[1])) if prior else window
                methods.setdefault(cik, set()).add("name")
        if not exact_name:  # A3 fallback, never mixed with exact-name candidates
            for key in loose_keys(security_name):
                for cik in by_loose.get(key, ()):
                    window = _intersect(life, evidence[cik].loose_names[key])
                    if window:
                        prior = windows.get(cik)
                        windows[cik] = (min(window[0], prior[0]), max(window[1], prior[1])) if prior else window
                        methods.setdefault(cik, set()).add("name_loose")
        candidates = sorted(windows)
        confirmed = [c for c in candidates if len(methods[c]) == 2 and "ticker" in methods[c]]
        if len(confirmed) == 1 and len(candidates) > 1 and not _disjoint([windows[c] for c in candidates]):
            candidates = confirmed  # ticker and dated name agree on one CIK; others are name-only collisions
        if delisted and len(candidates) > 1 and not _disjoint([windows[c] for c in candidates]):
            near = [c for c in candidates if evidence[c].delisted_near(life[1])]
            if len(near) == 1:  # A3: only one overlapping candidate was delisted when the symbol stopped
                candidates = near
                methods[near[0]].add("delisting")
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
        confirmed_delisting = {c for c in chosen if delisted and evidence[c].delisted_near(life[1])}
        mapped = _mapping_windows(chosen, windows, evidence, life, listed=not delisted, as_of=as_of,
                                  delisting_confirmed=confirmed_delisting)
        for cik, window in mapped.items():
            ev = evidence[cik]
            warnings, notes = [], []
            if cik in confirmed_delisting:
                methods[cik].add("delisting")
            if not ev.filed_between(*window):
                warnings.append("no_filing_in_window")
            if delisted and (ev.last_filing - life[1]).days > OUTLIVES_DAYS:
                if cik in confirmed_delisting:
                    notes.append("outlives_symbol_delisting_record")
                else:
                    warnings.append("cik_outlives_symbol")
            if delisted and cik == max(mapped, key=lambda c: mapped[c][0]) and ev.delistings is not None \
                    and cik not in confirmed_delisting:
                notes.append("no_delisting_record_near_last_quote")
            method = "+".join(sorted(methods[cik], reverse=True)) + ("_sequential" if len(chosen) > 1 else "")
            status = "review" if "no_filing_in_window" in warnings or "cik_outlives_symbol" in warnings else "matched"
            rows.append({**base, "status": status, "cik": cik, "method": method, "valid_from": window[0],
                         "valid_to": window[1], "candidates": ",".join(map(str, sorted(windows))),
                         "warnings": ",".join(warnings), "reason": "", "notes": ",".join(notes)})
    table = pd.DataFrame(rows)
    return _flag_shared_ciks(table)


def _override_rows(base: dict, spec, life: tuple[date, date], evidence: dict[int, CikEvidence],
                   identity_filings: dict[int, list] | None = None) -> list[dict]:
    """Reviewed manual rows, each checked against the archive like an evidence match.

    An override needs a reason, a CIK present in the indexed archive with at
    least one filing inside its window, a window inside the quote life, and no
    overlap with the symbol's other override windows. Any failure puts the row
    in ``review``, so an entry with a mistyped CIK or date never counts.

    A foreign private issuer files 6-K and 20-F rather than 8-K, 10-K or 10-Q,
    so it is absent from the indexed archive. Its override may instead be
    verified by a filing of an explicitly approved form in the window from
    the CIK's SEC submissions (``identity_filings``: [form, filing_date, accession]). This
    verifies identity only; such filings never become events, so the M3 event
    universe is unchanged.
    """
    entries = spec if isinstance(spec, list) else [spec]
    windows = [(pd.Timestamp(e.get("valid_from", life[0])).date(), pd.Timestamp(e.get("valid_to", life[1])).date())
               for e in entries]
    rows = []
    for i, (entry, window) in enumerate(zip(entries, windows)):
        cik = int(entry["cik"])
        warnings = []
        if not str(entry.get("reason") or "").strip():
            warnings.append("override_without_reason")
        if window[0] > window[1] or window[0] < life[0] or window[1] > life[1]:
            warnings.append("override_outside_quote_life")
        ev = evidence.get(cik)
        notes = []
        if ev is None or not ev.filed_between(*window):
            forms = set(entry.get("identity_forms", ()))
            filed = sorted((pd.Timestamp(d).date(), f, accession)
                           for f, d, accession in (identity_filings or {}).get(cik, ())
                           if f in forms and window[0] <= pd.Timestamp(d).date() <= window[1])
            if filed:
                when, form, accession = filed[0]
                notes.append(f"verified_by_submissions:{form}:{when}:{accession}")
            elif ev is None:
                warnings.append("override_cik_not_in_index")
            else:
                warnings.append("no_filing_in_window")
        if any(j != i and window[0] <= other[1] and other[0] <= window[1] for j, other in enumerate(windows)):
            warnings.append("override_windows_overlap")
        rows.append({**base, "status": "review" if warnings else "matched", "cik": cik, "method": "override",
                     "valid_from": window[0], "valid_to": window[1], "candidates": str(cik),
                     "warnings": ",".join(warnings), "reason": entry.get("reason", ""), "notes": ",".join(notes)})
    return rows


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


def coverage(crosswalk: pd.DataFrame, membership: dict[str, list[dict]], sessions: list) -> dict:
    """Share of index member-sessions covered by a matched mapping window (M2 target >= 98%)."""
    matched = crosswalk[crosswalk["status"] == "matched"]
    groups = {symbol: list(zip(rows["valid_from"], rows["valid_to"])) for symbol, rows in matched.groupby("symbol")}
    total = hit = 0
    unmapped: dict[str, int] = {}
    for symbol, intervals in membership.items():
        windows = groups.get(symbol, ())
        for day in sessions:
            if not is_member(intervals, day):
                continue
            total += 1
            if any(start <= day <= end for start, end in windows):
                hit += 1
            else:
                unmapped[symbol] = unmapped.get(symbol, 0) + 1
    worst = sorted(unmapped.items(), key=lambda kv: -kv[1])[:50]
    return {"member_sessions": total, "mapped_member_sessions": hit,
            "share": hit / total if total else float("nan"), "unmapped_symbols": len(unmapped),
            "largest_unmapped": worst, "unmapped_counts": unmapped}


def gap_diagnostics(table: pd.DataFrame, securities: pd.DataFrame, evidence: dict[int, CikEvidence],
                    unmapped: dict[str, int], *, limit: int = 200, nearest: int = 3) -> pd.DataFrame:
    """Review sheet for the largest unmapped member-session gaps.

    For each symbol: its rows' statuses, candidates and warnings, and the
    nearest SEC names by word overlap with their dated usage, last filing and
    delisting records. Diagnostics only: nothing here is used for matching.
    """
    names = {str(r["symbol"]): str(r.get("security_name") or "") for r in securities.to_dict("records")}
    by_token: dict[str, set[tuple[int, str]]] = {}
    for cik, ev in evidence.items():
        for name in ev.names:
            for token in set(name.split()):
                by_token.setdefault(token, set()).add((cik, name))
    rows = []
    for symbol, missing in sorted(unmapped.items(), key=lambda kv: -kv[1])[:limit]:
        own = table[table["symbol"] == symbol]
        norm = normalise_name(NORGATE_COMMON_SUFFIX.sub("", names.get(symbol, "")))
        tokens = set(norm.split())
        pool = set().union(*(by_token.get(t, set()) for t in tokens)) if tokens else set()
        scored = sorted(((len(tokens & set(n.split())) / len(tokens | set(n.split())), cik, n) for cik, n in pool),
                        key=lambda x: (-x[0], x[1], x[2]))[:nearest]
        hints = []
        for score, cik, n in scored:
            ev = evidence[cik]
            first, last = ev.names[n]
            delist = ",".join(d.isoformat() for d in ev.delistings) if ev.delistings else ("unknown" if ev.delistings is None else "none")
            hints.append(f"{cik}|{(ev.raw_names or {}).get(n, n)}|{first}..{last}|last_filing {ev.last_filing}"
                         f"|delisting {delist}|score {score:.2f}")
        rows.append({"symbol": symbol, "unmapped_member_sessions": missing, "security_name": names.get(symbol),
                     "statuses": ",".join(sorted(set(own["status"].astype(str)))) if len(own) else "not_in_security_master",
                     "methods": ",".join(sorted(set(own["method"].dropna().astype(str)))),
                     "mapped_windows": ";".join(f"{r.valid_from}..{r.valid_to}" for r in own.itertuples()
                                                if r.status == "matched"),
                     "first_quote": own["first_quote"].iloc[0] if len(own) else None,
                     "last_quote": own["last_quote"].iloc[0] if len(own) else None,
                     "candidates": ",".join(sorted(set(own["candidates"].fillna("").astype(str)) - {""})),
                     "warnings": ",".join(sorted(set(",".join(own["warnings"].fillna("").astype(str)).split(",")) - {""})),
                     "nearest_sec_names": " ;; ".join(hints)})
    return pd.DataFrame(rows)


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
