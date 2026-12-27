"""Cross-check the three primary inputs by release day, with all earlier labels and disagreements retained."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.cn_issue_annuals import AREA
from scripts.cn_primary_issues import UNRESOLVED
from scripts.cn_release_stream import day
from scripts.report_cn_advanced_periods import relative
from scripts.report_cn_component_coverage import CONFLICT
from scripts.report_cn_issue_readings import (
    DEFAULT, DIGEST, NO_DAY, READING, SAFETY, UPSTREAM, VERSIONS, load, persist, pin, require,
)

VERSIONS_PROOF = "47e921124d38f1f464fbfca6380fd9965a32278a1ec46dde55691144da330d0c"
PROBLEMS = {"dispute", "other_columns", "preparer", "cover_only", "incomplete", "units", "annual_no_shared_column",
            "annual_competing_values", "annual_quarter_warning"}
IDS = {"direct", "earlier_name"}


def verdict(paths, docs, target):
    """No preference for a particular title or for a matching amount in a same-day tie."""
    require(len(set(paths)) == len(paths) and DIGEST.fullmatch(target), "Repeated path or invalid reference")
    if not paths:
        return "absent"
    values = {docs[p]["value"] for p in paths}
    if any("dispute" in docs[p]["notes"] for p in paths) or len(values - {None}) > 1:
        return "conflict"
    if None in values:
        return "partial" if len(values) > 1 else "unknown"
    return "same" if values == {target} else "different"


def field(code, cutoff, t, docs):
    date, amount = t["stamp"], t["token"]
    require(day(t["period"]) < day(date) < day(cutoff) <= "20201130", "Unavailable primary component")
    filings = []
    for d, title, grade, p in t["releases"]:
        obj = docs[p]
        require(t["period"] < d < cutoff and [obj[k] for k in ("period", "day", "title", "code")] ==
                [t["period"], d, title, exchange_symbol(code, d)[:6]], "Wrong publication, title or issuer")
        filings.append([d, p, title])
    kind, public = relative(filings, date, cutoff)
    require(t["position"] == kind and public == filings
            and bool(t.get("alternative")) == (kind in NO_DAY)
            and (not t.get("alternative") or t["alternative"]["date"] < cutoff),
            "Displaced primary release or independent observation")
    first, last = (filings[0][0], filings[-1][0]) if filings else (None, None)
    sets = {key: [p for d, p, _ in filings if d == test] for key, test in
            (("first", first), ("last", last), ("exact", date))}
    outcomes = {key: verdict(paths, docs, amount) for key, paths in sets.items()}
    exact = sets["exact"]
    original = [docs[p] for p in exact]
    old_dispute = any(grade in CONFLICT and d == date for d, title, grade, p in t["releases"])
    same = outcomes["exact"] == "same"
    linked = same and all(v["identity"] in IDS for v in original)
    warnings = sorted({w for r in original for w in r["notes"]})
    clear = linked and not old_dispute and not (PROBLEMS & set(warnings))
    observed = {docs[p]["value"] for _, p, _ in filings}
    later = [p for d, p, _ in filings if d > date]
    return dict(**outcomes, key=[code, t["period"], date, amount], position=kind, paths=sets,
                same=same, linked=linked, clear=clear, repeated=clear and all(len(x["pages"]) > 1 for x in original),
                unique=len(exact) == 1, sole=kind == "sole", title=sorted({x["title"] for x in original}),
                warnings=warnings, previous_dispute=old_dispute, later=bool(later), earlier=bool(first and first < date),
                changed=len(observed - {None}) > 1, later_other=same and bool(later) and outcomes["last"] == "different",
                latest_after=bool(later) and outcomes["last"] == "same" and not same,
                same_visible=bool(filings) and observed == {amount},
                alternative=t["alternative"]["reason"] if t.get("alternative") else None)


def gap_class(items):
    exact = {v["exact"] for v in items}
    if "absent" in exact:
        return "missing_day"
    if "conflict" in exact or any(v["previous_dispute"] for v in items):
        return "disputed"
    if "different" in exact:
        return "different"
    if exact != {"same"}:
        return "incomplete"
    if not all(v["linked"] for v in items):
        return "identity"
    if not all(v["clear"] for v in items):
        return "other_warnings"
    if not all(v["unique"] for v in items):
        return "tied"
    if not all(v["sole"] for v in items):
        return "other_versions"
    return "single"


def assessment(row, docs):
    fields = {role: field(row["code"], row["cutoff"], term, docs) for role, term in row["parts"].items()}
    values = list(fields.values())
    early = row["earlier"]
    require(set(fields) == {"interim", "current", "annual"} and row["level"] in UNRESOLVED
            and (row["level"] == "primary_incomplete") == bool(early), "Wrong primary cohort")
    flags = {k: all(v[k] for v in values) for k in
             ("same", "linked", "clear", "repeated", "unique", "sole", "same_visible")}
    flags.update({k: any(v[k] for v in values) for k in
                  ("previous_dispute", "later", "earlier", "changed", "later_other", "latest_after", "alternative")})
    flags.update(first=all(v["first"] == "same" for v in values), last=all(v["last"] == "same" for v in values),
                 tied=any(len(v["paths"]["exact"]) > 1 for v in values),
                 marked=any(set(v["title"]) - {"unmarked"} for v in values),
                 contrary=any(v["exact"] == "different" for v in values),
                 conflict=any(v["exact"] == "conflict" for v in values))
    if early:
        require(flags["sole"], "Different first group")
    previous = early["primary"] if early else "release"
    return dict(code=row["code"], cutoff=row["cutoff"], before=previous, source=pin(row),
                normal=row["normal"], level=row["level"], fields=fields, category=gap_class(values), tests=flags)


def statistics(group):
    cases = len(group)
    fields = [v for r in group for v in r["fields"].values()]
    tests = Counter(k for r in group for k, result in r["tests"].items() if result)
    classes = Counter(r["category"] for r in group)
    levels = {}
    for row in group:
        summary = levels.setdefault(row["before"], Counter())
        summary["cases"] += 1
        summary.update(k for k in ("same", "linked", "clear", "repeated") if row["tests"][k])
    dates = Counter(v["position"] for v in fields)
    field_tests = Counter(k for v in fields for k in
                          ("same", "linked", "clear", "repeated", "changed", "later_other", "previous_dispute") if v[k])
    titles = Counter(tag for v in fields for tag in v["title"])
    references = {tuple(v["key"]) for v in fields}
    observed = {tuple(v["key"]) for v in fields if v["same"]}
    require(tests["same"] >= tests["linked"] >= tests["clear"] >= tests["repeated"]
            and len(fields) == 3*cases == sum(dates.values()) and cases == sum(classes.values()),
            "Inconsistent field and version comparison")
    return dict(cases=cases, issuers=len({r["code"] for r in group}), fields=len(fields),
                keys=len(references), same_keys=len(observed), dates=dates, titles=titles, tests=tests,
                classes=classes, exact=Counter(v["exact"] for v in fields), field_tests=field_tests,
                prior=levels, alternatives=Counter(v["alternative"] for v in fields if v["alternative"]))


def report(base=DEFAULT, *, save=False):
    source = load(base / AREA / "readings", READING)
    require(source["inputs"] == UPSTREAM and source["versions"] == VERSIONS, "Different original field review")
    records = [assessment(row, source["docs"]) for row in source["records"]]
    results = {}
    for k, cases in [("all", records), ("normal", [r for r in records if r["normal"]])]:
        item = results[k] = dict(combined=statistics(cases))
        for level in sorted(UNRESOLVED):
            item[level] = statistics([r for r in cases if r["level"] == level])
    counts = results["all"]["combined"]
    require([counts[k] for k in ("cases", "issuers", "fields", "keys")] == [679, 111, 2037, 495]
            and counts["tests"]["alternative"] == 11 and counts["dates"]["multiple"] == 76
            and counts["dates"]["sole"] == 1699 and results["normal"]["combined"]["cases"] == 531,
            "Unexpected title history or scope")
    summary = dict(source=READING, results=results, records=records, **SAFETY)
    require(pin(summary) == VERSIONS_PROOF, "Different dated field and version comparison")
    if save:
        persist(base / AREA / "versions", summary)
    return dict(proof=pin(summary), results=results, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
