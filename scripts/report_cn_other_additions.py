"""Reconcile the remaining 2,027 same-period additions on every dated component without a trading use."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from scripts.audit_cn_statement_timeline import filings, persist, read_revisions, replay
from scripts.cn_comparative_titles import directory_symbol
from scripts.cn_release_stream import DIGEST, day, grouped, roles, total, warning
from scripts.report_cn_component_grid import GRID, grid
from scripts.report_cn_component_profiles import TERMS, conditions
from scripts.report_cn_dated_repairs import (
    AREA, COVERAGE, DEFAULT, DEVELOPMENT, EXTRA, REGISTER, STREAM, WHOLE, check_terms, keyed, load,
)
from scripts.report_cn_release_stream import EVIDENCE, amount, amounts, pin, reconcile, require
from scripts.report_cn_sign_files import FOLDER as EARLIER
from scripts.report_cn_turnover_suspensions import SAFETY
from scripts.report_cn_turnover_windows import AREA as WINDOWS

FOLDER = "cn-other-additions-20261227"
CHECKED = "f0561d4e28076d8348b7eb0bcbfa49c6fc50ef55894f044008de8cfa545fcdc2"
COUNTS = {"same_amount": 826, "comparative": 420, "other": 781}
REFERENCE = [REGISTER, STREAM, WHOLE, GRID, TERMS, CHECKED]
OMITTED = "same_period_addition"
PUBLIC = "https://static.cninfo.com.cn/"


def selection(base):
    source = load(base / AREA / "stream", STREAM)
    ledger = load(base / AREA / "repairs", REGISTER)
    archive = load(base / EXTRA.name / "review", WHOLE)
    require(source["source"] == archive["upstream"] == DEVELOPMENT and archive["scope"] == "development"
            and ledger["upstream"][:2] == [STREAM, WHOLE], "Different income register")
    details = keyed(ledger["records"], "code", "cutoff")
    proposed = keyed(archive["records"], "c", "cut")
    require(len(details) == 8411 and Counter(v["status"] for v in details.values()) == COVERAGE,
            "Changed repair population")
    population = grid(base)["entries"]
    mask = conditions(population)["normal_quoted"]
    control = {tuple(r[:2]): r[2:] for r in load(base / WINDOWS / "component_terms", TERMS)["records"]}
    signs = keyed(load(base / EARLIER / "controls", CHECKED)["records"], "symbol", "cutoff")
    records = {tuple(r[:2]): r[2:] for r in source["records"]}
    require(len(records) == len(source["records"]) == len(control) == 26829 and len(signs) == 224,
            "Changed exception keys")
    wanted, groups = {}, Counter()
    for pos, (c, d, group, alert, candidate, *_) in enumerate(population):
        key = c, d
        groups[group] += 1
        if group == "original_complete" and alert == "none":
            require(key not in records and key not in control, "Unexpected flagged value")
            continue
        origin, flag, ref = records.pop(key)
        financial, comparison = control.pop(key)
        require(origin == group and bool(flag) == bool(candidate) and bool(comparison) == (alert != "none"),
                "Different cutoff or alert")
        if group != OMITTED or flag:
            continue
        record, earlier = details[key], proposed[key]
        state = source["versions"][ref]
        require(state[0] == c and day(d) <= "20201130" and ref == pin(state)
                and ledger["references"][record["evidence"]] == [ref, {}]
                and financial == [record["status"], bool(earlier["warnings"]), ""]
                and earlier["category"] == record["status"] in COUNTS
                and earlier["old_gap"] and record["cautions"] == earlier["warnings"]
                and record["documentary_sum"] is None and not state[2]["1"]
                and state[2]["joined"] == earlier["trailing_sha256"] and not check_terms(
                    d, state[1]["joined"], earlier["terms"], state[2]["joined"]), "Unrelated historical values")
        open_sign = signs.get(key)
        if open_sign:
            require(comparison and comparison[1:3] == ["opposite", "open"] and comparison[4] == open_sign["pair"]
                    and open_sign["quoted_normal"] == bool(mask[pos]), "Different open sign")
        else:
            require(not comparison or comparison[1:3] != ["opposite", "open"], "Omitted comparison")
        wanted[key] = [state, earlier, comparison, open_sign, bool(mask[pos])]
    require(not records and not control and len(population) == 253720 and groups[OMITTED] == 5721
            and groups["new_period_addition"] == 351 and len(wanted) == 2027
            and Counter(v[1]["category"] for v in wanted.values()) == COUNTS, "Lost earlier month")
    return wanted


def history(base, wanted, *, rebuild=False):
    """Replay signed source cents, then retain histories only for the previously fixed keys."""
    symbols = {k[0] for k in wanted}
    entries = defaultdict(list)
    original, supplement = base / DEFAULT.name, base / EXTRA.name
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        result = replay(db, original, supplement, base / EVIDENCE.name, "development", False)
        require(result["packet_sha256"] == DEVELOPMENT, "Different original source")
        values, _ = amounts(db, original, supplement)
        if rebuild:
            require(pin(reconcile(db, values)) == STREAM, "Full dated release replay differs")
        for c, source, period, stamp, token in db.execute(
                "SELECT c,kind,p,d,token FROM stream WHERE kind IN ('1','4','5') ORDER BY c,p,d,kind,token"):
            if c in symbols:
                entries[c].append((source, period, stamp, token))
    require(entries.keys() == symbols, "Missing archived earnings")
    lookup = defaultdict(list)
    for c, rows in entries.items():
        for d, kind, period, token, origins in grouped(rows):
            lookup[c, period, kind].append([d, token, origins])
    return lookup, values


def readings(code, period, cutoff, first, extra):
    key = code, period
    if key not in first:
        require(key not in extra, "Correction with no identified first copy")
        return []
    seen, result = set(), []
    for row in (first[key], *extra.get(key, [])):
        stamp = day(row["publication"])
        if stamp >= cutoff:
            continue
        link = row["source"]
        require(row["symbol"] == code and row["period"] == period and period < stamp
                and link.startswith(PUBLIC) and link not in seen and DIGEST.fullmatch(row["document_sha256"])
                and (not result or stamp >= result[-1]["date"]), "Unrelated original or unordered revision")
        seen.add(link)
        result.append(dict(date=stamp, state=row["state"], basis=row["basis"], amount=row["amount_sha256"] or None,
                           path=link[len(PUBLIC):], source=row["document_sha256"], record=pin(row)))
    return result


def compare(copies, stamp, token):
    """Keep absent, ambiguous and imprecisely printed numbers separate."""
    def label(rows):
        if not rows:
            return "absent"
        if len(rows) > 1:
            return "tie"
        value = rows[0]["amount"]
        if value is None:
            return "unread"
        require(DIGEST.fullmatch(value), "Different public precision")
        return "same" if value == token else "different"

    actual = [v for v in copies if v["date"] == stamp]
    first = [v for v in copies if v["date"] == copies[0]["date"]]
    last = [v for v in copies if v["date"] == copies[-1]["date"]]
    later = [v for v in copies if v["date"] > stamp]
    warning = any(v["state"] in ("previous", "cancelled") for v in copies)
    return dict(first=label(first), exact=label(actual), last=label(last), after=len(later),
                first_day=first[0]["date"] if first else None, last_day=last[0]["date"] if last else None,
                any_marked=warning, any_change=any(r["amount"] and r["amount"] != token for r in copies),
                last_marked=any(r["state"] in ("previous", "cancelled") for r in last))


def active(history, expected):
    last = history[-1] if history else [None, None, []]
    require(last == expected, "Last visible term differs from its history")


def component(c, cut, before, now, anchor, index, first, extra):
    role, period, stamp, token, kinds, later, compared = now
    require(before[:2] == [role, period] and period < stamp < cut and DIGEST.fullmatch(token)
            and anchor[:5] == [role, period, stamp, token, "feed"], "Wrong period, stamp or term")
    histories = {source: [row for row in index[c, period, source] if row[0] < cut]
                 for source in ("1", "joined", "4")}
    active(histories["joined"], [stamp, token, kinds])
    active(histories["1"], before[2:5])
    active(histories["4"], [later, compared, ["4"] if later else []])
    missing = before[2] is None
    if missing:
        require(before[3:5] == [None, []] and kinds == ["5"], "Expected a newly filled position")
    else:
        require(before[2:4] == [stamp, token] and "1" in kinds, "Replaced earlier supplied amount")
    copies = readings(c, period, cut, first, extra)
    proof = compare(copies, stamp, token)
    require(anchor[5] == proof["last_day"], "Different last report day")
    events = []
    if later and later >= stamp and compared != token:
        events.append("later_comparative")
    if copies:
        if proof["last"] != "same":
            events.append("other_copy_amount")
        if proof["last_marked"]:
            events.append("title_warning")
        if proof["last_day"] != stamp:
            events.append("copy_date")
    return dict(role=role, issuer=directory_symbol(c, stamp), period=period, publication=stamp, amount=token,
                missing=missing, alerts=events, histories=histories, copies=copies, reading=proof)


def trace(key, info, index, values, first, extra):
    c, cut = key
    state, earlier, comparison, signed, normal = info
    _, raw, sums, alert = state
    before, after = raw["1"], raw["joined"]
    require(len(before) == len(after) == 3 and [v[:2] for v in before] == [v[:2] for v in after]
            and total(before, values) is None and amount(total(after, values)) == sums["joined"]
            and warning(after) == alert and bool(comparison) == bool(alert), "Different role, sum or warning")
    anchors = {r[0]: r for r in earlier["terms"]}
    parts = {a[0]: component(c, cut, a, b, anchors[a[0]], index, first, extra)
             for a, b in zip(before, after, strict=True)}
    original = earlier["warnings"]
    require(parts.keys() == roles(parts["current"]["period"]).keys()
            and sorted({v for p in parts.values() for v in p["alerts"]}) == original, "Different flags")
    missing = [k for k, p in parts.items() if p["missing"]]
    require(missing in (["annual"], ["interim"], ["annual", "interim"]), "Unexpected omissions")
    return dict(code=c, cutoff=cut, category=earlier["category"], normal=normal, terms=parts, missing=missing,
                control=pin(state), total=sums["joined"], original=pin(earlier), warnings=original,
                contrast=comparison, sign_review=signed["result"] if signed else None)


def stats(records):
    results = {}
    for kind, count in COUNTS.items():
        subset = [r for r in records if r["category"] == kind]
        require(len(subset) == count, "Changed subgroup")
        positions = [p for r in subset for p in r["terms"].values()]
        groups = {}
        for label, flag in (("added", True), ("prior", False)):
            part = [p for p in positions if p["missing"] == flag]
            views = [p["reading"] for p in part]
            groups[label] = dict(fields=len(part), first=Counter(v["first"] for v in views),
                                 exact=Counter(v["exact"] for v in views), last=Counter(v["last"] for v in views),
                                 flags=Counter(a for p in part for a in p["alerts"]),
                                 marked=sum(v["any_marked"] for v in views),
                                 changed=sum(v["any_change"] for v in views),
                                 delayed=sum(v["after"] > 0 for v in views))
        results[kind] = dict(months=count, normal=sum(r["normal"] for r in subset),
                             issuers=len({r["code"] for r in subset}), groups=groups,
                             missing=Counter("+".join(r["missing"]) for r in subset),
                             by_warning=Counter("+".join(r["warnings"]) or "none" for r in subset),
                             contrast=Counter(r["contrast"][1] if r["contrast"] else "none" for r in subset),
                             sign_review=Counter(r["sign_review"] for r in subset if r["sign_review"]))
    return results


def inspect(base, *, rebuild=False, progress=False):
    wanted = selection(base)
    if progress:
        print("months", len(wanted), flush=True)
    first = filings(evidence=base / EVIDENCE.name)
    extra = read_revisions(first, evidence=base / EVIDENCE.name)
    require(len(first) == 739 and len(extra) == 185, "Different first and revision inventory")
    if progress:
        print("originals", len(first), flush=True)
    index, values = history(base, wanted, rebuild=rebuild)
    if progress:
        print("amounts", len(values), flush=True)
    records = [trace(k, v, index, values, first, extra) for k, v in sorted(wanted.items())]
    required = {(r["code"], p["period"], p["publication"], p["amount"])
                for r in records for p in r["terms"].values()}
    days = {k[:3] for k in required}
    require(len(required) == len(days) == 1326 and sum(len(r["missing"]) for r in records) == 2050,
            "Changed date or multiple active values")
    summary = dict(records=len(records), terms=len(required), issuers=len({r["code"] for r in records}),
                   normal=sum(r["normal"] for r in records), cohorts=stats(records))
    return dict(sources=REFERENCE, records=records, summary=summary, **SAFETY)


def report(base, *, save=False, progress=False, rebuild=False):
    result = inspect(base, rebuild=rebuild, progress=progress)
    if save:
        persist(base / FOLDER / "history", result)
    return dict(proof=pin(result), **result["summary"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--rebuild", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
