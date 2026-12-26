"""Offline cross-check of the mainland development calendar and daily treatment flags."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter
from datetime import timedelta
import json
from pathlib import Path

import numpy as np

from deepstock.data.cn_panel import DAILY
from deepstock.research.portfolio.adapters.cn import (
    CODE_CHANGES, _join, _opening_issue, exchange_symbol, normalize_session, status_history,
)
from deepstock.research.portfolio.fundamentals import local_date
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.capture_cn_status_history import (
    HOME, PROBE, SPANS, WHOLE, manifest, population, query, read_record,
)
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_listing_gaps import SESSION_SHA, disclosures, merge, pinned_sessions, supplement
from scripts.report_cn_opening_checks import calendar_slots, reviewed_notices
from scripts.report_cn_panel_admission import listing_bounds, verified_manifests
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_status_evidence import (
    HALT_KEYS, ST_KEYS, check_keys, evidence_tables,
)

EVIDENCE = DEFAULT.with_name("cn-issuer-evidence-20261225")
CAPTURES = {"priority": "41e0a52c6b2b7997c0c6057ef188125711b62a06",
            "development": "1dd3f3b0a72220a0aafc5c4f0e9e9ca38c9e1499"}
INTERRUPTED = "ee423626f0cb280f9fa903c636f808c140fadff9df0b004f64b98fafc7c0d640"
PINS = {"priority": "34a5d33b4f30547d84e1675ab3676295737b35fdb369042468952c432ca9d4c8",
        "development": "eb30f56fb1f9b85334aaef27a4c9c186b7ad1e9f61e73b90ab518eb78807b915"}
FLAGS = {None: 1, "": 1, "0": 2, "1": 3}
ST = ("absent", "blank", "normal", "warning")
TRADE = ("absent", "blank", "halt", "trade")
ORIGINAL = ("unknown", "normal", "warning")
ALIASES = {new: old for old, (new, _) in CODE_CHANGES.items()}


def distribution(values, labels):
    require(values.ndim == 1 and all(int(v) < len(labels) for v in np.unique(values)), "Invalid daily state")
    return {k: int(n) for k, n in zip(labels, np.bincount(values, minlength=len(labels)), strict=True) if n}


def cross(baseline, other):
    require(baseline.shape == other.shape, "Misaligned risk comparison")
    entries = tuple(a + "_" + b for a in ORIGINAL for b in ST)
    return distribution(baseline * len(ST) + other, entries)


def choose(code, day, current, prior, counts):
    """No fallback to a later alias. Distinct listings are never joined."""
    if code not in ALIASES:
        require(not prior, "Other listing used as an alias")
        return current
    old_active = exchange_symbol(code, day) == ALIASES[code]
    if current is not None and prior is not None:
        counts["overlap"] += 1
        counts["different"] += int(current != prior)
    elif prior is not None:
        counts["only_old_response"] += 1
    elif current is not None:
        counts["only_new_response"] += 1
    else:
        counts["neither"] += 1
    primary, unused = (prior, current) if old_active else (current, prior)
    counts["strict_missing_alternative_present"] += int(primary is None and unused is not None)
    return primary


def history(target, code, saved, counts):
    rows = {}
    for span in SPANS:
        req = query(code, span)
        subset, _ = read_record(target, req, saved[pin(req)])
        require(not rows.keys() & subset.keys(), "Repeated daily observations")
        counts["empty_responses"] += int(not subset)
        rows.update(subset)
    counts["empty_codes"] += int(not rows)
    counts["rows"] += len(rows)
    if code in PROBE:
        req = query(code, WHOLE)
        whole, _ = read_record(target, req, saved[pin(req)])
        require(whole == rows, "Probe and two-part history differ")
    return rows


def secondary(target, days, names, starts, stops, meta):
    risk = np.zeros((len(days), len(names)), dtype=np.uint8)
    trade = np.zeros_like(risk)
    counts, extra, alias = Counter(), Counter(), Counter()
    positions = {d: i for i, d in enumerate(days)}
    for j, name in enumerate(names):
        code = name["ts_code"]
        now = history(target, code, meta["responses"], counts)
        old = history(target, ALIASES[code], meta["responses"], counts) if code in ALIASES else {}
        for group in (now, old):
            extra["outside_sessions"] += len(group.keys() - positions.keys())
            extra["outside_lifetime"] += sum(d in positions and not starts[j] <= positions[d] < stops[j]
                                             for d in group)
        for i in range(int(starts[j]), int(stops[j])):
            day = days[i]
            entry = choose(code, day, now.get(day), old.get(day), alias)
            if entry is not None:
                trade[i, j], risk[i, j] = (FLAGS[v] for v in entry)
    require(counts == meta["counts"], "Incomplete control totals")
    return risk, trade, dict(counts=counts, extra=extra, aliases=alias)


def names_at(root, archive, days, population_rows, selected):
    _, _, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, population_rows, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Changed risk classification evidence")
    index = {n["ts_code"]: j for j, n in enumerate(selected)}
    out = np.zeros((len(days), len(selected)), dtype=np.uint8)
    seen = set()
    for req in requests_for("issuers", "development", days, population_rows):
        code = req.params.get("ts_code")
        if req.api != "namechange" or code not in index:
            continue
        rows, version = archive.read(req)
        require(version == versions[req.key] and code not in seen, "Unpinned or repeated name disclosure")
        is_st, known = status_history(code, days, rows)
        out[:, index[code]] = np.where(known, 1 + is_st.astype(np.uint8), 0)
        seen.add(code)
    require(seen == index.keys(), "Missing name history")
    return out


def timeline(days, names, start, stop, original, risk, trade):
    dates = np.arange(len(days))[:, None]
    live = (dates >= start) & (dates < stop)
    slots = calendar_slots(days)
    ipo = np.array([n["list_date"] for n in names])
    on_ipo = live & (dates == start) & (np.asarray(days)[:, None] == ipo)
    anniversaries = [bisect_left(days, (local_date(d) + timedelta(days=365)).strftime("%Y%m%d")) for d in ipo]
    mature = dates >= anniversaries
    masks = {"listed": live, "listing_day": on_ipo, "unknown_listing": on_ipo & (original == 0),
             "unknown_other": live & ~on_ipo & (original == 0)}
    for slot in ("month_end", "first_session", "sessions_2_to_5"):
        masks[slot] = live & np.array([slots.get(i) == slot for i in range(len(days))])[:, None]
    masks["mature_month_end"] = masks["month_end"] & mature
    masks["unknown_mature_month_end"] = masks["mature_month_end"] & (original == 0)
    tab = {key: cross(original[m], risk[m]) for key, m in masks.items()}
    trades = {key: distribution(trade[m], TRADE) for key, m in masks.items()}
    disagreements = live & (original > 0) & (risk >= 2) & (risk != original + 1)
    controls = {"disputed_days": int(disagreements.sum()), "issuers": int(np.any(disagreements, axis=0).sum()),
                "sessions": int(np.any(disagreements, axis=1).sum()),
                "status_on_disputes": distribution(trade[disagreements], TRADE)}
    return masks, tab, trades, disagreements, controls


CASES = ("off", "quoted_regular", "confirmed_halt", "listing_suspension", "halt_quote_conflict",
         "unknown_halt_timing", "delayed_open")


def trading_states(days, names, live, read):
    """Assign each listed day exactly one source category. Separately retain the band mask."""
    symbols = [n["ts_code"] for n in names]
    pool = set(symbols)
    listings = merge(disclosures(), supplement())
    notices = reviewed_notices()
    used, gaps = set(), []
    slots = calendar_slots(days)
    states = np.zeros(live.shape, dtype=np.uint8)
    bands = np.zeros_like(live)
    for i, day in enumerate(days):
        data = {api: read(day, api) for api in DAILY}
        fields, stats = normalize_session(day, symbols, live[i], data)
        require(not stats["obsolete_code"] and not stats["outside_lifetime"] and not stats["missing_limits"],
                "Different calendar or price coverage")
        quoted = np.isfinite(fields["close"])
        halted = fields["suspended"]
        absent = live[i] & ~quoted & ~halted
        bands[i] = quoted & ~fields["limit_known"]
        require(not np.any(quoted & halted) and int(quoted.sum()) == stats["quoted"]
                and int(halted.sum()) == stats["confirmed_halt"] and int(absent.sum()) == stats["unexplained_absence"],
                "Invalid trading partition")
        described = {r["symbol"] for r in listings if r["suspended_from"] <= day < r["stop_exclusive"]}
        require({symbols[j] for j in np.flatnonzero(absent)} == described, "Changed listing suspension dates")
        states[i, quoted] = 1
        states[i, halted] = 2
        states[i, absent] = 3
        for j in np.flatnonzero(bands[i]):
            if day != names[j]["list_date"]:
                used.add((exchange_symbol(symbols[j], day), day))
        withheld = np.flatnonzero(quoted & ~np.isfinite(fields["open"]))
        if not len(withheld):
            continue
        _, halts = _join(day, {k: data[k] if k == "suspend_d" else [] for k in DAILY}, pool, Counter())
        for j in withheld:
            code = symbols[j]
            entries = halts[code]
            untimed = any(r["suspend_type"] == "S" and not r.get("suspend_timing") for r in entries)
            resumed = any(r["suspend_type"] == "R" for r in entries)
            issue = _opening_issue(entries, untimed, resumed)
            require(issue in CASES[4:], "Unrecognized held opening type")
            states[i, j] = CASES.index(issue)
            if issue != "delayed_open":
                gaps.append(dict(code=code, orig=exchange_symbol(code, day), day=day,
                                 kind=issue, slot=slots.get(i, "other")))
    gaps.sort(key=lambda r: (r["day"], r["code"]))
    require(pin(gaps) == HALT_KEYS and used == notices.keys() and int(bands.sum()) == 395
            and np.array_equal(states > 0, live), "Different exception keys")
    return states, bands, gaps


def notice_checks(days, names, evidence, mask, trade, risk):
    by_key = {}
    unknown = []
    slots = calendar_slots(days)
    for i, j in zip(*np.where(mask), strict=True):
        day, code = days[i], names[j]["ts_code"]
        symbol, slot = exchange_symbol(code, day), slots.get(i, "other")
        unknown.append(dict(code=code, orig=symbol, day=day, slot=slot))
        by_key[symbol, day] = (ST[risk[i, j]], TRADE[trade[i, j]])
    unknown.sort(key=lambda r: (r["day"], r["code"]))
    require(pin(unknown) == ST_KEYS, "Unknown treatment dates changed")
    notices, halts, _, _ = evidence_tables(evidence=evidence)
    combined = Counter()
    require(notices.keys() == by_key.keys(), "Unreviewed treatment dates")
    for k, row in notices.items():
        if row["slot"] == "month_end":
            combined["_".join([row["assessment"], *by_key[k]])] += 1
    return unknown, notices, halts, combined


def compare_trading(trade, states, bands, original, risk, masks, disagreements):
    """Daily trading never establishes the first executable minute."""
    summary, by_risk, mismatch = {}, {}, {}
    expected = dict(confirmed_halt=306632, listing_suspension=28915, halt_quote_conflict=2011,
                    unknown_halt_timing=101, delayed_open=878, quoted=5977679, outside_band=395,
                    disputed_opens=2112, withheld=2990)
    quoted = (states == 1) | (states >= 4)
    disputed = (states == 4) | (states == 5)
    groups = {"quoted": quoted, "outside_band": bands, "disputed_opens": disputed, "withheld": states >= 4,
              "quoted_mature_month_end": quoted & masks["mature_month_end"]}
    for name in CASES[1:]:
        groups[name] = states == CASES.index(name)
    for name, mask in groups.items():
        if name in expected:
            require(int(mask.sum()) == expected[name], "Changed quote, opening or absence cohort")
        summary[name] = distribution(trade[mask], TRADE)
        by_risk[name] = cross(original[mask], risk[mask])
        mismatch[name] = int((disagreements & mask).sum())
    for key in ("month_end", "first_session", "sessions_2_to_5"):
        summary["disputed_" + key] = distribution(trade[masks[key] & disputed], TRADE)
    return dict(trade=summary, risk=by_risk, deviations=mismatch)


def adjacent(days, names, states, original, risk, trade, i, j, anchor):
    """Consult exactly one neighboring session under the same active exchange symbol."""
    if i < 0 or i >= len(days) or not states[i, j] or exchange_symbol(names[j]["ts_code"], days[i]) != anchor:
        return None
    return dict(day=days[i], primary=ORIGINAL[original[i, j]], other=ST[risk[i, j]],
                state=CASES[states[i, j]], trading=TRADE[trade[i, j]])


def partition(mask, conditions, names, days, states, original, risk, trade, monthly, listings):
    """Group exception dates without jumping across an available observation or an identity change."""
    spans, counts = [], Counter()
    prior = None
    for j, i in zip(*np.where(mask.T), strict=True):
        i, j = int(i), int(j)
        day = days[i]
        symbol = exchange_symbol(names[j]["ts_code"], day)
        issues = [key for key, v in conditions.items() if v[i, j]]
        require(issues and states[i, j], "Exception outside a listed interval")
        facts = (j, symbol, int(states[i, j]), int(original[i, j]), int(risk[i, j]), int(trade[i, j]), issues)
        if prior != (facts, i - 1):
            spans.append(dict(symbol=symbol, first=day, last=day, length=0, month_ends=0, listings=0,
                              code=names[j]["ts_code"], primary=ORIGINAL[original[i, j]],
                              other=ST[risk[i, j]], state=CASES[states[i, j]], trading=TRADE[trade[i, j]],
                              issues=issues))
        item = spans[-1]
        item["last"] = day
        item["length"] += 1
        item["month_ends"] += int(monthly[i, j])
        item["listings"] += int(listings[i, j])
        counts.update(issues)
        prior = facts, i
    require(all(counts[k] == int(m.sum()) for k, m in conditions.items()) and
            sum(r["length"] for r in spans) == int(mask.sum()), "Overlapping or missing status observations")
    return spans


def timeline_checks(days, names, states, original, risk, trade, masks, discrepancies, notices):
    live = masks["listed"]
    monthly, listings = masks["mature_month_end"], masks["listing_day"]
    quoted = (states == 1) | (states >= 4)
    inactive = (states == 2) | (states == 3)
    require(np.array_equal(quoted | inactive, live), "Missing status controls")
    defects = {"unknown": live & (original == 0), "risk_missing": live & (risk == 0),
               "risk_blank": live & (risk == 1), "trade_missing": live & (trade == 0),
               "trade_blank": live & (trade == 1), "risk_disagreement": discrepancies,
               "quoted_as_halt": quoted & (trade == 2), "inactive_as_traded": inactive & (trade == 3)}
    union = np.logical_or.reduce(list(defects.values()))
    spans = partition(union, defects, names, days, states, original, risk, trade, monthly, listings)
    transitions = []
    for i, j in zip(*np.where(masks["unknown_other"]), strict=True):
        symbol = exchange_symbol(names[j]["ts_code"], days[i])
        adjacent_day = [adjacent(days, names, states, original, risk, trade, k, j, symbol) for k in (i - 1, i, i + 1)]
        notice = notices[symbol, days[i]]
        transitions.append(dict(symbol=symbol, day=days[i], mature_month_end=bool(monthly[i, j]),
                                assessment=notice["assessment"], issuer_hash=notice["document_sha256"],
                                later_effective=notice["later_effective"], previous=adjacent_day[0],
                                current=adjacent_day[1], following=adjacent_day[2]))
    require(len(transitions) == len(notices), "Missing issuer status transition")
    return dict(spans=spans, changes=transitions)


def outline(packet):
    changes = packet["changes"]
    spans = packet["spans"]
    cohorts = {}
    for label in sorted({k for v in spans for k in v["issues"]} | {"all"}):
        subset = [v for v in spans if label == "all" or label in v["issues"]]
        by_state = Counter()
        for r in subset:
            by_state[r["state"]] += r["length"]
        cohorts[label] = dict(days=sum(by_state.values()), names=len({v["code"] for v in subset}),
                              runs=len(subset), longest=max(v["length"] for v in subset), states=by_state,
                              alias_days=sum(v["length"] for v in subset if v["symbol"] != v["code"]),
                              month_ends=sum(v["month_ends"] for v in subset),
                              listing_days=sum(v["listings"] for v in subset))

    def series(group):
        def pattern(row, field):
            return "_".join((row[d] or {}).get(field, "boundary") for d in ("previous", "current", "following"))
        return dict(n=len(group), primary=Counter(pattern(v, "primary") for v in group),
                    provider=Counter(pattern(v, "other") for v in group), trades=Counter(pattern(v, "trading") for v in group),
                    notice=Counter(v["assessment"] for v in group))
    return dict(exceptions=cohorts, nonlisting=series(changes), mature=series([x for x in changes if x["mature_month_end"]]),
                register=pin(packet))


def report(source=DEFAULT, target=HOME, evidence=EVIDENCE, scope="development", *, save_review=False):
    require(scope in PINS, "Unreviewed or missing daily evidence")
    codes, n = population(source)
    if scope == "priority":
        codes = codes[:n]
    saved = manifest(target, codes, scope)
    require(saved["sha256"] == PINS[scope] and saved["commit"] == CAPTURES[scope], "Different daily archive")
    if scope == "development":
        existing = [query(c, span) for c in codes for span in SPANS][:977] + [query(c, WHOLE) for c in PROBE]
        require(pin({pin(q): saved["responses"][pin(q)] for q in existing}) == INTERRUPTED,
                "A record from before the transport interruption changed")
    archive, days, all_names, read = pinned_sessions(source)
    keep = set(codes)
    names = [x for x in all_names if x["ts_code"] in keep]
    require(len(days) == 2674 and len(names) + len(keep & CODE_CHANGES.keys()) == len(codes),
            "Unmatched listing set")
    starts, stops = listing_bounds(names, days)
    original = names_at(source, archive, days, all_names, names)
    risk, trade, raw = secondary(target, days, names, starts, stops, saved)
    masks, st, traded, disagreements, checks = timeline(days, names, starts, stops, original, risk, trade)
    exceptions, rows, halts, review = notice_checks(days, names, evidence, masks["unknown_other"], trade, risk)
    result = dict(scope=scope, days=len(days), listings=len(names), raw=raw, risk=st, traded=traded,
                  conflicts=checks, monthly_notices=review, source=ISSUER_SHA, sessions=SESSION_SHA,
                  supplement=PINS[scope], strategy_input_approved=False, holdout_locked=True,
                  trials_run=0, input_changes=0, returns_evaluated=False)
    if scope == "development":
        expected = dict(listed=6313226, unknown_listing=1424, unknown_other=72, month_end=266050,
                        mature_month_end=253720, unknown_mature_month_end=8)
        require(all(int(masks[k].sum()) == count for k, count in expected.items()), "Changed risk denominator")
        states, bands, gaps = trading_states(days, names, masks["listed"], read)
        check_keys(exceptions, gaps, rows, halts)
        result.update(calendar=compare_trading(trade, states, bands, original, risk, masks, disagreements))
        comparison = timeline_checks(days, names, states, original, risk, trade, masks, disagreements, rows)
        packet = dict(comparison, source=ISSUER_SHA, sessions=SESSION_SHA, supplement=PINS[scope],
                      strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)
        if save_review:
            persist(target / "review", packet)
        result.update(continuity=outline(packet))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=("priority", "development"), default="development")
    parser.add_argument("--source", type=Path, default=DEFAULT)
    parser.add_argument("--target", type=Path, default=HOME)
    parser.add_argument("--evidence", type=Path, default=EVIDENCE)
    parser.add_argument("--save-review", action="store_true")
    args = parser.parse_args()
    print(json.dumps(report(args.source, args.target, args.evidence, args.scope, save_review=args.save_review),
                     sort_keys=True, allow_nan=False))
