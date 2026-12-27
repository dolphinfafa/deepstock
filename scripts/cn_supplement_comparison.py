"""Compare each independently frozen supplement against exactly the original month and column definitions."""
from __future__ import annotations

from collections import Counter

from scripts import cn_comparative_repetition as repeats
from scripts.capture_cn_comparative_documents import DATES, ROOT
from scripts.capture_cn_comparative_supplement import EXTRA
from scripts.cn_comparative_fields import amounts, cells, clean
from scripts.cn_comparative_gaps import ADDITIONS, CANDIDATES, CONDITIONAL, PROPOSED, REGISTER
from scripts.cn_comparative_reports import SPELLINGS, supplement
from scripts.cn_comparative_titles import chronology
from scripts.cn_comparative_validation import ROLES, coverage, level_stats, month
from scripts.cn_prior_sample import open_register
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import pin, require
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_prior_readings import expanded


def append_grid(paper, shared, grid):
    """Create a separate view of one supplemental location without changing a retained position or its cautions."""
    page = grid["address"][0]
    pair = grid["pair"]
    baseline = paper["combined"]
    require(grid["status"] == "clear" and grid["result"] == "additional" and len(pair) == 2
            and all(DIGEST.fullmatch(t) for t in pair) and baseline == amounts(shared)
            and baseline["current"] in (None, pair[0]) and baseline["compared"] is None
            and baseline["before"] is None and not baseline["conflicting"] and 0 < page <= paper["pages"]
            and paper["label"] == "unmarked" and paper["publisher"] == "direct" and paper["complete"]
            and paper["period"].endswith("0930") and not paper["scope_blocked"] and not paper["signed_blocked"]
            and not (set(paper["warnings"]) | set(paper["native_warnings"])) - {"no_shared_column"},
            "Ineligible or competing September position")
    candidates = [*shared, ["september", page, "consolidated", *pair, None]]
    new = amounts(candidates)
    require([new["current"], new["compared"]] == pair and not new["conflicting"] and not new["before"]
            and new["pair_locations"] == [candidates[-1][:3]], "A signed position changed roles")
    checked = dict(paper, combined=new, warnings=[], locations=[x[:3] for x in candidates])
    require(clean(checked, "signed") and clean(checked, "native") == clean(paper, "native"),
            "Invalid grid or changed native decision")
    return checked, candidates


def conditional(base):
    original = load(base / ROOT / "dates", DATES)
    missing = load(base / ROOT / "missing", REGISTER)
    active, terms, papers, _, _ = supplement(base)
    updated = chronology(active, terms, papers, SPELLINGS | PROPOSED)
    require(pin(updated) == CONDITIONAL and pin(missing["proposed"]) == CANDIDATES
            and original["titles"] | missing["proposed"] == updated["titles"]
            and not original["titles"].keys() & ADDITIONS.keys(), "Different conditional title population")
    changed, targets = [], []
    for prior, possible in zip(original["records"], updated["records"], strict=True):
        if prior == possible:
            continue
        symbol, cutoff = prior[:2]
        require(prior[:3] == possible[:3] and prior[3] == "absent" and possible[3] in ("all_sole", "no_exact"),
                "Changed date, pair or historical spelling")
        changed.append([symbol, cutoff, prior[3], possible[3]])
        for role in ROLES:
            a, b = prior[4][role], possible[4][role]
            if a == b:
                continue
            require(a[:3] == b[:3] and a[3:] == ["absent", []] and b[3] == "sole"
                    and len(b[4]) == 1 and b[4][0] in ADDITIONS, "Non-target history changed")
            targets.append((symbol, cutoff, role, b[4][0]))
    claimed = [(r["symbol"], r["cutoff"], r["role"], r["conditional"][0])
               for r in missing["records"] if r["conditional"]]
    require(changed == missing["affected"] and len(changed) == 7 and len(targets) == 13
            and sorted(targets) == sorted(claimed) and {r[-1] for r in targets} == ADDITIONS.keys()
            and Counter(r[2] for r in targets) == {"interim": 1, "comparison": 6, "current": 6},
            "Changed seven-month or thirteen-use supplement")
    keys = {(a, b) for a, b, _, _ in changed}
    return {(c[0], c[1]): c for c in updated["records"] if tuple(c[:2]) in keys}


