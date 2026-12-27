"""Joint coverage for the C1 development inputs, without prices, values, ranks or return calculations."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from scripts.audit_cn_statement_timeline import persist
from scripts.report_cn_activity_review import CHECKS, CLASSES, MODES, evaluate
from scripts.report_cn_component_grid import GRID, POPULATION, grid
from scripts.report_cn_component_terms import SOURCES, load
from scripts.report_cn_turnover_suspensions import SAFETY
from scripts.report_cn_turnover_windows import AREA, BASIC, DEFAULT, HALT, ABSENT, ZERO, pin, require

ACTIVITY = "4346951f7ee049a2d3f2ae47fcc567a206a965a7f134f4061f29f9ce004ae54f"
TERMS = "2589c40fb2502ea60cbd6c57dcd1f889a7f7e5ac2375a78cadfd094fe14c93c4"
INCOME = ("absent", "still_incomplete", "new_gap", "new_period_addition",
          "same_period_addition", "advanced_period", "original_complete")


def categories(rows, items):
    """Calculate prior and later availability independently. A documentary check never fills an input."""
    n = len(rows)
    aids = {(r[0], r[1]): r[2:] for r in items}
    require(len(aids) == len(items), "Repeated financial evidence")
    groups = {
        k: np.zeros(n, dtype=bool) for k in (
            "original_gap", "still_missing", "annual", "documentary", "caution", "new_gap", "advance",
            "addition", "candidate", "all_terms", "other_addition", "earlier_objection",
            "alternative", "ambiguous", "interim_opposite", "linked", "linked_open", "four_roles", "four_open",
            "four_conditional", "changed_sign", "changed_linked", "changed_four", "changed_four_open",
            "changed_linked_open", "changed_explicit", "changed_conditional",
        )
    }
    for i, (code, day, history, alert, support, *_) in enumerate(rows):
        repair, entry = aids.pop((code, day), [[], []])
        require(history in INCOME and (history == "original_complete") == (not repair)
                and (alert == "none") == (not entry), "Original keys or comparison status lost")
        groups["original_gap"][i] = history in ("absent", "still_incomplete", "same_period_addition", "new_period_addition")
        groups["still_missing"][i] = history in ("absent", "still_incomplete", "new_gap")
        groups["new_gap"][i] = history == "new_gap"
        groups["advance"][i] = history == "advanced_period"
        groups["addition"][i] = history in ("same_period_addition", "new_period_addition")
        groups["candidate"][i] = bool(support)
        groups["all_terms"][i] = support in ("strong", "label")
        groups["other_addition"][i] = groups["addition"][i] and not support
        if repair:
            treatment, caution, source = repair
            require(bool(source) == bool(groups["still_missing"][i]), "Different residual gaps")
            groups["annual"][i] = source == "no_prior_annual"
            groups["documentary"][i] = bool(source) and source != "no_prior_annual"
            groups["caution"][i] = treatment == "prior_caution"
            groups["earlier_objection"][i] = caution
        if entry:
            group, result, state, before, _ = entry
            changed = result == "opposite"
            linked, four = group == "opposite", group == "different"
            groups["alternative"][i] = group != "ambiguous"
            groups["ambiguous"][i] = group == "ambiguous"
            groups["interim_opposite"][i] = linked
            groups["linked"][i] = linked and state == "linked"
            groups["linked_open"][i] = linked and state == "open"
            groups["four_roles"][i] = four and state != "open"
            groups["four_open"][i] = four and state == "open"
            groups["four_conditional"][i] = state == "new_conditional"
            groups["changed_sign"][i] = changed
            groups["changed_linked"][i] = changed and linked
            groups["changed_four"][i] = changed and four
            groups["changed_linked_open"][i] = changed and linked and state == "open"
            groups["changed_four_open"][i] = changed and four and state == "open"
            groups["changed_explicit"][i] = changed and before
            groups["changed_conditional"][i] = changed and state == "new_conditional"
    require(not aids, "Financial evidence outside the registered grid")
    return groups


def verify_categories(groups):
    expected = dict(original_gap=6275, still_missing=240, annual=143, documentary=97, caution=17, new_gap=37,
                    advance=2099, addition=6072, candidate=3694, all_terms=2961, other_addition=2378,
                    alternative=18925, ambiguous=143, interim_opposite=1493, linked=853, linked_open=640,
                    four_roles=9427, four_open=8005, four_conditional=121, changed_sign=504, changed_linked=195,
                    changed_four=309, changed_linked_open=97, changed_four_open=127, changed_explicit=46,
                    changed_conditional=8)
    require(all(int(groups[k].sum()) == n for k, n in expected.items()), "Incorrect income denominator")
    for total, subsets in (("still_missing", ["annual", "documentary"]),
                            ("alternative", ["linked", "linked_open", "four_roles", "four_open"]),
                            ("changed_sign", ["changed_linked", "changed_four"]),
                            ("addition", ["candidate", "other_addition"])):
        require(np.array_equal(sum(groups[k] for k in subsets), groups[total]), "Incorrect income partition")
    require(np.array_equal(groups["original_gap"] & ~groups["still_missing"], groups["addition"])
            and np.array_equal(~groups["original_gap"] & groups["still_missing"], groups["new_gap"])
            and not np.any(groups["candidate"] & (groups["alternative"] | groups["ambiguous"])),
            "Wrong original versus joined histories")


def conditions(rows):
    cols = np.array([r[5:] for r in rows], dtype=np.uint8)
    require(cols.shape == (len(rows), 4), "Incomplete cutoff records")
    kind, state, band, risk = cols.T
    require(np.all((1 <= kind) & (kind <= 6)) and np.all(risk <= 2) and np.all(band <= 1)
            and np.array_equal(kind == 2, state == HALT) and np.array_equal(kind == 3, state == ABSENT),
            "Invalid cutoff classification")
    quoted, normal = (kind != 2) & (kind != 3), risk == 1
    return dict(all=np.ones(len(rows), dtype=bool), quoted=quoted, unquoted=~quoted,
                normal=normal, unknown=risk == 0, warning=risk == 2, normal_quoted=normal & quoted,
                normal_unquoted=normal & ~quoted, warning_quoted=(risk == 2) & quoted,
                unknown_quoted=(risk == 0) & quoted, conflict=(kind == 4) | (kind == 5),
                delayed=kind == 6, cutoff_band=band > 0, cutoff_basic=state == BASIC,
                cutoff_zero=state == ZERO, cutoff_listing=kind == 3, cutoff_halt=kind == 2)


def compute(base):
    env = grid(base)
    terms = load(base / AREA / "component_terms", TERMS)
    require(terms["grid"] == GRID and terms["sources"] == SOURCES, "Different dated term sources")
    packet, (days, axis, cuts, groups, parts, flags) = evaluate(base)
    require(pin(packet) == ACTIVITY, "Different activity or timing comparison")
    mature = groups["mature"]
    dates = [days[i] for i in cuts]
    ordered = [[axis[j][0], dates[i]] for i, j in zip(*np.where(mature), strict=True)]
    require(pin(ordered) == POPULATION and ordered == [r[:2] for r in env["entries"]], "Maturity grids differ")
    income = categories(env["entries"], terms["records"])
    verify_categories(income)
    market = conditions(env["entries"])
    require(np.array_equal(market["quoted"], groups["mature_quoted"][mature]), "Quote statuses disagree")
    data, tags = {}, {}
    for width in (20, 250):
        for mode in MODES:
            data[width, mode] = {key: parts[width][mode][key][mature] for key in CLASSES}
        tags[width] = {key: flags[width][key][mature] for key in CHECKS}
    return dates, ordered, market, income, data, tags


def audit(data, flags, groups, selection):
    """Membership by source. The union here measures records requiring further checks only."""
    relevant = data["with_positive"]
    history = data["prelisting"] | data["invalid"] | data["suspension"]
    issues = flags["rate"] | flags["identity"] | flags["quoted_zero"]
    flagged = relevant & issues
    caution = flagged | (relevant & flags["capital"])
    length = history | data["no_positive"]
    current, prior = groups["still_missing"], groups["original_gap"]
    source = dict(**data, **flags, incomplete=history, complete_checked=flagged, complete_broad=caution,
                  current_gap=current, prior_gap=prior, both_missing=history & current,
                  either_missing=history | current, history_prior=history & prior, either_prior=history | prior,
                  denominator_or_gap=length | current, denominator_or_prior=length | prior,
                  with_objections=length | caution | current, joint_caution=caution & current,
                  changed_sign=groups["changed_sign"], open_comparison=groups["four_open"],
                  candidate=groups["candidate"])
    counts = {k: int(np.count_nonzero(v & selection)) for k, v in source.items()}
    n = int(np.count_nonzero(selection))
    require(sum(counts[k] for k in CLASSES) == n and
            counts["either_missing"] + counts["both_missing"] == counts["incomplete"] + counts["current_gap"] and
            counts["either_prior"] + counts["history_prior"] == counts["prior_gap"] + counts["incomplete"],
            "History or earnings double count")
    return dict(rows=n, **counts)


def describe(days, ordered, market, income, data, tags):
    slices = dict(market)
    for key, bits in income.items():
        slices[key] = bits
        for title in ("quoted", "normal_quoted"):
            slices[key + "/" + title] = bits & market[title]
    stats = {str(width): {mode: {k: audit(data[width, mode], tags[width], income, v)
                                 for k, v in slices.items()} for mode in MODES} for width in (20, 250)}
    current = stats["250"]["cutoff_issuer"]
    require(current["all"]["rows"] == 253720 and current["quoted"]["rows"] == 239754 and
            current["unknown"]["rows"] == 8 and current["normal"]["rows"] == 243652 and
            current["unknown_quoted"]["rows"] == 5, "Changed historical status groups")
    for w in (20, 250):
        for mode in MODES:
            group = stats[str(w)][mode]
            for k, val in group["all"].items():
                require(group["quoted"][k] + group["unquoted"][k] == val ==
                        group["normal"][k] + group["warning"][k] + group["unknown"][k],
                        "Unbalanced market states")
    month = np.array([int(r[1]) for r in ordered])
    monthly = {}
    for day in days:
        selection = month == int(day)
        monthly[day] = {}
        for k in ("all", "quoted", "normal_quoted"):
            monthly[day][k] = {mode: audit(data[250, mode], tags[250], income, selection & market[k])
                               for mode in MODES}
    for mode in MODES:
        for k in ("all", "quoted", "normal_quoted"):
            for field, n in stats["250"][mode][k].items():
                require(sum(p[k][mode][field] for p in monthly.values()) == n, "Date totals do not match")
    return stats, monthly


def trace(ordered, market, income, data, tags):
    """A compact ordered matrix with a digest and a fixed field list. Exclude all later columns."""
    collection = {**{"cutoff/" + k: v for k, v in market.items()},
                  **{"earnings/" + k: v for k, v in income.items()}}
    for w in (20, 250):
        for mode in MODES:
            for tag, v in data[w, mode].items():
                collection[f"{w}/{mode}/{tag}"] = v
        for tag, v in tags[w].items():
            collection[f"{w}/observations/{tag}"] = v
    fields = list(collection)
    values = np.column_stack(list(collection.values()))
    require(values.shape == (len(ordered), len(fields)) and values.dtype == np.bool_
            and not any("later_" in f for f in fields), "Wrong observation matrix")
    packed = np.packbits(values, axis=1, bitorder="little")
    require(np.array_equal(np.unpackbits(packed, axis=1, count=len(fields), bitorder="little"), values),
            "Changed evidence ordering")
    return dict(fields=fields, content_sha256=sha256(packed.tobytes()).hexdigest(),
                entries=[v.tobytes().hex() for v in packed])


def inspect(base):
    days, ordered, market, income, data, tags = compute(base)
    stats, monthly = describe(days, ordered, market, income, data, tags)
    return dict(grid=GRID, population=POPULATION, terms=TERMS, activity=ACTIVITY, profiles=stats, months=monthly,
                evidence=trace(ordered, market, income, data, tags), **SAFETY)


def report(base, *, save=False):
    packet = inspect(base)
    if save:
        require(persist(base / AREA / "component_profiles", packet) == pin(packet), "Changed component table")
    main = packet["profiles"]["250"]
    return dict(proof=pin(packet), evidence=packet["evidence"]["content_sha256"],
                all={k: v["all"] for k, v in main.items()}, quoted=main["cutoff_issuer"]["quoted"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
