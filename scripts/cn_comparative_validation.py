"""Dated comparisons against already-frozen signed document fields. Never choose a report by its amount."""
from __future__ import annotations

from collections import Counter, defaultdict

from scripts.cn_comparative_fields import LEVELS, USABLE, clean
from scripts.cn_comparative_titles import directory_symbol, group_state
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_advanced_evidence import pin, require
from scripts.report_cn_advanced_periods import relative


ROLES = ("interim", "annual", "current", "comparison")
CHOICES = ("exact", "first", "latest")
TITLE_TYPES = {"unmarked", "cancelled", "revised", "qualified"}


def amount_check(observed, expected):
    return "missing" if not observed else ("same" if observed == expected else "different")


def before_status(paper, check, prior):
    require(DIGEST.fullmatch(prior), "Unknown original interim")
    observed = paper["combined"]["before"]
    if not check:
        require(not observed, "Before column missing from source review")
        return "not_seen"
    state = check["state"]
    if state == "shared":
        require(check["common"] > 0 and observed and paper["native"]["before"] == observed
                and paper["combined"]["before_locations"] and paper["combined"]["compared"],
                "Unconfirmed common before position")
        return amount_check(observed, prior)
    require(state in {"competing", "incomplete", "one_reader", "different_positions", "not_unique"},
            "Unknown before-column check")
    return "unconfirmed"


def assessment(paper, level, comparison, expected):
    field = "compared" if comparison else "current"
    view = paper["native" if level == "native" else "combined"]
    status = amount_check(view[field], expected)
    if not clean(paper, level):
        if not paper["complete"]:
            return "incomplete"
        if paper["label"] != "unmarked":
            return paper["label"]
        if paper["publisher"] not in USABLE:
            return "identity"
        warnings = paper["warnings"] or (paper["native_warnings"] if level == "native" else [])
        if warnings:
            return warnings[0]
        if level in ("scope", "signed") and paper[level + "_blocked"]:
            return "scope" if paper["scope_blocked"] else "signed_position"
        require(not view["current"] or view["conflicting"], "Unclassified field veto")
        return "missing_amount" if not view["current"] else "competing_values"
    if comparison and status == "missing":
        return "missing_comparison"
    require(status != "missing" and (not comparison or view["pair_locations"]), "Detached comparative")
    return status


def evaluate(paths, role, expected, prior, papers, checks):
    if len(paths) != 1:
        return dict(paths=paths, status=["tie" if paths else "missing"] * len(LEVELS), before="unavailable")
    path, = paths
    paper = papers[path]
    pair = role == "comparison"
    before = before_status(paper, checks.get(path), prior) if pair else "unused"
    field = "compared" if pair else "current"
    labels = [assessment(paper, level, pair, expected) for level in LEVELS]
    require(set(i for i, v in enumerate(labels) if v == "same" and i >= 2)
            <= {i for i in (2, 3) if labels[i - 1] == "same"}, "Later control erased a veto")
    return dict(paths=paths, status=labels, before=before,
                raw=[amount_check(paper[k][field], expected) for k in ("native", "combined")])


def dated(symbol, cut, role, detail, prior, papers, checks):
    period, stamp, token, state, paths = detail
    require(role in ROLES and day(period) < day(stamp) < day(cut) <= "20201130" and DIGEST.fullmatch(token)
            and len(paths) == len(set(paths)), "Unknown period, day, role or amount")
    timeline, by_day = [], defaultdict(list)
    for path in paths:
        row = papers[path]
        published = day(row["stamp"])
        require(period < published < cut and published == path[10:20].replace("-", "")
                and row["code"] == directory_symbol(symbol, published) and row["period"] == period
                and row["label"] in TITLE_TYPES, "Later publication or different historical issuer")
        timeline.append([published, path, row["label"]])
        by_day[published].append(path)
    require(relative(timeline, stamp, cut)[0] == state, "Different publication history")
    order = [stamp, min(by_day, default=None), max(by_day, default=None)]
    selected = {}
    for choice, published in zip(CHOICES, order, strict=True):
        selected[choice] = evaluate(by_day.get(published, []), role, token, prior, papers, checks)
    return dict(state=state, period=period, stamp=stamp, paths=paths, **selected)


