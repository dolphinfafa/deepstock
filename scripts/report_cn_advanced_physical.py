"""Preserve before and after evidence for physical layout corrections under the original dated C1 rules."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_fields import caution_dates, combine, documents, month
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import (
    COMBINED, DOCS, FOLDER, LOCKS, PERIODIC, PROOF, REFERENCE, distinct, fields, load, pin, require,
)
from scripts.report_cn_advanced_layouts import CORRECTED
from scripts.report_cn_advanced_links import COMPARISON, IDENTITY, MODES, apply, comparison
from scripts.report_cn_advanced_quarter_grid import SOURCE as OPPOSITE

LAYOUTS = {
    "server": "51e908e558fb13899fd04ca1a30ef4ee19722fbc1aa88cc27069ab0f44f47d54",
    "previous": "afbe5328920b8f3c199f3ba1981ac91695530c86fe40e2a074c7aabc54174eae",
    "additional": "e203fc4f07772b762695e9188ea3411bef41cd6e580edb3b6261e3b0799d36b3",
}
SENTENCE = "697f3c9b356a430bcf6fd54e811dcf46477b6395b1e5f21c90e6c38e030ba1ad"
PHYSICAL = "74b559331bc045455cd735e6413273bc8e0d36beadc6601d089190aa2e0d7eaf"
METHODS = ("original", *MODES)
KINDS = {"reported_ytd", "annual_three", "first_half", "third_periods", "third_rates",
         "dated_consolidated", "dated_four"}


def readings(base, current):
    output = {}
    for scope, key in LAYOUTS.items():
        host = "server" if scope == "server" else "quantitative"
        packet = open_register(base / DOCS / "layouts", key)
        entries = packet["records"]
        proof, ledger = CORRECTED[scope]
        require(pin(packet["ledger"]) == ledger and entries.keys() == packet["ledger"].keys()
                and packet["source"] == proof and packet["host"] == host and packet["versions"] == VERSIONS
                and not packet["secondary"] and not output.keys() & entries.keys()
                and pin({p: x["proof"] for p, x in entries.items()}) == packet["texts"], "Wrong layout register")
        for path, item in entries.items():
            row = current[path]
            require(item["proof"] == row["proof"] and item["source"] == row["source"] == packet["ledger"][path][0]
                    and bool(item.get("notice")) == (row["status"] == "notice"), "Changed physical source")
            if row["status"] != "notice":
                output[path] = item
    return output


def corroborate(paper, row, item):
    """Require two readers and a unique YTD amount. Preserve the original conflicts and test new quarter links."""
    require(item["period"] == paper["period"] and item["code"] == paper["code"]
            and item["control"] == bool(row["common"]) and row["complete"]
            and item["source"] == paper["digest"], "Wrong source column")
    views = []
    for engine in ("pdfium", "pypdf"):
        group = set()
        for page, line, label, value, previous in item["readers"][engine]:
            require(1 <= page <= row["pages"] and line > 0 and label in KINDS and DIGEST.fullmatch(value)
                    and (previous is None or DIGEST.fullmatch(previous)), "Invalid amount position or role")
            group.add((page, label, value, previous))
        views.append(group)
    left, right = views
    shared = left & right
    require(sorted(shared) == [tuple(x) for x in item["common"]], "Different cross-reader columns")
    values = {r[2] for r in left | right}
    prior = {r[3] for r in left | right if r[3]}
    for engine in ("pdfium", "pypdf"):
        values.update(r[3] for r in row[engine]["cells"])
        prior.update(r[4] for r in row[engine]["cells"] if len(r) > 4 and r[4])
    require((len(values) > 1) == item["conflict"] and (len(prior) > 1) == item["prior_conflict"],
            "Changed independent warning")
    warnings = set(paper["warnings"])
    if item["conflict"] or item["prior_conflict"]:
        warnings.add("competing_values")
    if not shared or len(values) != 1 or item["prior_conflict"]:
        return dict(paper, warnings=sorted(warnings))
    value, = values
    require(paper["value"] in (None, value), "Inconsistent current value")
    warnings.discard("no_shared_column")
    if row.get("competing") or any(q[-1] != value for q in row.get("quarters", [])):
        warnings.add("quarter_warning")
    return dict(paper, pages=sorted(set(paper["pages"]) | {r[0] for r in shared}),
                layouts=sorted(set(paper["layouts"]) | {r[1] for r in shared}),
                warnings=sorted(warnings), value=value)


def compare_versions(initial, records, cases):
    changes = Counter()
    groups = {}
    uses = []
    for a, b in zip(initial, records, strict=True):
        require(a["warning"] == b["warning"] and a["notice"] == b["notice"]
                and a["degree"] == b["degree"] and a["roles"].keys() == b["roles"].keys(),
                "Changed non-amount evidence")
        for role, observed in b["roles"].items():
            earlier = a["roles"][role]
            require(observed["visible"] == earlier["visible"] and observed["stamp"] == earlier["stamp"]
                    and observed["period"] == earlier["period"] and observed["exact"]["paths"] == earlier["exact"]["paths"],
                    "Different disclosure date, interval or document")
            old, new = earlier["exact"]["status"], observed["exact"]["status"]
            if old != new:
                changes[old + "_to_" + new] += 1
            uses.append(observed)
    require(len(uses) == 6696, "Incomplete dated roles")
    for label, key, value, n in (("all", None, None, 2487), ("opposite", "paired_history", "opposite", 357),
                                  ("addition", "history", "new_period_addition", 351), ("missing", "history", "new_gap", 37)):
        pairs = [(x, y) for x, y in zip(initial, records, strict=True) if not key or x[key] == value]
        require(len(pairs) == n, "Different fiscal month attribution")
        groups[label] = comparison([x for x, _ in pairs], [y for _, y in pairs])
    require(not any(v["total"]["months"] for v in groups["missing"].values()), "Unexpected annual coverage")
    return dict(uses=fields(uses)["exact"], terms=distinct(records, cases)["all"], groups=groups, changes=changes)


def quarter_cases(papers, readings, rows):
    flags = {p for p, r in papers.items() if "quarter_warning" in r["warnings"]}
    reports = [r["quarter"] for r in readings.values() if r["quarter"]]
    other = {p for p, r in readings.items() if r["quarter"] and r["quarter"]["distance"] != "equal"}
    require(len(reports) == 372 and len(other) == 23 and other <= flags, "Lost original quarterly discrepancies")
    details = {}
    for key, selected in (("original", other), ("additional", flags - other),
                          ("opposite", {p for p in other if readings[p]["quarter"]["opposite"]})):
        if key == "opposite":
            require([papers[p]["digest"] for p in selected] == [OPPOSITE], "Different opposite signed report")
        related = [r for r in rows if any(set(term["exact"]["paths"]) & selected for term in r["roles"].values())]
        details[key] = dict(files=len(selected), months=len(related), issuers=len({x["issuer"] for x in related}),
                            types=Counter(x["paired_history"] for x in related))
    return dict(distances=Counter(v["distance"] for v in reports), cases=details)


def inspect(base):
    before = load(base / FOLDER / "columns", PROOF)
    names = load(base / COVERS / "links", IDENTITY)["records"]
    prior = load(base / COVERS / "comparison", COMPARISON)["records"]
    cases = load(base / FOLDER / "evidence", PERIODIC)["records"]
    ages = load(base / FOLDER / "ages", REFERENCE)["records"]
    titles = json.loads((base / DOCS / "sources.json").read_bytes())
    require(pin(titles) == COMBINED, "Different public headlines")
    notices = caution_dates(titles)
    current = combine(base, titles, CORRECTED)
    checked = readings(base, current)
    original = before["papers"]
    corrected = documents(current, titles)
    require(len(checked) == 2207 and checked.keys() == original.keys() == corrected.keys(), "Wrong physical sample")
    difference = [p for p, r in corrected.items() if r != original[p]]
    require(len(difference) == 1 and corrected[difference[0]]["digest"] == SENTENCE
            and original[difference[0]]["warnings"] == ["competing_values"]
            and not corrected[difference[0]]["warnings"] and corrected[difference[0]]["pages"] == [39],
            "Unexpected sentence or correction")
    papers = {p: corroborate(corrected[p], current[p], checked[p]) for p in sorted(checked)}
    more = {p for p in papers if papers[p]["pages"] and not original[p]["pages"]}
    require(len(more) == 204 and sum(bool(v["pages"]) for v in papers.values()) == 2093,
            "Different independent signed population")
    source = dict(corrected=len(difference), additional=len(more), repeated=sum(len(r["pages"]) >= 2 for r in papers.values()),
                  warnings=Counter(w for r in papers.values() for w in r["warnings"]),
                  periods=Counter(papers[p]["period"][-4:] for p in more))

    def replay(versions):
        return [month(c, a, versions, notices) for c, a in zip(cases, ages, strict=True)]

    findings, records = {}, {}
    for method in METHODS:
        initial = before["records"] if method == "original" else prior[method]
        enhanced = papers if method == "original" else apply(papers, names, method)
        rows = replay(enhanced)
        findings[method] = compare_versions(initial, rows, cases)
        records[method] = rows
    quarter = quarter_cases(papers, checked, records["strict"])
    return dict(records=records, papers=papers, results=findings, source=source, quarters=quarter,
                inputs=[PROOF, IDENTITY, COMPARISON, PERIODIC, REFERENCE, COMBINED, CORRECTED, LAYOUTS], **LOCKS)


def lookup(base, packet, symbol, cutoff):
    """Trace every visible source, including the original and replacement physical reading, on the archive host."""
    matched = {k: [r for r in packet["records"][k] if (r["issuer"], r["cutoff"]) == (symbol, cutoff)]
               for k in METHODS}
    require(all(len(v) == 1 for v in matched.values()), "No unique advanced fiscal case")
    rows = {k: v[0] for k, v in matched.items()}
    files = {p for r in rows["strict"]["roles"].values() for _, p, _ in r["visible"]}
    original = load(base / FOLDER / "columns", PROOF)["papers"]
    links = load(base / COVERS / "links", IDENTITY)
    extra = {}
    for key in LAYOUTS.values():
        saved = open_register(base / DOCS / "layouts", key)
        extra.update({p: x for p, x in saved["records"].items() if p in files})
    sources = {}
    for p in sorted(files):
        decision = links["records"].get(p, {})
        sources[p] = dict(initial=original[p], revised=packet["papers"][p], locations=extra[p],
                          name_check=decision, covers={a: links["covers"][a] for a in decision.get("supports", [])})
    return dict(months=rows, sources=sources)


def report(base, *, save=False, symbol=None, cutoff=None):
    require((symbol is None) == (cutoff is None), "Select both issuer and date")
    packet = inspect(base)
    require(pin(packet) == PHYSICAL, "Physical comparison did not reproduce")
    if save:
        persist(base / FOLDER / "physical", packet)
    if symbol is not None:
        return dict(proof=PHYSICAL, **lookup(base, packet, symbol, cutoff), **LOCKS)
    return dict(proof=PHYSICAL, source=packet["source"], results=packet["results"], quarters=packet["quarters"], **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
