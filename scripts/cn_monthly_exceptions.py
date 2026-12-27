"""Index the original unresolved input evidence by issuer and cutoff, without any trading eligibility decision."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_release_stream import day

from scripts.cn_monthly_exception_sources import (
    AREA, CUTOFF, EVIDENCE, FOLLOWING, REPAIRS, SCOPE, calendar, filings, load, pin, require,
)
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_comparative_replay import CONTROL
from scripts.report_cn_preceding_comparison import EARLIER, STRICT

OVERLAP = "0cb55ce6d1946f6111cf8d09dc00e3c9d6f60112c8425e4b898078fba3d1e6fa"
MARKET = {"risk", "shares", "listing", "band", "dispute"}
LATE = {"halt", "delay"}
FLAGS = ("earnings_gap", "comparison", "window_gap", "denominator_zero", "reported_rate", "cutoff_status")


def markers(group, warning, cutoff, short, long):
    require(set(cutoff) <= MARKET | LATE and len(set(cutoff)) == len(cutoff)
            and warning in {"none", "difference", "ambiguous"}, "Wrong dated source flags")
    require(not short or not short["missing"] or (long and long["missing"]), "Unnested missing date")
    require(not long or not long["zero"] or (short and short["zero"]), "Different zero histories")
    require(not any(r and r["missing"] and r["zero"] for r in (short, long)), "Missing history classified as zero")
    require(not any(r and r["unmeasured"] for r in (short, long)), "Unexpected unmeasured rate")
    tests = (group in calendar.GAPS, warning != "none", bool(long and long["missing"]),
             bool(long and long["zero"]), any(r and r["rate"] for r in (short, long)), bool(MARKET & set(cutoff)))
    return [name for name, flag in zip(FLAGS, tests, strict=True) if flag]


def impact(records):
    labels = [set(r[-1]) for r in records]
    n = Counter(len(v) for v in labels)
    hits, distinct, combinations_seen = Counter(), Counter(), Counter()
    for marks in labels:
        if marks:
            hits.update(marks)
            combinations_seen["+".join(sorted(marks))] += 1
        if len(marks) == 1:
            distinct.update(marks)
    total = sum(num for k, num in n.items() if k)
    repeats = sum(num for k, num in n.items() if k > 1)
    require(total == sum(combinations_seen.values()) and sum(distinct.values()) == total - repeats
            and sum(hits.values()) == sum(k * v for k, v in n.items()), "Overlapping counts disagree")
    return dict(months=len(records), union=total, several=repeats, represented=hits, alone=distinct,
                reasons=combinations_seen, maximum=max(n, default=0))


def following_observations(review, controls):
    """Join sparse controls only after freezing the cutoff columns."""
    counters = Counter()
    for code, cut, *_, tags in review:
        future = controls.pop((code, cut), [])
        require(set(future) <= MARKET | LATE | {"off"} and len(future) == len(set(future)), "Unknown later state")
        trouble = bool(set(future) & MARKET)
        if not future:
            continue
        counters.update(future)
        counters["following"] += 1
        if trouble:
            counters["issue"] += 1
            counters["cutoff_overlap"] += int("cutoff_status" in tags)
            counters["any_overlap"] += int(bool(tags))
    require(not controls, "Later observations outside the original panel")
    return counters


def read(base):
    fixed = load(base / SCOPE / "sources", EVIDENCE)
    require(pin(fixed["records"]) == CUTOFF and pin(fixed["following"]) == FOLLOWING, "Incorrect observation sets")
    stream = load(base / AREA / "stream", filings.REGISTER)
    corrections = load(base / AREA / "repairs", REPAIRS)
    return fixed, stream, corrections


def contributions(group, proposed, repair, advance):
    """Keep the source addition, dated documentary evidence and confirmation at both periods distinct."""
    if group == "original_complete":
        require(repair is None and advance is None and not proposed, "Unexpected supplementary observation")
        return []
    require(repair and repair["history"] == group, "Different dated repair")
    result = ["exceptions"]
    if repair["documentary_sum"]:
        result.append("documented")
        if repair["strong_columns"]:
            result.append("strong")
    if proposed:
        require(group == calendar.CANDIDATE, "Wrong proposal")
        result.append("proposed_same_period")
    if advance is not None:
        require(group == advance["history"] and group in ("advanced_period", "new_period_addition", "new_gap"),
                "Incompatible advancing period")
        result.append("advance")
        if advance["unmarked"][0]:
            result.append("old_clear")
        if advance["unmarked"][1]:
            result.append("new_clear")
        if all(advance["unmarked"]):
            result.append("both_clear")
            if advance["difference"] == "opposite":
                result.append("opposite_clear")
    else:
        require(group not in ("advanced_period", "new_period_addition", "new_gap"), "Missing fiscal comparison")
    return result


def label_comparison(record, ref, warning):
    if warning == "none":
        require(record is None, "Unexpected later comparison")
        return []
    require(record and ref and record["version"] == ref and
            (record["state"] == "ambiguous") == (warning == "ambiguous") == (record["result"] == "unresolved"),
            "Unmatched later comparison")
    groups = ["comparison_" + record["state"], "sensitivity_" + record["result"]]
    if record["result"] == "opposite":
        groups.append("crossed_" + record["state"])
    return groups


def combine(base, pairs):
    fixed, stream, corrections = read(base)
    sensitivity = load(base / AREA / "comparative-control", CONTROL)
    comparisons = {(r["issuer"], r["cutoff"]): r for r in sensitivity["records"]}
    require(len(comparisons) == len(sensitivity["records"]) == 19068, "Repeated interim control")
    indexed = {(r["issuer"], r["cutoff"]): r for r in pairs}
    changed = {(r["code"], r["cutoff"]): r for r in corrections["records"]}
    require(len(changed) == len(corrections["records"]) == 8411 and len(indexed) == len(pairs) == 2487,
            "Duplicate fiscal review")
    observed, counts = [], Counter()
    by_cohort, category, maturities = {}, {}, Counter()
    for code, cut, group, warning, proposed, ref, pointer, tags, short, long in fixed["records"]:
        key = (code, cut)
        repair, advanced = changed.pop(key, None), indexed.pop(key, None)
        if repair:
            require(repair["evidence"] == pointer and corrections["references"][pointer][0] == ref,
                    "Mismatched documentary receipts")
        if ref:
            issuer, _, signed, _ = stream["versions"][ref]
            require(code == issuer and (advanced is None or (advanced["version"] == ref and advanced["signed"] == signed)),
                    "Original fiscal evidence changed")
        cohorts = contributions(group, proposed, repair, advanced)
        cohorts.extend(label_comparison(comparisons.pop(key, None), ref, warning))
        marks = markers(group, warning, tags, short, long)
        record = [code, cut, group, cohorts, marks]
        if long and long["missing"]:
            maturities.update(long["missing"])
            counts["short_missing"] += int(bool(short and short["missing"]))
        if short and short["zero"]:
            counts["short_zero"] += 1
            if not long or (not long["missing"] and not long["zero"]):
                counts["short_zero_long_positive"] += 1
        if any(r and r["alias"] for r in (short, long)):
            counts["alias"] += 1
        counts.update("cut_" + v for v in tags)
        for kind in cohorts:
            by_cohort.setdefault(kind, []).append(record)
        category.setdefault(group, []).append(record)
        observed.append(record)
    require(not indexed and not changed and not comparisons and len(observed) == 253720, "Missing source date")
    require(len({(r[0], r[1]) for r in observed}) == len(observed)
            and len({(r[0], r[1]) for r in fixed["following"]}) == len(fixed["following"]),
            "Duplicate development key")
    overall = impact(observed)
    require(overall["represented"] == dict(zip(FLAGS, [240, 19068, 1543, 252, 145, 757], strict=True))
            and counts["short_missing"] == 760 and counts["short_zero"] == 8295
            and counts["short_zero_long_positive"] == 8020 and len(by_cohort["documented"]) == 3058
            and len(by_cohort["crossed_different"]) == 309 and len(by_cohort["crossed_opposite"]) == 195
            and len(by_cohort["new_clear"]) == 1080 and len(by_cohort["proposed_same_period"]) == 3694,
            "Different denominators or flags")
    cohort = {k: impact(v) for k, v in sorted(by_cohort.items())}
    histories = {k: impact(v) for k, v in sorted(category.items())}
    later = following_observations(observed, {(c, d): labels for c, d, labels in fixed["following"]})
    require(later["issue"] == 973 and later["cutoff_overlap"] == 720, "Different subsequent evidence")
    return dict(summary=overall, horizons=counts, missing=maturities, cohorts=cohort, classifications=histories,
                dated=pin(observed), later=later, cutoff=CUTOFF, following=FOLLOWING, controls=pin(pairs),
                aggregate=EVIDENCE, sensitivity=CONTROL, fiscal=STRICT, **LOCKS)



def histories(version, code, cutoff):
    if version is None:
        return None
    owner, before, signed, _ = version
    require(owner == code, "Changed statement issuer")
    result = {}
    for key, cells in before.items():
        data = {}
        for name, period, publication, _, types, stamp, _ in cells:
            require(name not in data and (not publication or period < publication < cutoff)
                    and (not stamp or period < stamp < cutoff), "Non-historical or duplicated disclosure")
            data[name] = dict(period=period, published=publication, sources=types, comparison=stamp)
        result[key] = dict(complete=signed[key] is not None, terms=data)
    return result


def lookup(base, symbol, cutoff, *, following=False):
    require(symbol and cutoff and day(cutoff) <= "20201130", "Select one development month-end")
    fixed, stream, repairs = read(base)
    matched = [row for row in fixed["records"] if row[1] == cutoff
               and symbol in (row[0], exchange_symbol(row[0], cutoff))]
    require(len(matched) == 1, "No unique development observation")
    code, cut, group, warning, proposed, ref, pointer, tags, short, long = matched[0]
    observations = [r for r in repairs["records"] if (r["code"], r["cutoff"]) == (code, cut)]
    require(len(observations) == int(bool(pointer)) and (not pointer or observations[0]["evidence"] == pointer),
            "Wrong exception pointer")
    repair = observations[0] if pointer else None
    advance = None
    if group in ("advanced_period", "new_period_addition", "new_gap"):
        case = load(base / EARLIER / "strict", STRICT)
        targets = [r for r in case["records"]["paired"] if (r["issuer"], r["cutoff"]) == (code, cut)]
        require(len(targets) == 1 and targets[0]["version"] == ref, "Unmatched fiscal history")
        advance = targets[0]
    alternative = None
    if warning != "none":
        alerts = load(base / AREA / "comparative-control", CONTROL)
        items = [r for r in alerts["records"] if (r["issuer"], r["cutoff"]) == (code, cut)]
        require(len(items) == 1, "Unmatched comparative")
        alternative = items[0]
    cohorts = contributions(group, proposed, repair, advance) + label_comparison(alternative, ref, warning)
    status = dict(issuer=code, exchange_code=exchange_symbol(code, cut), cutoff=cut, history=group,
                  warning=warning, at_cutoff=tags, windows={"20": short, "250": long},
                  exceptions=markers(group, warning, tags, short, long), evidence=cohorts,
                  availability=histories(stream["versions"].get(ref), code, cutoff),
                  repair_status=repair["status"] if repair else None,
                  cautions=repair["cautions"] if repair else [],
                  fiscal_check=advance["unmarked"] if advance else None)
    require((ref is not None) == (status["availability"] is not None), "Missing version details")
    if following:
        later = [v for c, d, v in fixed["following"] if (c, d) == (code, cut)]
        require(len(later) <= 1, "Repeated later observation")
        status["following_five_sessions_only"] = later[0] if later else []
    return status


def report(base, *, save=False, symbol=None, cutoff=None, following=False):
    require((symbol is None) == (cutoff is None) and (not following or symbol), "Use both symbol and cutoff")
    records = load(base / EARLIER / "strict", STRICT)["records"]["paired"]
    packet = combine(base, records)
    key = pin(packet)
    require(key == OVERLAP, "Different monthly overlaps")
    if save:
        require(persist(base / SCOPE / "overlap", packet) == key, "Different monthly summary")
    if symbol is not None:
        return dict(proof=key, **lookup(base, symbol, cutoff, following=following), **LOCKS)
    return dict(proof=key, **packet)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--following", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
