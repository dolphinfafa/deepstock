"""Index all C1 unresolved income and comparative records by their actual monthly keys."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.report_cn_additional_index import EXPECTED, ROOT, SECTION
from scripts.report_cn_comparative_replay import CONTROL
from scripts.report_cn_component_grid import GRID, grid
from scripts.report_cn_dated_repairs import AREA as PERIODS, REGISTER as REPAIRS, load
from scripts.report_cn_missing_chronology import MISSING, REGISTER as INCOMPLETE
from scripts.report_cn_monthly_overlap import GAPS
from scripts.report_cn_prior_links import ANCHORS, open_register
from scripts.report_cn_turnover_suspensions import SAFETY
from scripts.report_cn_turnover_windows import AREA, DEFAULT, pin, require

PRIOR = "69097df58192b8488b069705ffda6f23596378359d8f22870e47f267e00f1c8e"
SOURCES = [REPAIRS, INCOMPLETE, CONTROL, EXPECTED, PRIOR]
HISTORY = {"original_complete", "advanced_period", "same_period_addition", "new_period_addition"} | GAPS
CANDIDATES = {"manual": "strong", "release_warning": "release", "annual_only": "annual_only",
              "other_evidence": "unresolved"}


def by_key(rows, code, n):
    index = {(r[code], r["cutoff"]): r for r in rows}
    require(len(rows) == len(index) == n, "Duplicate or missing issuer-month")
    return index


def sources(base):
    repairs = load(base / PERIODS / "repairs", REPAIRS)
    missing = load(base / MISSING / "lookup", INCOMPLETE)
    tests = load(base / PERIODS / "comparative-control", CONTROL)
    individual = load(base / ROOT / SECTION, EXPECTED)
    earlier = open_register(base / ANCHORS / "linked", PRIOR)
    repair = by_key(repairs["records"], "code", 8411)
    absent = by_key(missing["records"], "code", 240)
    signed = by_key(tests["records"], "issuer", 19068)
    extended = by_key(individual["records"], "symbol", 17432)
    initial = {(r["item"][0], r["item"][6]): r for r in earlier["records"]}
    require(len(initial) == len(earlier["records"]) == 1636 and not individual["combined_supplements"]
            and not initial.keys() & extended.keys() and initial.keys() | extended.keys() == signed.keys()
            and absent.keys() <= repair.keys() and not absent.keys() & signed.keys(), "Different income scopes")
    return repair, absent, signed, extended, initial


def evidence(alert, record, extended, earlier):
    if alert == "none":
        require(record is extended is earlier is None, "Alert without historical comparison")
        return []
    require(record and (extended is None) != (earlier is None), "Missing or overlapping comparison records")
    group, change = record["state"], record["result"]
    require(group in ("opposite", "different", "ambiguous")
            and alert == ("ambiguous" if group == "ambiguous" else "difference")
            and ((group == "ambiguous" and change == "unresolved") or
                 (group != "ambiguous" and change in ("opposite", "same_sign"))),
            "Mixed component and trailing signs")
    if extended:
        require(group == "different" and extended["pair"] == record["pair"] and extended["result"] == change
                and extended["state"] in {"original", "individual", "new_restricted", "new_conditional", "open"},
                "Comparison index does not match dated terms")
        kind, explicit = extended["state"], extended["with_before"]
    else:
        require(group in {"opposite", "ambiguous"} and earlier["group"] == group
                and pin(earlier["item"][:6]) == record["pair"] and
                (group != "ambiguous" or not earlier["supported"]), "Wrong earlier comparison")
        kind, explicit = ("linked" if earlier["supported"] else "open"), earlier["explicit"]
    require(not explicit or kind != "open", "Unsupported before amount")
    return [group, change, kind, explicit, record["pair"]]


def fiscal(key, history, selected, record, missing):
    require(history in HISTORY and (history in GAPS) == bool(missing), "Wrong earnings history")
    if history == "original_complete":
        require(not selected and not record, "Unexpected original repair")
        return []
    require(record and record["history"] == history and record["exchange_code"] == exchange_symbol(*key),
            "Incorrect period or symbol")
    state = record["status"]
    layer = CANDIDATES.get(state, "")
    if state == "two_readers":
        layer = "strong" if record["strong_columns"] else "label"
    require(selected == layer and (not layer or history == "same_period_addition"), "Changed candidate evidence")
    if missing:
        require((missing["reason"] == "annual_unavailable" and missing["caution"] is None and
                 state in {"same_day", "later"}) or
                (missing["reason"] == "missing_provider_history" and
                 missing["caution"] == (state == "prior_caution") and
                 state in {"prior_clean", "prior_caution", "former_original", "former_comparative"}),
                "Later report mixed with documentary evidence")
    return [state, bool(record["cautions"]), missing["evidence"] if missing else ""]


def index(grid, materials):
    amounts, absent, signed, extended, initial = (dict(v) for v in materials)
    out, pairs = [], Counter()
    for entry in grid["entries"]:
        key = (entry[0], entry[1])
        history, alert, candidate = entry[2:5]
        finance = fiscal(key, history, candidate, amounts.pop(key, None), absent.pop(key, None))
        proof = evidence(alert, signed.pop(key, None), extended.pop(key, None), initial.pop(key, None))
        require(not candidate or not proof, "Comparison in original candidate population")
        if finance or proof:
            out.append([*key, finance, proof])
        if proof:
            pairs[proof[0]] += 1
    require(not any((amounts, absent, signed, extended, initial)) and
            pairs == {"opposite": 1493, "different": 17432, "ambiguous": 143},
            "Unmatched monthly or source record")
    return out


def totals(records):
    summary = {}
    for target, n in (("different", 17432), ("opposite", 1493), ("ambiguous", 143)):
        sample = [r[3] for r in records if r[3] and r[3][0] == target]
        require(len(sample) == n, "Wrong comparison class")
        opposite = [v for v in sample if v[1] == "opposite"]
        summary[target] = dict(all=n, states=Counter(v[2] for v in sample), opposite=len(opposite),
                               explicit=sum(v[3] for v in sample), opposite_explicit=sum(v[3] for v in opposite),
                               opposite_states=Counter(v[2] for v in opposite))
    return dict(distinct=len(records), groups=summary,
                historical=sum(bool(r[2]) for r in records), contrast=sum(bool(r[3]) for r in records),
                intersection=sum(bool(r[2] and r[3]) for r in records),
                absence=Counter(r[2][2] for r in records if r[2] and r[2][2]))


def inspect(base):
    records = index(grid(base), sources(base))
    stats = totals(records)
    require(stats["historical"] == 8411 and stats["contrast"] == 19068 and
            stats["intersection"] + stats["distinct"] == 8411 + 19068, "Incorrect overlap")
    return dict(records=records, grid=GRID, sources=SOURCES, summary=stats, **SAFETY)


def report(base, *, save=False):
    packet = inspect(base)
    if save:
        require(persist(base / AREA / "component_terms", packet) == pin(packet), "Changed income check")
    return dict(proof=pin(packet), **packet["summary"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