def repeat_status(observed, papers, matches, cut):
    """A later diagnostic must never disqualify an earlier filing on its original date."""
    selected = observed["comparison"]["exact"]["paths"]
    flags = set()
    if len(selected) != 1:
        return []
    path, = selected
    visible = observed["annual"]["paths"]
    for entry in matches.get(path, ()):
        if entry["kind"] != "compared":
            continue
        annual = entry["annual"]
        anchor, target = papers[annual], papers[path]
        require(anchor["code"] == target["code"] and anchor["period"] == observed["annual"]["period"]
                and (annual in visible) == (anchor["stamp"] < cut), "Unverified repeat or source visibility")
        if annual not in visible:
            continue
        relation = ("prior" if anchor["stamp"] < target["stamp"] else
                    "same" if anchor["stamp"] == target["stamp"] else "later")
        require(relation == entry["order"], "Changed order of public documents")
        flags.add(relation)
        if entry["zero"]:
            flags.add("zero_" + relation)
        if relation == "prior" and not entry["zero"]:
            flags.update("verified_" + level for level in entry["levels"])
    return sorted(flags)


def supported(entries, index, order):
    """Only the four exact, same-release positions can supply complete approval."""
    chosen = [entries[k]["exact"] for k in ROLES]
    current, comparison = chosen[-2:]
    if order != "same":
        return "different_day"
    if any(v["status"][index] != "same" for v in chosen):
        return "unsupported"
    require(len(comparison["paths"]) == 1 and current["paths"] == comparison["paths"],
            "No common original for both current roles")
    return {"unconfirmed": "before_uncertain", "different": "before_differs", "not_seen": "without_before",
            "same": "with_before"}[comparison["before"]]


def month(case, papers, before, matches):
    symbol, cut, pair, group, terms = case
    require(set(terms) == set(ROLES) and group == group_state(terms), "Missing role or changed version group")
    current, comparison = terms["current"], terms["comparison"]
    prior, then, old = terms["interim"][:3]
    date, changed = comparison[1:3]
    require(roles(current[0]) == {k: terms[k][0] for k in ("current", "annual", "interim")}
            and comparison[0] == current[0] and comparison[4] == current[4] and old != changed and then <= date
            and pin([symbol, prior, then, old, date, changed]) == pair, "Changed pair or interim period")
    order = "same" if date == current[1] else ("before" if date < current[1] else "after")
    entries = {k: dated(symbol, cut, k, terms[k], old, papers, before) for k in ROLES}
    if order == "same":
        require(all(entries["current"][v]["paths"] == entries["comparison"][v]["paths"] for v in CHOICES),
                "Same-day current and comparative have different choices")
    return dict(symbol=symbol, cutoff=cut, pair=pair, group=group, order=order, source=pin(case), history=pin(terms),
                reorganization=symbol == "601360.SH", roles=entries,
                joint=[supported(entries, i, order) for i in range(len(LEVELS))],
                repeated=repeat_status(entries, papers, matches, cut))


POSITIVE = {"with_before", "without_before"}


def coverage(row, level):
    """The baseline, single-history subset and additional annual-copy sensitivities are separate counts."""
    index = LEVELS.index(level)
    status = row["joint"][index]
    matched = status in POSITIVE
    sole = matched and row["group"] == "all_sole"
    no_reorg = sole and not row["reorganization"]
    prior = row["repeated"]
    return dict(exact=matched, with_before=status == "with_before", without_before=status == "without_before",
                sole=sole, sole_before=sole and status == "with_before", excluding_transition=no_reorg,
                no_verified_repeat=no_reorg and "verified_" + level not in prior,
                no_repeat=no_reorg and "prior" not in prior)


def pairs(rows, flags):
    """A pair can have a changed annual, current, document history or physical decision while the pair key stays fixed."""
    groups = defaultdict(list)
    states = defaultdict(set)
    for row, values in zip(rows, flags, strict=True):
        groups[row["pair"]].append(values)
        states[row["pair"]].add(row["history"])
    any_true, all_true = Counter(), Counter()
    for observations in groups.values():
        for key in observations[0]:
            any_true[key] += any(v[key] for v in observations)
            all_true[key] += all(v[key] for v in observations)
    return dict(pairs=len(groups), mixed_history=sum(len(v) > 1 for v in states.values()),
                any_month=any_true, all_months=all_true,
                mixed_approval={k: any_true[k] - all_true[k] for k in any_true})


