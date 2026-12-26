"""Count overlapping development data issues by their actual issuer-month. No portfolio selections."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
import gzip
import json
from pathlib import Path
import sqlite3

import numpy as np

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist, replay
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_statement_versions import EXTRA
from scripts.capture_cn_status_history import HOME
from scripts.report_cn_comparative_alerts import DEVELOPMENT, MISMATCH
from scripts.report_cn_component_geometry import GOOD
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_daily_conflicts import REGISTER
from scripts.report_cn_historical_disclosures import ADDITIONS
from scripts.report_cn_identity_residuals import retained
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import listing_bounds
from scripts.report_cn_share_exercise import CODE, LISTING, REFRESH, report as shares
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_status_crosscheck import CASES, names_at, trading_states
from scripts.report_cn_vintage_bridge import EVIDENCE

COMPARISONS = "901b6ccfdf9db6edc690638e9390fccaa37b4d1d17cacc0e543bf17e3ae8198c"
IDENTITY = "854db3225632a8908a43b5d6be406ad50af3c07b90c3cefefd50c6d132357fd8"
MONTHS = """
SELECT m.c, m.cut, s.p, s.missing, s.conflict, j.p, j.missing, j.conflict, j.revised, b.clean, b.added_only, b.alerts
FROM months m
LEFT JOIN summary s ON s.c=m.c AND s.cut=m.cut AND s.src='1'
LEFT JOIN summary j ON j.c=m.c AND j.cut=m.cut AND j.src='joined'
LEFT JOIN bridge b ON b.c=m.c AND b.cut=m.cut ORDER BY m.c,m.cut
"""
GAPS = {"absent", "new_gap", "still_incomplete"}
CANDIDATE = "same_period_addition"


def fiscal(prior, old_missing, old_conflict, current, missing, conflict, revised):
    if not prior:
        require(not current, "Changed publication population")
        return "absent"
    require(current and current >= prior and not old_conflict and not conflict and not revised,
            "Changed chronology, conflicting versions or altered component")
    if missing:
        return "still_incomplete" if old_missing else "new_gap"
    if old_missing:
        return CANDIDATE if current == prior else "new_period_addition"
    return "original_complete" if current == prior else "advanced_period"


def finance(base):
    target = base / EXTRA.name
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        prior = replay(db, base / DEFAULT.name, target, base / EVIDENCE.name, "development", False)
        require(prior["packet_sha256"] == DEVELOPMENT, "Different fiscal release archive")
        db.execute("CREATE INDEX components_by_role ON detail(c,cut,src,role)")
        comparisons = json.loads(gzip.decompress((target / "review" / (COMPARISONS + ".json.gz")).read_bytes()))
        require(pin(comparisons) == COMPARISONS and comparisons["original"] == DEVELOPMENT
                and not comparisons["returns_examined"] and comparisons["holdout_locked"], "Different comparison file")
        flagged = {}
        for record in db.execute(MISMATCH):
            issuer, day, role, term, stamp, old, after, compared, period, recent, origin = record
            require(role == "interim" and (issuer, day) not in flagged, "Multiple comparison concerns")
            flagged[issuer, day] = [issuer, term, stamp, old, after, compared, day, role, period, recent, origin]
        require(list(flagged.values()) == comparisons["records"], "Different comparison terms")
        result = {}
        for code, day, *fields in db.execute(MONTHS):
            state = fiscal(*fields[:7])
            clean, added, alerts = fields[7:]
            candidate = bool(clean and added and not alerts)
            key = (code, day)
            warning = "none"
            if key in flagged:
                warning = "ambiguous" if flagged[key][5] in ("?", "-", "!") else "difference"
            require(not candidate or (warning == "none" and state == CANDIDATE), "Inconsistent proposed addition")
            result[key] = (state, warning, candidate)
    require(len(result) == 253720 and Counter(s for s, _, _ in result.values()) == {
        "absent": 71, "original_complete": 245309, "advanced_period": 2099, "new_gap": 37,
        "still_incomplete": 132, CANDIDATE: 5721, "new_period_addition": 351},
        "Changed income comparisons")
    return result


def calendar(base):
    source = base / DEFAULT.name
    archive, days, names, read = pinned_sessions(source)
    start, stop = listing_bounds(names, days)
    dates = np.arange(len(days))[:, None]
    active = (dates >= start) & (dates < stop)
    require(active.sum() == 6313226, "Wrong development population")
    original = names_at(source, archive, days, names, names)
    risk = json.loads(gzip.decompress((base / HOME.name / "review" / (REGISTER + ".json.gz")).read_bytes()))
    require(pin(risk) == REGISTER and risk["sessions"] == SESSION_SHA and not risk["strategy_input_approved"]
            and risk["holdout_locked"], "Different risk keys")
    unknowns = {(r["symbol"], r["first"]) for r in risk["spans"] if "unknown" in r["issues"]}
    found = {(exchange_symbol(names[j]["ts_code"], days[i]), days[i])
             for i, j in zip(*np.where(active & (original == 0)), strict=True)}
    require(unknowns == found and len(found) == 1496, "Wrong treatment population")
    share = shares(source, base / ADDITIONS.name)
    require(share["window"]["exception"] == 15 and share["sessions_sha256"] == SESSION_SHA, "Wrong share sample")
    states, bands, _ = trading_states(days, names, active, read)
    return days, names, original, states, bands, share["inputs_sha256"]


def attributes(code, days, k, idx, risk, states, bands):
    """Keep the cutoff apart from future observations. Distinguish no quote and no trusted opening."""
    tags = set()
    for offset in range(6):
        t = k + offset
        stamp = days[t]
        condition = int(states[t, idx])
        require(0 <= condition < len(CASES) and (condition or offset), "Wrong listing window")
        if not condition:
            require(not bands[t, idx], "Band outside listing life")
            tags.add("off")
            continue
        prefix = "later_" if offset else "cut_"
        if not risk[t, idx]:
            tags.add(prefix + "risk")
        if code == CODE and LISTING <= stamp < REFRESH:
            tags.add(prefix + "shares")
        if bands[t, idx]:
            require(condition not in (2, 3), "Price constraint without a quote")
            tags.add(prefix + "band")
        if condition == 3:
            tags.add(prefix + "listing")
        elif condition == 2:
            tags.add(prefix + "halt")
        elif condition in (4, 5):
            tags.add(prefix + "dispute")
        elif condition == 6:
            tags.add(prefix + "delay")
    return tags


def issue(tags, prefix):
    return any(prefix + name in tags for name in ("risk", "shares", "listing", "band", "dispute"))


def tally(counts, tags):
    counts["months"] += 1
    counts.update(tags)
    if issue(tags, "cut_") and issue(tags, "later_"):
        counts["both_windows"] += 1
    if issue(tags, "cut_") or issue(tags, "later_"):
        counts["either_window"] += 1
    for side in ("cut_", "later_"):
        hit = {tag.removeprefix(side) for tag in tags if tag.startswith(side)}
        withheld = bool(hit & {"dispute", "delay"})
        if withheld:
            counts[side + "withheld"] += 1
        if withheld and "band" in hit:
            counts[side + "withheld_and_band"] += 1
        if withheld or "band" in hit:
            counts[side + "withheld_or_band"] += 1
        if hit & {"risk", "shares", "listing", "band", "dispute"}:
            counts[side + "exception"] += 1


def windows(days, codes, dates, risk, states, bands):
    """Recheck the complete calendar grid. A later delisting need not mean activity at any later open."""
    labels = calendar_slots(days)
    cuts = [j for j, slot in labels.items() if slot == "month_end"]
    require(len(cuts) == 108 and len(set(codes)) == len(dates) == len(codes), "Wrong listing axis")
    require(states.shape == bands.shape == risk.shape == (len(days), len(codes)), "Axes disagree")
    require(len({days[i][:6] for i in cuts}) == 108 and np.all((states >= 0) & (states <= 6)),
            "Wrong session states")
    mature = {}
    all_ages = defaultdict(Counter)
    all_mature = defaultdict(Counter)
    for i in cuts:
        age = np.array([(date.fromisoformat(days[i]) - d).days >= 365 for d in dates])
        bound = (states[i] > 0) & age
        mature[i] = np.flatnonzero(bound)
        for offset in range(6):
            j = i + offset
            condition = states[j]
            for counts, selector in ((all_ages, np.ones(len(codes), dtype=bool)), (all_mature, bound)):
                subset = counts[str(offset)]
                chosen = condition[selector]
                for n, total in enumerate(np.bincount(chosen, minlength=7)):
                    if total:
                        subset[CASES[n]] += int(total)
                subset["unknown_risk"] += int(((condition > 0) & (risk[j] == 0) & selector).sum())
                subset["outside_band"] += int((bands[j].astype(bool) & selector).sum())
                subset["withheld_and_band"] += int(((condition >= 4) & bands[j].astype(bool) & selector).sum())
    require(sum(len(ids) for ids in mature.values()) == 253720, "Different maturity scope")
    return mature, dict(all_ages), dict(all_mature)


def verify_calendar(all_ages, older):
    combined = sum((all_ages[str(i)] for i in range(2, 6)), Counter())
    for tab, checks in zip((all_ages["0"], all_ages["1"], combined),
                           [(266050, 715, 32, 3, 53, 5, 4), (266086, 714, 29, 2, 34, 0, 0),
                            (1064792, 2843, 221, 20, 154, 20, 16)], strict=True):
        actual = sum(tab[k] for k in CASES[1:])
        require((actual, tab["listing_suspension"], tab["halt_quote_conflict"], tab["unknown_halt_timing"],
                 tab["delayed_open"], tab["outside_band"], tab["withheld_and_band"]) == checks,
                "Different all-age window evidence")
    for value in older.values():
        require(sum(value[k] for k in CASES) == 253720, "Missing dates after maturity")
    require(older["0"]["unknown_risk"] == 8 and not older["0"]["off"], "Wrong cutoff statuses")


def joint(funds, days, names, risk, states, bands, evidence):
    codes = [n["ts_code"] for n in names]
    dates = [date.fromisoformat(n["list_date"]) for n in names]
    older, all_ages, mature = windows(days, codes, dates, risk, states, bands)
    verify_calendar(all_ages, mature)
    by_class, tags_by_group, by_status = (defaultdict(Counter) for _ in range(3))
    marked, overlap, times = [], Counter(), defaultdict(set)
    matched = set()
    for i, members in older.items():
        cut = days[i]
        for j in members:
            code = codes[j]
            key = (code, cut)
            require(key in funds, "Missing SQL issuer-month")
            state, alert, candidate = funds[key]
            attrs = attributes(code, days, i, j, risk, states, bands)
            tally(by_class[state], attrs)
            tally(by_class["all"], attrs)
            position = "no_source" if state == "absent" else "missing_term" if state in GAPS else alert
            tally(by_status[position], attrs)
            if candidate:
                matched.add(key)
                level = evidence.get(key, "release")
                tally(tags_by_group[level], attrs)
                tally(tags_by_group["all"], attrs)
            else:
                require(key not in evidence, "Evidence applied outside the frozen set")
                level = ""
            flags = set()
            if state in GAPS:
                flags.add("arithmetic")
            if alert != "none":
                flags.add("comparison")
            if candidate:
                flags.add("candidate")
            if issue(attrs, "cut_"):
                flags.add("cutoff")
            if issue(attrs, "later_"):
                flags.add("following")
            if flags:
                title = "+".join(sorted(flags))
                overlap[title] += 1
                times[title].add(cut)
            if attrs or flags:
                marked.append([code, cut, state, alert, level, sorted(attrs)])
    require(len(funds) == by_class["all"]["months"] == 253720 and len(matched) == 3694
            and evidence.keys() <= matched, "Wrong finance or document denominator")
    require(by_status["difference"]["months"] == 18925 and by_status["ambiguous"]["months"] == 143
            and by_class["all"]["cut_risk"] == 8 and by_class["all"]["cut_shares"] == 1,
            "Incorrect shared sample")
    for tab in (by_class, tags_by_group):
        summed = sum((v for k, v in tab.items() if k != "all"), Counter())
        require(summed == tab["all"], "Counts differ across source groups")
    require(sum(by_status.values(), Counter()) == by_class["all"], "Different comparative populations")
    stages = {k: set() for k in ("cut", "later")}
    for _, cut, _, _, _, evidence_tags in marked:
        for stage in stages:
            if issue(evidence_tags, stage + "_"):
                stages[stage].add(cut)
    return marked, dict(windows={k: len(v) for k, v in stages.items()}, overlap=overlap, times={t: len(v) for t, v in times.items()}, groups=dict(by_class),
                        notices=dict(by_status), documents=dict(tags_by_group), all_slots=all_ages, mature=mature)


def support(base):
    records = retained(base, IDENTITY)
    selected = {}
    for r in records["results"]:
        if r["primary"] in GOOD:
            layer = "strong" if r["columns"] else "label"
        elif r["annual"] in GOOD:
            layer = "annual_only"
        else:
            layer = "unresolved"
        key = (r["code"], r["cut"])
        require(key not in selected, "Repeated document observation")
        selected[key] = layer
    require(Counter(selected.values()) == {"strong": 2727, "label": 234, "annual_only": 54, "unresolved": 357},
            "Different supported arithmetic terms")
    return selected



def summarize(base, funds, days, names, risk, states, bands, share, save):
    require(share == "96f3345a47c63816c6fc6850533b44d6ca22c0c58ed706051297e1e43958231d", "Changed share windows")
    marked, stats = joint(funds, days, names, risk, states, bands, support(base))
    findings = dict(rows=marked, fiscal=DEVELOPMENT, comparisons=COMPARISONS, flags=REGISTER,
                    status=SESSION_SHA, shares=share, identity=IDENTITY, outcomes_examined=False,
                    holdout_locked=True, strategy_input_approved=False)
    if save:
        persist(base / EXTRA.name / "overlap", findings)
    return dict(stats, evidence=pin(findings), diagnostic_rows=len(marked), changes=0, outcomes_examined=False,
                holdout_locked=True, strategy_input_approved=False)


def report(base, *, save=False, progress=False):
    funds = finance(base)
    if progress:
        print(json.dumps(dict(issuer_months=len(funds))), flush=True)
    fields = calendar(base)
    if progress:
        print(json.dumps(dict(development_sessions=len(fields[0]))), flush=True)
    return summarize(base, funds, *fields, save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
