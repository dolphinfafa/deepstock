"""Link the 74 dated listing spells to original 20 and 250-session windows. Coverage only."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_listing_directory import FOLDER
from scripts.cn_prior_sample import open_register
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_listing_clock import CALENDAR
from scripts.report_cn_turnover_windows import (
    ABSENT, AREA, BASIC, DAILY_PIN, DEFAULT, FLAGS, HALT, LABELS, POSITIVE, QUOTE_CONFLICT, REGISTER, ZERO,
    calendar, pin, require,
)

PUBLIC = "16b9db42a1bc9762702abe97c0c82b8eb179817b03257e2f5ff799c313fe9df3"
SCENARIOS = ("daily_issuer", "cutoff_issuer", "earlier_notes", "press")
SAFETY = dict(input_changes=0, strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


def clock(day, cutoff, published, note, media):
    """A historical confirmation can support a later cutoff only after its own date."""
    require(day <= cutoff and (note is None or note < day), "Invalid observation or earlier note")
    prior = published < day
    return dict(daily_issuer=prior, cutoff_issuer=published < cutoff,
                earlier_notes=prior or note is not None, press=prior or note is not None or bool(media))


def intervals(days, axis, states, review, supplement):
    """Match the complete absence grid before using any availability scenario."""
    observed = {(int(t), int(j)) for t, j in zip(*np.where(states == ABSENT), strict=True)}
    index = {r[0]: i for i, r in enumerate(axis)}
    exceptions = {(r["day"], r["symbol"]): r for r in supplement["exceptions"]}
    coverage = review["coverage"]
    require(len(exceptions) == 12 and supplement["calendar"] == CALENDAR and not supplement["exact_public_delivery"]
            and len(coverage["intervals"]) == len(review["dates"]) == 74, "Changed publication review")
    out, disputed = {}, set()
    for n, (r, terms) in enumerate(zip(coverage["intervals"], review["dates"], strict=True)):
        seq, code, effective, end, outcome, total = r[:6]
        begin, stop = bisect_left(days, effective), bisect_left(days, end)
        require(seq == n and (terms["stop"] is None) == (outcome == "coverage_limit")
                and terms["published"] <= terms["strict"] < end and stop - begin == total > 0
                and days[begin] == r[9] and days[stop - 1] == r[10], "Different historical boundaries")
        j = index[code]
        for t in range(begin, stop):
            key, day = (t, j), days[t]
            require(key in observed and key not in out and effective <= day < end, "Missing or repeated absence")
            special = exceptions.get((day, code))
            strict = terms["strict"]
            require((special is not None) == (day <= strict), "Inconsistent publication test")
            if special:
                require(special["strict"] == strict and special["effective"] == effective and
                        special["original"] == terms["published"], "Different issuer decision")
                disputed.add((day, code))
            out[key] = (n, strict, special["issuer_note"] if special else None,
                        special["prior_media"] if special else [])
    require(out.keys() == observed and len(out) == 28915 and disputed == exceptions.keys(),
            "Unmatched absence or publication exception")
    return out


def classify(values, supported):
    """No zero or price is inserted. Classify only completeness and the presence of positive rates."""
    n = sum(v == ABSENT for v in values)
    require(0 < n and 0 <= supported <= n and
            all(v in (ABSENT, HALT, POSITIVE, ZERO) for v in values), "Unexpected overlapping status")
    if supported < n:
        return "missing"
    return "positive" if POSITIVE in values else "no_positive"


def window(r, days, axis, states, flags, clocks, cuts):
    width, day, code, status, counts, issues = r
    end, j = bisect_left(days, day), axis[code]
    require(width in (20, 250) and end in cuts and days[end] == day and states[end, j] == status,
            "Wrong monthly anchor")
    lo = end + 1 - width
    values = states[lo:end + 1, j].tolist()
    positions = [i + lo for i, v in enumerate(values) if v == ABSENT]
    require(len(values) == width and len(positions) == counts["listing_gap"] and
            sum(counts.values()) == width, "Different original slot counts")
    seen = Counter()
    spells = set()
    unsupported = defaultdict(list)
    for t in positions:
        n, strict, note, press = clocks[t, j]
        spells.add(n)
        supported = clock(days[t], day, strict, note, press)
        for k, ok in supported.items():
            if ok:
                seen[k] += 1
            else:
                unsupported[k].append(days[t])
    outcomes = {k: classify(values, seen[k]) for k in SCENARIOS}
    dates = flags[lo:end + 1, j]
    evidence = {k: int(np.count_nonzero(dates & bit)) for k, bit in FLAGS.items()}
    require({k: v for k, v in evidence.items() if v} == issues and
            dict(Counter(LABELS[v] for v in values)) == counts, "Changed daily issue history")
    key = dict(width=width, day=day, code=code, status=status, quoted=status in (POSITIVE, ZERO, BASIC, QUOTE_CONFLICT),
               spells=sorted(spells), slots=len(positions), supported={k: seen[k] for k in SCENARIOS},
               pending={k: unsupported[k] for k in SCENARIOS}, outcome=outcomes,
               issues=issues, zero_quotes=values.count(ZERO), halted=values.count(HALT))
    return key, [(t, j) for t in positions]


def profile(rows):
    slots = sum(r["slots"] for r in rows)
    summaries = {}
    for name in SCENARIOS:
        tallies = Counter(r["outcome"][name] for r in rows)
        pending = [r for r in rows if r["pending"][name]]
        supported = sum(r["supported"][name] for r in rows)
        uses = [(r["code"], d) for r in pending for d in r["pending"][name]]
        require(len(rows) == sum(tallies.values()) and len(pending) == tallies["missing"] and
                supported + len(uses) == slots, "Inconsistent affected-day counts")
        summaries[name] = dict(supported_slots=supported, open_slots=len(uses), distinct_open=len(set(uses)),
                               missing=tallies["missing"], positive=tallies["positive"],
                               no_positive=tallies["no_positive"])
    flags = Counter(k for r in rows for k, n in r["issues"].items() if n > 0)
    return dict(windows=len(rows), slots=slots, cutoffs=len({r["day"] for r in rows}),
                issuers=len({r["code"] for r in rows}), at_cutoff=sum(r["status"] == ABSENT for r in rows),
                multiple_spells=sum(len(r["spells"]) > 1 for r in rows), original_flags=dict(flags),
                quoted_zero=sum(r["zero_quotes"] > 0 for r in rows), **summaries)


def denominators(rows):
    """Never count a newly supported all-zero long history as a usable denominator."""
    indexed = {(r["day"], r["code"]): r for r in rows if r["width"] == 250}
    short = {(r["day"], r["code"]): r for r in rows if r["width"] == 20}
    require(len(short) + len(indexed) == len(rows) and short.keys() <= indexed.keys(), "Different window identities")
    return {k: dict(long_without_positive=sum(r["outcome"][k] == "no_positive" for r in indexed.values()),
                    short_positive=sum(r["outcome"][k] == "positive" for r in short.values()),
                    short_zero_long_positive=sum(r["outcome"][k] == "no_positive" and
                                                 indexed[key]["outcome"][k] == "positive" for key, r in short.items()),
                    short_zero_long_unknown=sum(r["outcome"][k] == "no_positive" and
                                                indexed[key]["outcome"][k] == "missing" for key, r in short.items()))
            for k in SCENARIOS}


def assessment(earlier, width, affected, groups):
    before = earlier["groups"][str(width)]
    counts = {}
    for name, group in groups.items():
        rows = [r for r in affected if group is None or r["quoted"] is group]
        original = before[name]["windows"]
        require(before[name]["sources"]["listing_gap"] == len(rows), "Missing original listing history")
        unresolved = original["incomplete"] - len(rows)
        require(unresolved >= 0, "More windows than original failures")
        stats = profile(rows)
        stats.update(other_missing=unresolved, original_incomplete=original["incomplete"],
                     original_no_positive=original["zero_only"])
        for k in SCENARIOS:
            stat = stats[k]
            stat["remaining_incomplete"] = unresolved + stat["missing"]
            stat["total_no_positive"] = original["zero_only"] + stat["no_positive"]
        counts[name] = stats
    return counts


def report(base, *, save=False):
    days, axis, states, flags, packet = masks(base)
    root = base / FOLDER / "review"
    review, public = open_register(root, CALENDAR), open_register(root, PUBLIC)
    clocks = intervals(days, axis, states, review, public)
    cutoff, _, _ = calendar(days, axis, states)
    cuts = set(cutoff.tolist())
    j = {r[0]: n for n, r in enumerate(axis)}
    values = []
    used = {20: Counter(), 250: Counter()}
    for record in packet["records"]:
        if record[4].get("listing_gap"):
            row, positions = window(record, days, j, states, flags, clocks, cuts)
            values.append(row)
            used[row["width"]].update(positions)
    groups = {"mature": None, "mature_quoted": True, "mature_unquoted": False}
    details = {}
    for width in used:
        events = [r for r in values if r["width"] == width]
        summary = assessment(packet, width, events, groups)
        require(len(events) == (758 if width == 20 else 1241) and
                sum(used[width].values()) == summary["mature"]["slots"], "Wrong exception population")
        details[str(width)] = dict(groups=summary, distinct=len(used[width]),
                                   distinct_spells=len({clocks[k][0] for k in used[width]}),
                                   repeated=sum(n > 1 for n in used[width].values()),
                                   max_reuse=max(used[width].values()))
    require(used[20].keys() <= used[250].keys() and details["250"]["groups"]["mature"]["slots"] == 193719,
            "Inconsistent history coverage")
    impact = dict(windows=details, denominators=denominators(values))
    result = dict(source=REGISTER, daily=DAILY_PIN, dates=CALENDAR, press=PUBLIC,
                  records=values, impact=impact, **SAFETY)
    if save:
        require(persist(base / AREA / "listing", result) == pin(result), "Changed listing-window check")
    return dict(proof=pin(result), **impact, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save), sort_keys=True))