def level_stats(rows, level, *, details=False):
    index = LEVELS.index(level)
    flags = [coverage(r, level) for r in rows]
    totals = Counter()
    for group in flags:
        totals.update(group)
    result = dict(months=len(rows), support=totals, reasons=Counter(r["joint"][index] for r in rows),
                  **pairs(rows, flags))
    roles_checked = {}
    for role in ROLES:
        groups = [r["roles"][role] for r in rows]
        by_date = {k: Counter(r[k]["status"][index] for r in groups) for k in CHOICES}
        support = {k: v["same"] for k, v in by_date.items()}
        exact = [r["exact"] for r in groups if r["exact"]["status"][index] == "same"]
        docs = {r["paths"][0] for r in exact}
        roles_checked[role] = dict(available=support, documents=len(docs),
                                   **(dict(status=by_date) if details else {}))
        require(all(sum(v.values()) == len(rows) for v in by_date.values())
                and len(exact) >= totals["exact"], "Inconsistent role coverage")
    result["roles"] = roles_checked
    require(totals["exact"] == totals["with_before"] + totals["without_before"]
            and totals["no_repeat"] <= totals["no_verified_repeat"] <= totals["excluding_transition"]
            <= totals["sole"] <= totals["exact"] <= len(rows), "Inconsistent nested counts")
    return result


def summary(rows, *, details=False):
    counts = {level: level_stats(rows, level, details=details) for level in LEVELS}
    require(all(counts["combined"]["support"][k] >= counts["scope"]["support"][k]
                >= counts["signed"]["support"][k] for k in ("exact", "sole", "with_before", "sole_before")),
            "An additional veto increased coverage")
    return dict(months=len(rows), issuers=len({r["symbol"] for r in rows}), pairs=len({r["pair"] for r in rows}),
                groups=Counter(r["group"] for r in rows), order=Counter(r["order"] for r in rows),
                prior=Counter(r["roles"]["comparison"]["exact"]["before"] for r in rows),
                repeats=Counter(t for r in rows for t in r["repeated"]), levels=counts)


def dated_cases(cases, papers, before, matches):
    """Complete the whole population before bringing in an arithmetic sign classification."""
    require(before.keys() <= papers.keys() and matches.keys() <= papers.keys(), "Unverified supplemental record")
    rows = [month(case, papers, before, matches) for case in cases]
    require(len(rows) == len({(r["symbol"], r["cutoff"]) for r in rows}) == 17432
            and len({r["pair"] for r in rows}) == 4831 and len({r["symbol"] for r in rows}) == 1260
            and sum(r["reorganization"] for r in rows) == 11
            and Counter(r["group"] for r in rows) == {"all_sole": 14031, "versions": 2999,
                                                        "no_exact": 223, "absent": 179}
            and Counter(r["order"] for r in rows) == {"same": 17360, "before": 42, "after": 30},
            "Different original or dated histories")
    used = {p for rec in rows for v in rec["roles"].values() for p in v["paths"]}
    require(used == papers.keys(), "Missed document in the full replay")
    return rows


def overlay(rows, controls):
    """Join only the signed arithmetic control, after completing the exact-day source decisions."""
    cases = {(r["issuer"], r["cutoff"]): r for r in controls if r["state"] == "different"}
    require(len(cases) == sum(r["state"] == "different" for r in controls) == len(rows),
            "Different comparative population")
    tags = []
    for row in rows:
        raw = cases.pop((row["symbol"], row["cutoff"]))
        require(raw["pair"] == row["pair"] and raw["order"] == row["order"]
                and raw["result"] in {"same_sign", "opposite"}, "Changed arithmetic or period bridge")
        tags.append(dict(result=raw["result"], version=raw["version"], origin=raw["origin"],
                         prior=raw["previous"], annual=raw["annual"], current=raw["current"],
                         cutoff_update=raw["on_cutoff"], source=pin(raw)))
    require(not cases, "Unused original controls")
    return tags