def title_positions(base, extra):
    raw = expanded(open_register(base / ROOT / "readings", extra["archive"]))
    require(raw.keys() == ADDITIONS.keys() == extra["records"].keys() and extra["candidates"] == CANDIDATES
            and extra["missing"] == REGISTER and not extra["provider_values_used"] and not extra["input_changes"],
            "Different supplemental title proof")
    locations = {}
    for p, r in raw.items():
        paper = extra["records"][p]
        shared = cells(r, include_layout=True)
        require(pin(r) == paper["source_record"] and amounts(shared) == paper["combined"]
                and paper["publisher"] != "earlier" and not paper["anchors"], "Changed supplemental document")
        locations[p] = shared
    return locations


def variations(fields, shared, extra, locations, groups):
    """Test standard title readings alone, then September readings on their own. Never mix both cohorts."""
    papers = fields["records"]
    if groups == EXTRA:
        require(not papers.keys() & locations.keys() and locations.keys() == extra["records"].keys() == ADDITIONS.keys(),
                "Original and supplemental paths overlap")
        work, active = papers | extra["records"], shared | locations
        changed = set(locations)
    else:
        require(groups == "september" and extra["fields"] == pin(fields)
                and not extra["provider_values_used"] and not extra["input_changes"], "Changed grid register")
        work, active = dict(papers), dict(shared)
        changed = set()
        for p, grid in extra["records"].items():
            if grid["pair"]:
                work[p], active[p] = append_grid(papers[p], shared[p], grid)
                changed.add(p)
    return work, changed, repeats.compare(work, active)


def delta(previous, current, changed):
    require(all(previous[k] == current[k] for k in ("symbol", "cutoff", "pair", "order", "reorganization")),
            "Different observation")
    altered = {}
    for role in ROLES:
        old, new = previous["roles"][role], current["roles"][role]
        if not changed.intersection(new["paths"]):
            require(old == new, "Another component changed")
            continue
        if not changed.intersection(new["exact"]["paths"]) or len(new["exact"]["paths"]) != 1:
            require(old["exact"] == new["exact"], "Changed earlier report without an exact date")
            continue
        require(old["period"] == new["period"] and old["stamp"] == new["stamp"]
                and len(new["exact"]["paths"]) == 1, "Unverified exact role or revised date")
        a, b = old["exact"], new["exact"]
        altered[role] = dict(path=b["paths"][0], previous=a["status"][-1], result=b["status"][-1],
                             checks=b["status"], raw=b["raw"], before=b["before"])
    return altered


def simulate(original, cases, alternatives, papers, inputs, matches, changed):
    """Only replay changed histories. Require the independent original clock and the same pair at every step."""
    rows, checks = [], []
    for row, case in zip(original, cases, strict=True):
        identity = (row["symbol"], row["cutoff"])
        require(pin(case) == row["source"] and tuple(case[:2]) == identity, "Different month order")
        trial = alternatives.get(identity, case)
        if not any(changed.intersection(t[4]) for t in trial[4].values()):
            rows.append(row)
            continue
        measured = month(trial, papers, inputs, matches)
        altered = delta(row, measured, changed)
        require(alternatives or (measured["group"] == row["group"] and measured["history"] == row["history"]
                and measured["joint"][0] == row["joint"][0] and all(
                    x["checks"][0] == row["roles"][k]["exact"]["status"][0] for k, x in altered.items())),
                "Different original native controls")
        rows.append(measured)
        checks.append(dict(symbol=identity[0], cutoff=identity[1], pair=row["pair"], earlier=pin(row),
                           later=pin(measured), affected=altered, original=row["joint"][-1],
                           status=measured["joint"][-1], group=measured["group"], repeats=measured["repeated"]))
    if alternatives:
        require(len(checks) == len(alternatives) == 7 and sum(len(c["affected"]) for c in checks) == 13,
                "Changed title coverage")
    return rows, checks


def difference(original, new):
    any_change = []
    for old, updated in zip(original, new, strict=True):
        a = coverage(old, "signed")["exact"]
        b = coverage(updated, "signed")["exact"]
        if a != b:
            any_change.append([old["pair"], old["symbol"], old["cutoff"], "lost" if a else "gained"])
    prior, after = [level_stats(items, "signed") for items in (original, new)]
    totals = Counter(c[3] for c in any_change)
    require(after["support"]["exact"] - prior["support"]["exact"] == totals["gained"] - totals["lost"],
            "Unbalanced movement")
    return dict(earlier=prior["support"], later=after["support"], changes=totals,
                affected_pairs=len({r[0] for r in any_change}), issuers=len({r[1] for r in any_change}),
                any_month=after["any_month"]["exact"], all_months=after["all_months"]["exact"],
                transitions=pin(any_change))
