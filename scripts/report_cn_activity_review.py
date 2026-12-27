"""Reconcile all mature C1 monthly histories by observation clock. No strategy or imputed inputs."""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from scripts.audit_cn_statement_timeline import persist
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_turnover_suspensions import FOLDER, PUBLIC, SAFETY, open_register
from scripts.report_cn_turnover_windows import (
    AREA, DEFAULT, REGISTER, calendar, history, pin, require,
)

REMAINING = "31b8e22aa31b4a7aedbba97451411b15083eb0c79d2334d8f9ca79253534f10a"
SOURCE = "96a2a4762e0de9c73cc1f8776b6b986890af5f6169729c434f3879fd4b2c1aff"
MODES = ("original", "daily_issuer", "cutoff_issuer")
PROFILES = ("mature", "mature_quoted", "mature_unquoted")
CHECKS = ("rate", "identity", "quoted_zero", "capital", "withheld")
CLASSES = ("prelisting", "invalid", "suspension", "no_positive", "with_positive")


def flags_for(counts, checked):
    require(not np.any(checked["unmeasured"]), "Unmeasured rates")
    return dict(rate=checked["rate"] > 0, identity=(checked["bar_under_master"] + checked["basic_under_master"]) > 0,
                quoted_zero=counts["quoted_zero"] > 0, capital=(checked["float"] + checked["total"]) > 0,
                withheld=checked["withheld"] > 0)


def restore(days, axis, cuts, rows, width, counts, population):
    """Record coverage masks separately. No underlying state or price changes."""
    end = {days[t]: i for i, t in enumerate(cuts)}
    issuer = {v[0]: j for j, v in enumerate(axis)}
    observed = np.zeros_like(population)
    additions = {mode: observed.copy() for mode in MODES}
    for r in rows:
        if r["width"] != width:
            continue
        cell = (end[r["day"]], issuer[r["code"]])
        require(population[cell] and not observed[cell] and counts["listing_gap"][cell] == r["slots"] > 0,
                "Unmatched or duplicate historical row")
        observed[cell] = True
        for mode in MODES[1:]:
            full = not r["pending"][mode]
            predicted = "missing" if not full else (
                "positive" if counts["quoted_positive"][cell] > 0 else "no_positive")
            require(r["outcome"][mode] == predicted and
                    r["supported"][mode] + len(r["pending"][mode]) == r["slots"], "Wrong clock state")
            additions[mode][cell] = full
    require(np.array_equal(observed, population & (counts["listing_gap"] > 0))
            and not np.any(additions["daily_issuer"] & ~additions["cutoff_issuer"]), "Wrong suspension evidence")
    return additions


def classify(counts, earlier, supported, population):
    pre, bad, gap = (counts[k] > 0 for k in ("outside", "invalid_basic", "listing_gap"))
    complete = earlier["complete"]
    require(not np.any(population & (earlier["separate_failures"] | (complete != ~(pre | bad | gap))))
            and not np.any(supported & ~(population & gap)) and
            not np.any(population & (pre.astype(int) + bad + gap > 1)), "Overlapping or unexplained missing histories")
    present = complete | supported
    positive = counts["quoted_positive"] > 0
    parts = [pre, bad, gap & ~supported, present & ~positive, present & positive]
    require(np.all(sum(parts)[population] == 1), "Missing or duplicate history class")
    return {k: v & population for k, v in zip(CLASSES, parts, strict=True)}


def joint(parts, flags, group):
    """Encode a full cross-tab. A withheld open does not automatically disqualify daily turnover."""
    tag = np.zeros_like(group, dtype=np.uint16)
    for n, k in enumerate(CLASSES):
        tag[parts[k]] |= (n + 1) << len(CHECKS)
    for bit, k in enumerate(CHECKS):
        tag[flags[k]] |= 1 << bit
    scoped = tag[group]
    require(np.all(scoped >= 1 << len(CHECKS)), "Unknown window")
    codes, counts = np.unique(scoped, return_counts=True)
    cross = {}
    for code, num in zip(codes.tolist(), counts.tolist(), strict=True):
        label = [CLASSES[(code >> len(CHECKS)) - 1]] + [k for n, k in enumerate(CHECKS) if code & (1 << n)]
        cross["+".join(label)] = num
    require(sum(cross.values()) == int(group.sum()), "Incomplete cross-tab")
    return cross, sha256(scoped.astype("<u2").tobytes()).hexdigest()


def overlap(parts, flags, group):
    selected = group & parts["with_positive"]
    objections = flags["rate"] | flags["identity"] | flags["quoted_zero"]
    total_flags = {k: int((v & group).sum()) for k, v in flags.items()}
    positive_flags = {k: int((v & selected).sum()) for k, v in flags.items()}
    classes = {k: int((v & group).sum()) for k, v in parts.items()}
    unresolved = int((selected & objections).sum())
    return dict(classes=classes, flags=total_flags, positive_flags=positive_flags, union=unresolved,
                positive_other=classes["with_positive"] - unresolved,
                also_cap=int((selected & (objections | flags["capital"])).sum()),
                any_five=int((selected & (objections | flags["capital"] | flags["withheld"])).sum()))


