"""Summarize evidence for development cutoffs, separating the as-of view from retrospective review."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import shutil

import numpy as np

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.cn_development_sources import (
    ADDED, ADVANCES, DATED, EVIDENCE, MISSING, MISSING_INCOME, SOURCES, all_sources, classification, keyed,
)
from scripts.cn_release_stream import day
from scripts.report_cn_component_grid import grid
from scripts.report_cn_component_profiles import (
    ACTIVITY, AREA, GRID, MODES, POPULATION, TERMS, categories, conditions, verify_categories,
)
from scripts.report_cn_dated_repairs import load, pin, require
from scripts.report_cn_development_income import DEFAULT, RESERVE, TARGET, verify
from scripts.report_cn_turnover_suspensions import SAFETY, persist

INCOME = "4c097cea80b8613eff5e1fa24615667df048c4663e9a59762d9beb611a5cd996"
PROFILE = "58f2097a5fc914ac8c5a0d993a448d08f84f4f3fcb6ae7437b92ed1fedeee866"
MATRIX = "04445de68b90872a4f949c563e2c162a4b3569a720b0bcd0fd114d77b6873ed3"
INPUTS = [INCOME, GRID, POPULATION, TERMS, PROFILE, MATRIX, ACTIVITY, *SOURCES]
SLICES = ("all", "quoted", "normal_quoted")
LONG = ("prelisting", "invalid", "suspension", "no_positive", "with_positive")
RESULT = "10fc60047e8bf884c5ecb9825752afe4945cbd956e264a37826b0c967672d44d"


def unpack(tab, size):
    fields = tab["fields"]
    require(len(tab["entries"]) == size and len(fields) == len(set(fields)) > 0
            and not any("later_" in k for k in fields), "Unexpected packed rows or later-column contamination")
    width = (len(fields)+7)//8
    raw = bytes.fromhex("".join(tab["entries"]))
    require(all(len(s) == 2*width for s in tab["entries"]) and len(raw) == size*width
            and sha256(raw).hexdigest() == tab["content_sha256"], "Broken coverage matrix")
    data = np.unpackbits(np.frombuffer(raw, dtype=np.uint8).reshape(size, width), axis=1, bitorder="little")
    require(not data[:, len(fields):].any(), "Nonzero padding in coverage packet")
    return {k: col.astype(bool) for k, col in zip(fields, data[:, :len(fields)].T, strict=True)}


def profiles(base, entries):
    source = load(base / AREA / "component_profiles", PROFILE)
    require([source[x] for x in ("grid", "population", "terms", "activity")] == [GRID, POPULATION, TERMS, ACTIVITY]
            and source["evidence"]["content_sha256"] == MATRIX, "Wrong coverage inputs")
    matrix = unpack(source["evidence"], len(entries))
    labels = load(base / AREA / "component_terms", TERMS)
    earnings = categories(entries, labels["records"])
    verify_categories(earnings)
    for prefix, items in (("earnings/", earnings), ("cutoff/", conditions(entries))):
        require(all(np.array_equal(matrix[prefix+k], mask) for k, mask in items.items()),
                "Status or income category mismatch")
    return matrix, source["months"]


def counters(matrix, mode):
    def pick(k):
        return matrix["250/" + mode + "/" + k]

    require(np.all(sum(pick(k) for k in LONG) == 1), "Long activity outcomes must be disjoint")
    missing = pick("prelisting") | pick("invalid") | pick("suspension")
    denominator = missing | pick("no_positive")
    flags = ["rate", "identity", "quoted_zero", "capital"]
    objection = pick("with_positive") & np.logical_or.reduce([matrix["250/observations/" + k] for k in flags])
    original, combined = matrix["earnings/original_gap"], matrix["earnings/still_missing"]
    no_annual = matrix["earnings/annual"]
    cautioned = matrix["earnings/caution"]
    return dict(incomplete=missing, prelisting=pick("prelisting"), invalid=pick("invalid"),
                suspension=pick("suspension"), no_positive=pick("no_positive"), complete_broad=objection,
                either_prior=original | missing, either_missing=combined | missing,
                with_objections=combined | denominator | objection, either_annual=no_annual | missing,
                annual_or_denominator=no_annual | denominator, annual_or_questions=no_annual | denominator | objection,
                annual_or_cautions=no_annual | cautioned | denominator | objection)


def monthly(entries, matrix, prior):
    dates = np.array([r[1] for r in entries])
    clocks = {mode: counters(matrix, mode) for mode in MODES}
    groups = {name: matrix["cutoff/"+name] for name in SLICES}
    results, totals = {}, {}
    question = (matrix["cutoff/conflict"] | matrix["cutoff/cutoff_listing"] | matrix["cutoff/cutoff_band"]
                | matrix["cutoff/unknown"] | matrix["cutoff/cutoff_basic"])
    require(int(question.sum()) == 757 and len(prior) == 108 and set(prior) == set(dates),
            "Different mature cutoff exceptions")
    first = (matrix["earnings/still_missing"] & matrix["earnings/documentary"])
    prior_to_listing = clocks["cutoff_issuer"]["prelisting"]
    require(not np.any(first & prior_to_listing), "Unexpected overlap of dated calculations and short windows")
    for cut in sorted(prior):
        focus = dates == cut
        result = {}
        for name, eligible in groups.items():
            mask = eligible & focus
            separate = {k: int(np.count_nonzero(mask & matrix["earnings/" + k])) for k in
                        ("original_gap", "still_missing", "annual", "documentary", "caution", "alternative", "ambiguous")}
            result[name] = dict(months=int(mask.sum()), cutoff_issues=int((mask & question).sum()), **separate)
            require(separate["annual"]+separate["documentary"] == separate["still_missing"], "Missing fiscal class")
            group = totals.setdefault(name, {"dates": Counter(), "income": Counter(), "clocks": {}})
            group["income"].update(result[name])
            for mode, items in clocks.items():
                values = {k: int(np.count_nonzero(mask & v)) for k, v in items.items()}
                prev = prior[cut][name][mode]
                require(prev["rows"] == int(mask.sum()) and
                        all(prev[k] == v for k, v in values.items() if k in prev), "Different monthly count")
                result[name][mode] = values
                group["clocks"].setdefault(mode, Counter()).update(values)
            group["dates"].update(k for k, v in result[name]["cutoff_issuer"].items() if v)
            group["dates"].update(k for k, v in separate.items() if v)
        results[cut] = result
    return results, totals


def layers(rows, group, cross, receipt, matrix):
    """Data support across the fixed groups. None of these counts qualifies an issuer for a portfolio."""
    summary = {name: dict(history=Counter(), additions=Counter(), advances=Counter(), missing=Counter(),
                          by_evidence=Counter(), notices=Counter()) for name in SLICES}
    dates = {}
    review = []
    records, states = receipt["records"], receipt["states"]
    for i, (row, (code, cut, idx)) in enumerate(zip(rows, records, strict=True)):
        require(row[:2] == [code, cut], "Different order between fiscal evidence and grid")
        normal = bool(matrix["cutoff/normal_quoted"][i])
        digest, state = states[idx]
        level, tag, flags = classification(row, digest, state, *cross, normal)
        history = row[2]
        if tag:
            review.append([i, history, tag, level, flags])
        bucket = dates.setdefault(cut, Counter())
        if history in ADDED:
            bucket["additions"] += 1
            bucket["supported"] += level in EVIDENCE
        if history in MISSING_INCOME:
            bucket["annual_unavailable" if level == "annual_unavailable" else "documentary_only"] += 1
        for name in SLICES:
            if not matrix["cutoff/"+name][i]:
                continue
            result = summary[name]
            result["history"][history] += 1
            result["by_evidence"][level] += 1
            result["notices"].update(flags)
            if history in ADDED:
                result["additions"][level] += 1
            if history in ADVANCES:
                result["advances"][level] += 1
            if history in MISSING_INCOME:
                result["missing"][level] += 1
    require(not cross[0] and not any(cross[2].values()) and len(review) == 8411 and len(dates) == 108,
            "Unaccounted financial review")
    for name, result in summary.items():
        support = result["additions"]
        result["count"] = sum(support.values())
        result["broad"] = sum(n for level, n in support.items() if level in EVIDENCE)
        result["gap"] = result["count"] - result["broad"]
        require(sum(result["history"].values()) == sum(result["by_evidence"].values())
                == group[name]["income"]["months"] and sum(result["missing"].values())
                == group[name]["income"]["still_missing"], "Different source or user population")
    all_data = summary["all"]
    require(sum(all_data["advances"].values()) == 2487 and sum(all_data["missing"].values()) == 240
            and all_data["count"] == sum(d["additions"] for d in dates.values()) == 6072
            and all_data["broad"] == sum(d["supported"] for d in dates.values())
            and all_data["notices"]["revised"] == 38 and all_data["notices"]["both_clear"] == 760,
            "Changed advance or revision count")
    return summary, dates, review


def build(base, *, rebuild=False, progress=False):
    require(shutil.disk_usage(base).free > RESERVE, "Insufficient space for evidence")
    cross = all_sources(base, rebuild=rebuild)
    if progress:
        print("verified original financial references", flush=True)
    rows = grid(base)["entries"]
    matrix, prior = profiles(base, rows)
    months, clocks = monthly(rows, matrix, prior)
    if progress:
        print("verified activity, cutoff status and 108 monthly counts", flush=True)
    source = load(base / TARGET / "income", INCOME)
    verify(source)
    evidence, dates, review = layers(rows, clocks, cross, source, matrix)
    for cut, entry in months.items():
        entry["sources"] = dates[cut]
        require(entry["all"]["annual"] == dates[cut]["annual_unavailable"]
                and entry["all"]["documentary"] == dates[cut]["documentary_only"], "Wrong month split")
    return dict(inputs=INPUTS, activity=clocks, financial=evidence, months=months, retrospective=review,
                entries=len(source["records"]), **SAFETY)


def visible(state, cutoff):
    """Display only dated source facts. Do not use the review metadata for a historical observation."""
    result = {}
    for group in ("1", "joined"):
        terms = {}
        for role, p, d, token, feeds, other, _ in state[1][group]:
            require((d is None or p < d < cutoff) and (other is None or p < other < cutoff)
                    and role not in terms, "Publication outside the historical view")
            terms[role] = dict(period=p, publication=d, feeds=feeds, comparative_date=other,
                               amount_present=token not in ("?", None, "-"), conflicting=token == "?")
        result[group] = dict(roles=terms, computable=state[2][group] is not None)
    return result


def documents(record, cutoff):
    """The subsequent classification and alternative dates never enter this lookup."""
    result = {}
    for role, t in record["terms"].items():
        require(t["period"] < t["published"] < cutoff and t["citations"]
                and all(t["published"] <= x["issued"] < cutoff for x in t["citations"]),
                "Late publication in documentary evidence")
        result[role] = dict(period=t["period"], issuer=t["code"], date=t["published"],
                            documents=[[x["path"], x["issued"]] for x in t["citations"]])
    return result


def lookup(base, symbol, cutoff):
    require(symbol and cutoff and "20111230" <= day(cutoff) <= "20201130", "Select a development symbol and cutoff")
    source = load(base / TARGET / "income", INCOME)
    matches = [(c, idx) for c, d, idx in source["records"] if d == cutoff and symbol in (c, exchange_symbol(c, d))]
    require(len(matches) == 1, "No unique original observation")
    (code, position), = matches
    sig, state = source["states"][position]
    require(state[0] == code and pin(state) == sig, "Wrong source state")
    terms = visible(state, cutoff)
    separate = {}
    if not terms["joined"]["computable"]:
        table = load(base / MISSING / "documentary_dates", DATED)
        row = keyed(table["originals"], "code", "cutoff")[code, cutoff]
        separate = documents(row, cutoff)
    return dict(code=code, historical=exchange_symbol(code, cutoff), cutoff=cutoff, provider=terms,
                separate_documentary_roles=separate, **SAFETY)


def report(base=DEFAULT.parent, *, save=False, rebuild=False, progress=False, symbol=None, cutoff=None):
    if symbol is not None:
        require(not any((save, rebuild, progress)), "Read the retained evidence without writes")
        return lookup(base, symbol, cutoff)
    if cutoff is not None:
        require(not any((save, rebuild, progress)), "Read the monthly summary without writes")
        packet = load(base / TARGET / "review", RESULT)
        require(day(cutoff) in packet["months"], "No such development cutoff")
        return dict(cutoff=cutoff, retrospective=packet["months"][cutoff], **SAFETY)
    packet = build(base, rebuild=rebuild, progress=progress)
    require(pin(packet) == RESULT, "Different development evidence")
    if save:
        persist(base / TARGET / "review", packet)
    fields = {name: {k: packet["financial"][name][k] for k in ("count", "broad", "gap", "missing")} for name in SLICES}
    return dict(proof=pin(packet), rows=packet["entries"], dates=len(packet["months"]), categories=fields,
                quoted=packet["activity"]["normal_quoted"]["clocks"]["cutoff_issuer"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--rebuild", action="store_true")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
