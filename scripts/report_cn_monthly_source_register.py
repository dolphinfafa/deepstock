"""Link the full C1 source review to calendar and finance checks without selecting a portfolio."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.report_cn_component_grid import BASIC, ORIGINAL, POPULATION
from scripts.report_cn_control_months import (
    AREA, DEFAULT, GRID, MATRIX, PREVIOUS, PROFILE, PROOF as WINDOWS, ROOT as CONTROLS, SAFETY, counters, grid,
    load, pairing, persist, pin, profiles, require,
)
from scripts.report_cn_control_release_bases import CATEGORIES, PROOF as TIMES, ROOT as DATES
from scripts.report_cn_monthly_field_uses import exchange_symbol, fields, segment
from scripts.report_cn_monthly_overlap import EXTRA, GAPS, issue
from scripts.report_cn_control_transitions import PROOF as CHANGES, ROOT as BALANCES


ROOT = "cn-monthly-questions-20261228"
PROOF = "1f9c3ceba730cb4f8a471624d1bfaa4a982a9d687468f921d48abbca38f1ccc8"
INPUTS = [ORIGINAL, POPULATION, GRID, MATRIX, PROFILE, PREVIOUS, WINDOWS, TIMES, CHANGES]
STRUCTURAL = {"before_listing", "annual_later", "annual_same_day"}
DOCUMENTS = {"documentary", "documentary_caution"}
MARKET = {"distributors", "exercise", "historical_code", "scale", "displayed_zero", "restriction",
          "peer", "additional"}
TAGS = ("risk", "shares", "listing", "halt", "band", "dispute", "delay")


def category(code):
    require(code in STRUCTURAL | DOCUMENTS | MARKET, "Unclassified review question")
    return "structure" if code in STRUCTURAL else "documents" if code in DOCUMENTS else "market"


def indexed(rows, fields):
    distinct = {tuple(r[k] for k in fields): r for r in rows}
    require(len(distinct) == len(rows), "Repeated issuer-month")
    return distinct


def reconcile(row, marked, subsequent):
    issuer, cutoff, income, alert, support, kind, state, band, risk = row
    key = issuer, cutoff
    prior = marked.pop(key, None)
    cut = []
    for name, active in (("risk", not risk), ("shares", state == BASIC), ("band", band), ("listing", kind == 3),
                         ("halt", kind == 2), ("dispute", kind in (4, 5)), ("delay", kind == 6)):
        if active:
            cut.append("cut_"+name)
    after = subsequent.pop(key, [])
    require(set(after) <= {"later_"+name for name in TAGS} | {"off"}, "Unexpected subsequent label")
    labels = sorted(cut + after)
    require((prior is not None) == bool(labels or support or income in GAPS or alert != "none"),
            "Missing original review flags")
    if prior:
        require(prior[2:] == [income, alert, support, labels], "Mismatched dated evidence")
    return sorted(cut), after


def control_index(windows, chronology, balances):
    months = {}
    for entry, proof in zip(windows["months"], chronology["months"], strict=True):
        key = entry["issuer"], entry["cutoff"]
        require(proof["source"] == pin(entry) and key == (proof["issuer"], proof["cutoff"])
                and key not in months and entry["normal"] == proof["normal"], "Ambiguous control key")
        months[key] = (entry, proof)
    lookup = {}
    for sym, values in balances["records"].items():
        for row in values:
            if row.get("different"):
                second = row["details"]["second"]
                require(second["previous"] == second["clock"] and (sym, row["day"]) not in lookup,
                        "Changed comparative chronology")
                lookup[sym, row["day"]] = second["clock"]
    observations = windows["records"]
    require(len(months) == 85 and len(lookup) == len(observations) == 357
            and {(r["code"], r["day"]) for r in observations} == lookup.keys(), "Changed source day list")
    return months, [(r["code"], r["day"], lookup[r["code"], r["day"]]) for r in observations]


def record_day(days, issuer, cutoff, day, age, positions, kind, tag):
    require(0 <= age < 250 and positions[cutoff]-positions[day] == age, "Wrong historical window")
    row = days.setdefault(day, dict(day=day, historical=exchange_symbol(issuer, day), age=age))
    require(row["age"] == age and kind not in row, "Duplicate source on a day")
    row[kind] = tag


def combine(key, old, control, daily, dates, positions):
    issuer, cutoff = key
    days = {}
    if old:
        require(old["normal"] and (old["code"], old["cutoff"]) == key and
                fields(old["trace"], daily) == (old["checks"], old["reasons"]), "Original input trace changed")
        for link in old["trace"]:
            rec = daily[link["index"]]
            day = rec["day"]
            require(rec["issuer"] == issuer and rec["historical"] == exchange_symbol(issuer, day),
                    "Wrong historical identity")
            record_day(days, issuer, cutoff, day, link["age"], positions, "original", rec["issue"])
    if control:
        entry, proof = control
        require(entry["normal"] and entry["original"]["cutoff_issuer"] == bool(old), "Changed prior coverage")
        categories = {k: [0, 0, 0] for k in CATEGORIES}
        for i, age in entry["window"]:
            code, day, status = dates[i]
            require(issuer == code and status in categories, "Wrong control source")
            record_day(days, issuer, cutoff, day, age, positions, "secondary", status)
            for j, width in enumerate((250, 20, 1)):
                categories[status][j] += int(age < width)
        require(proof["clocks"] == categories, "Different source overlap by clock")
    reason = segment(old) if old else ("peer" if control[0]["paired"] else "additional")
    group = category(reason)
    require((group == "market") == bool(days), "Empty daily issue or conflicting structural issue")
    return dict(reason=reason, group=group, original=bool(old), paired=bool(control and control[0]["paired"]),
                later_review=bool(control), days=[days[d] for d in sorted(days)])


def flags(income, alert, support, now, later):
    return dict(incomplete=income in GAPS, candidate=bool(support), comparison=alert != "none",
                ambiguous=alert == "ambiguous", cutoff=issue(now, "cut_"), following=issue(later, "later_"),
                delay="cut_delay" in now or "later_delay" in later, halted="cut_halt" in now or "later_halt" in later,
                delisted="off" in later)


def inspect(base):
    packet = grid(base)
    entries = packet["entries"]
    matrix, _ = profiles(base, entries)
    original = load(base / AREA / "field_uses", PREVIOUS)
    known = indexed(original["records"], ("code", "cutoff"))
    windows = load(base / CONTROLS / "disputed-months", WINDOWS)
    chronology = load(base / DATES / "chronology", TIMES)
    balances = load(base / BALANCES / "matches", CHANGES)
    controls, dates = control_index(windows, chronology, balances)
    normal = matrix["cutoff/normal_quoted"]
    objections = counters(matrix, "cutoff_issuer")["with_objections"]
    calendar = load(base / EXTRA.name / "overlap", ORIGINAL)
    marked = indexed(calendar["rows"], (0, 1))
    subsequent = {tuple(r[:2]): r[2] for r in packet["subsequent"]}
    require(len(marked) == 39003 and len(subsequent) == len(packet["subsequent"]), "Changed source masks")
    _, days = pairing(base)
    positions = {d: i for i, d in enumerate(days)}
    result, totals = [], {k: Counter() for k in ("all", "outside_normal", "review", "remainder")}
    for i, entry in enumerate(entries):
        code, cutoff, income, alert, support = entry[:5]
        key = code, cutoff
        now, later = reconcile(entry, marked, subsequent)
        prior = known.pop(key, None)
        ctrl = controls.pop(key, None)
        require(bool(objections[i]) == bool(prior and prior["clock"]["cutoff_issuer"])
                and (not prior or prior["normal"] == bool(normal[i]))
                and (not ctrl or ctrl[0]["normal"] == bool(normal[i])), "Different exception population")
        included = normal[i] and (objections[i] or ctrl is not None)
        segment_name = "outside_normal" if not normal[i] else "review" if included else "remainder"
        evidence = flags(income, alert, support, now, later)
        for group in ("all", segment_name):
            totals[group]["months"] += 1
            totals[group].update(k for k, v in evidence.items() if v)
            totals[group].update(now)
            totals[group].update(later)
        if included:
            details = combine(key, prior if objections[i] else None, ctrl, original["daily"], dates, positions)
            result.append(dict(issuer=code, cutoff=cutoff, historical=exchange_symbol(code, cutoff), source=pin(entry),
                               income=income, support=support, cutoff_flags=now, retrospective=dict(comparison=alert,
                               following=later), **details))
    require(not known and not controls and not marked and not subsequent and len(result) == 625
            and len(entries) == 253720 and len(set(r[1] for r in entries)) == 108 and normal.sum() == 231696
            and sum(r["original"] for r in result) == 581 and sum(r["later_review"] for r in result) == 79
            and Counter(r["group"] for r in result) == {"structure": 383, "documents": 45, "market": 197},
            "Different historical register")
    require(all(totals["all"][tag] == sum(totals[k][tag] for k in ("outside_normal", "review", "remainder"))
                for tag in totals["all"]) and all(v["off"] == v["delisted"] for v in totals.values())
            and totals["all"]["off"] == 8, "Multiple counting of calendar labels")
    return dict(host="server", inputs=INPUTS, records=result, totals={k: dict(v) for k, v in totals.items()}, **SAFETY)


def describe(rows, *, unresolved=False):
    use = []
    for row in rows:
        selected = [d for d in row["days"] if not unresolved or d.get("secondary") == "unresolved"]
        if not unresolved or selected:
            use.append((row, selected))
    result = dict(months=len(use), issuers=len({r["issuer"] for r, _ in use}), cutoffs=len({r["cutoff"] for r, _ in use}),
                  unique_days=len({(r["issuer"], d["day"]) for r, seq in use for d in seq}),
                  single=sum(len(seq) == 1 for _, seq in use), repeated=sum(len(seq) > 1 for _, seq in use),
                  shared=sum("original" in d and "secondary" in d for _, seq in use for d in seq))
    for key, width in (("long", 250), ("short", 20), ("today", 1)):
        amounts = [sum(d["age"] < width for d in seq) for _, seq in use]
        result[key] = [sum(n > 0 for n in amounts), sum(amounts)]
    return result


def counts(data):
    rows = data["records"]
    types = sorted({r["reason"] for r in rows})
    return dict(population=data["totals"], groups={k: describe([r for r in rows if k in ("all", r["group"])])
                for k in ("all", "structure", "documents", "market")}, march=describe(rows, unresolved=True),
                reasons={k: describe([r for r in rows if r["reason"] == k]) for k in types})


def trace(data, code, cutoff):
    found = [v for v in data["records"] if v["cutoff"] == cutoff and code in (v["issuer"], v["historical"])]
    require(len(found) == 1, "Unknown or ambiguous review key")
    row = found[0]
    days = [dict(day=d["day"], age=d["age"], historical=d["historical"]) for d in row["days"]]
    # Source questions and their meanings depend on later comparisons. Separate them from the session dates.
    return dict(symbol=row["historical"], cutoff=cutoff, observed_dates=days, retrospective_review=row, **SAFETY)


def report(base=DEFAULT.parent, *, save=False, symbol=None, cutoff=None):
    if symbol is not None or cutoff is not None:
        require(not save and symbol and cutoff, "Single observation requires both keys and offline mode")
        return trace(load(base / ROOT / "register", PROOF), symbol, cutoff)
    packet = inspect(base)
    require(pin(packet) == PROOF, "Changed historical source evidence")
    if save:
        persist(base / ROOT / "register", packet)
    return dict(proof=PROOF, counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