def one_width(days, axis, states, flags, cuts, width, groups, evidence):
    counts, checked, earlier = history(states, flags, cuts, width)
    population = groups["mature"]
    marks = flags_for(counts, checked)
    added = restore(days, axis, cuts, evidence["records"], width, counts, population)
    partitions, tables, summary = {}, {}, {}
    for mode in MODES:
        p = partitions[mode] = classify(counts, earlier, added[mode], population)
        tables[mode], summary[mode] = {}, {}
        for group in PROFILES:
            data, grid = joint(p, marks, groups[group])
            result = overlap(p, marks, groups[group])
            prior = evidence["impact"]["windows"][str(width)]["groups"][group]
            missing = sum(result["classes"][k] for k in CLASSES[:3])
            require(missing == (prior["original_incomplete"] if mode == "original" else prior[mode]["remaining_incomplete"])
                    and result["classes"]["no_positive"] == (prior["original_no_positive"] if mode == "original"
                                                              else prior[mode]["total_no_positive"]),
                    "Invalid earlier comparison")
            tables[mode][group] = dict(matrix=data, grid=grid)
            summary[mode][group] = result
    return partitions, marks, tables, summary


def clock_trace(suspensions, published):
    known = {(r["day"], r["symbol"]): r for r in published["exceptions"]}
    use = defaultdict(list)
    for r in suspensions:
        for d in r["pending"]["daily_issuer"]:
            key = d, r["code"]
            require(key in known and d <= known[key]["strict"] < r["day"] and not r["pending"]["cutoff_issuer"],
                    "Missing dated source")
            use[key].append([r["day"], r["width"], r["quoted"]])
    details, summary = [], []
    for key, events in sorted(use.items()):
        term = known[key]
        require(term["effective"] <= key[0] and len(events) == len({(d, w) for d, w, _ in events}),
                "Wrong pending dates")
        details.append(dict(source=term, events=events))
        summary.append(dict(day=key[0], code=key[1], strict=term["strict"], original=term["original"],
                            small=sum(v[1] == 20 for v in events), long=sum(v[1] == 250 for v in events),
                            quoted=sum(v[2] for v in events)))
    return details, summary


def compare_lengths(short, long, marks, groups):
    population = groups["mature"]
    profiles = {}
    for mode in MODES:
        a, b = short[mode], long[mode]
        short_complete = a["no_positive"] | a["with_positive"]
        long_complete = b["no_positive"] | b["with_positive"]
        require(not np.any((long_complete & ~short_complete) | (a["with_positive"] & b["no_positive"])),
                "Impossible nested window")
        for flag in CHECKS:
            require(not np.any(population & marks[20][flag] & ~marks[250][flag]), "Flag lost in longer window")
        profiles[mode] = {}
        for label in PROFILES:
            group = groups[label]
            joined = {x + "/" + y: int((group & s & t).sum()) for x, s in a.items() for y, t in b.items()}
            require(sum(joined.values()) == int(group.sum()), "Missing paired histories")
            profiles[mode][label] = {k: v for k, v in joined.items() if v}
    return profiles


def evaluate(base):
    days, axis, states, flags, _ = masks(base)
    cuts, _, groups = calendar(days, axis, states)
    root = base / AREA
    earlier = load(root / "remaining", REMAINING)
    suspensions = load(root / "listing", SOURCE)
    require(earlier["sources"][0] == suspensions["source"] == REGISTER and suspensions["press"] == PUBLIC,
            "Different original histories")
    traces, dates = clock_trace(suspensions["records"], open_register(base / FOLDER / "review", PUBLIC))
    parts, marks, tables, details = {}, {}, {}, {}
    for w in (20, 250):
        result = one_width(days, axis, states, flags, cuts, w, groups, suspensions)
        parts[w], marks[w], tables[str(w)], details[str(w)] = result
        require(details[str(w)]["original"]["mature"]["flags"]["rate"] == earlier["summary"]["rates"][str(w)]["windows"],
                "Different daily rate exposure")
    pairs = compare_lengths(parts[20], parts[250], marks, groups)
    packet = dict(sources=[REGISTER, REMAINING, SOURCE, PUBLIC], traces=traces, tables=tables, pairs=pairs,
                  details=details, dates=dates, **SAFETY)
    return packet, (days, axis, cuts, groups, parts, marks)


def report(base, *, save=False):
    packet, _ = evaluate(base)
    if save:
        require(persist(base / AREA / "activity_review", packet) == pin(packet), "Different history partition")
    return dict(proof=pin(packet), dates=packet["dates"],
                totals={mode: packet["details"]["250"][mode]["mature"] for mode in MODES}, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
