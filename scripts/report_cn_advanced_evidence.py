"""Cross-check C1 fiscal advances against independently read publication-day columns."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import FOLDER as DOCS
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_directory import ADVANCES
from scripts.cn_advanced_fields import (
    caution_dates, combine, documents, earlier_evidence, intersection, month, pin, require,
)
from scripts.report_cn_advanced_age import REFERENCE
from scripts.report_cn_advanced_periods import COMBINED, FOLDER, PERIODIC
from scripts.report_cn_dated_repairs import AREA, REGISTER, load

PROOFS = {
    "server": ["541de571a1e731295267f53c43bc4117d0680e37e9c02dc8c9c9057de65dc4f4",
               "21f6c5fd9d515e3ce3401101e91b4bea25fdfc1e92f82d867276902dfd4427e5"],
    "previous": ["a42b76d5fb9cafc3f1ed514d2f745360d6ed6e4e088f28b733b2510e256fc7da",
                 "8c2c9f7c2721632fa27d9d0ab2f373e3668054dd2450f1dda8db1d0a83f85f58"],
    "additional": ["e64e403be78644b2a4777f94173e91b30277e56ab3650e82aa548000f2d4e564",
                   "31520eab70b38c9b53175c6396f629b195ba2546c3b6b63965d87fde97e34015"],
}
LOCKS = dict(strategy_input_approved=False, input_changes=0, outcomes_examined=False, holdout_locked=True)
CHECKS = ("exact", "first", "latest")
FLAGS = (*CHECKS, "repeats", "unmarked", "unmarked_repeated")


def signature(row):
    return dict(months=len(row), issuers=len({r["issuer"] for r in row}),
                states=len({r["version"] for r in row}), cutoffs=len({r["cutoff"] for r in row}))


def profile(rows):
    result = {"all": signature(rows)}
    for label in FLAGS:
        result[label] = signature([x for x in rows if x[label]])
    result["all_three"] = sum(all(x[tag] for tag in CHECKS) for x in rows)
    result["first_only"] = sum(x["first"] and not x["latest"] for x in rows)
    result["latest_only"] = sum(x["latest"] and not x["first"] for x in rows)
    result["current"] = sum(x["roles"]["current"]["exact"]["status"] == "same" for x in rows)
    result["warnings"] = sum(bool(x["warning"]) for x in rows)
    result["notices"] = sum(x["notice"] for x in rows)
    result["direct_only"] = sum(x["exact"] and all(v["exact"]["publisher"] == "direct"
                                for v in x["roles"].values()) for x in rows)
    result["exact_sole"] = sum(x["exact"] and x["degree"] == "all_sole" for x in rows)
    result["annual_current"] = sum(x["exact"] and len(x["roles"]) == 1 for x in rows)
    result["unresolved_roles"] = Counter("+".join(k for k, v in x["roles"].items()
                                          if v["exact"]["status"] != "same")
                                          for x in rows if not x["exact"] and x["history"] != "new_gap")
    return result


def fields(uses):
    report = {"total": len(uses)}
    for tag in CHECKS:
        group = [v[tag] for v in uses]
        unique = [r for r in group if len(r["paths"]) == 1]
        report[tag] = dict(status=Counter(r["status"] for r in group), unique=len(unique),
                           shared=sum(r["shared"] for r in unique), other=sum(r["different"] for r in unique),
                           warnings=Counter(w for r in unique for w in r["warnings"]),
                           repeated=sum(r["status"] == "same" and r["repeated"] for r in unique),
                           printed=sum(r["status"] == "same" and r["publisher"] == "direct" for r in unique),
                           titles=Counter(r["title"] for r in unique if r["status"] == "same"))
    return report


def distinct(months, cases):
    terms = defaultdict(dict)
    for item, case in zip(months, cases, strict=True):
        issuer, _, _, _, _, parts = case
        for role, field in item["roles"].items():
            key = issuer[:6], *parts[role][:3]
            for tag in ("all", role):
                prior = terms[tag].setdefault(key, field["exact"])
                require(prior == field["exact"], "Different readings on a fixed day")
    return {tag: dict(total=len(group), status=Counter(v["status"] for v in group.values()),
                      repeated=sum(v["status"] == "same" and v["repeated"] for v in group.values()))
            for tag, group in terms.items()}


def copies(papers, records):
    out = {}
    for title, group in (("all", list(papers)), ("annual", [p for p in papers if papers[p]["period"].endswith("1231")])):
        rows = [papers[p] for p in group]
        out[title] = dict(files=len(rows), pages=sum(records[p]["pages"] for p in group),
                          identity=Counter(r["status"] for r in rows), shared=sum(bool(r["pages"]) for r in rows),
                          repeated=sum(len(r["pages"]) >= 2 for r in rows), warnings=Counter(w for r in rows for w in r["warnings"]),
                          layouts=Counter(k for r in rows for k in r["layouts"]),
                          current_conflicts=sum(records[p]["conflict"][0] for p in group),
                          prior_conflicts=sum(any(records[p]["conflict"][1:]) for p in group),
                          tested=sum(records[p].get("checked_sum", False) for p in group),
                          balanced=sum(records[p].get("balanced", False) for p in group),
                          eligible=sum(not r["warnings"] and r["status"] in ("direct", "earlier") for r in rows))
    return out


def investigate(cases, ages, titles, records, repairs):
    papers = documents(records, titles)
    notices = caution_dates(titles)
    rows = [month(case, age, papers, notices) for case, age in zip(cases, ages, strict=True)]
    population = signature(rows)
    require(len(papers) == 2207 and len(titles) == 2220 and population["issuers"] == 504
            and len({(r["issuer"], r["cutoff"]) for r in rows}) == 2487
            and Counter(r["history"] for r in rows) == ADVANCES
            and sum(r["paired_history"] == "opposite" for r in rows) == 357, "Different dated population")
    groups, uses = defaultdict(list), defaultdict(list)
    for row in rows:
        for label in {"all", row["degree"], row["history"], row["paired_history"],
                      "annual" if len(row["roles"]) == 1 else "interim"}:
            groups[label].append(row)
        for key, role in row["roles"].items():
            uses["all"].append(role)
            uses[key].append(role)
    terms = distinct(rows, cases)
    require(terms["all"]["total"] == 2069 and terms["current"]["total"] == 1000
            and {k: len(v) for k, v in uses.items()} == dict(all=6696, current=2487, annual=2086, interim=2123)
            and len(groups["new_gap"]) == 37 and not any(r[f] for r in groups["new_gap"] for f in FLAGS),
            "Changed coverage or attempted missing annual fill")
    overlap = intersection(earlier_evidence(repairs, titles, papers), cases, papers)
    findings = dict(groups={k: profile(v) for k, v in groups.items()}, terms=terms, earlier=overlap,
                    uses={k: fields(v) for k, v in uses.items()}, copies=copies(papers, records))
    return findings, rows, papers


def inspect(base):
    cases = load(base / FOLDER / "evidence", PERIODIC)["records"]
    ages = load(base / FOLDER / "ages", REFERENCE)["records"]
    repairs = load(base / AREA / "repairs", REGISTER)
    titles = json.loads((base / DOCS / "sources.json").read_bytes())
    require(pin(titles) == COMBINED, "Different source listing")
    first = combine(base, titles, PROOFS)
    initial, original, _ = investigate(cases, ages, titles, first, repairs)
    extended = combine(base, titles, PROOFS, supplemental=True)
    findings, rows, papers = investigate(cases, ages, titles, extended, repairs)
    changed = [path for path in first if first[path] != extended[path]]
    require(all(not first[p]["complete"] for p in changed), "Changed complete reading")
    differences = dict(sources=len(changed), months=sum(a != b for a, b in zip(rows, original, strict=True)),
                       exact=sum(a["exact"] != b["exact"] for a, b in zip(rows, original, strict=True)))
    packet = dict(records=rows, papers=papers, results=findings, initial=initial, differences=differences,
                  sources=[PERIODIC, REFERENCE, REGISTER, COMBINED], receipts=PROOFS, **LOCKS)
    return packet


def lookup(packet, symbol, cutoff):
    found = [r for r in packet["records"] if (r["issuer"], r["cutoff"]) == (symbol, cutoff)]
    require(len(found) == 1, "No unique advance on that historical date")
    row, = found
    paths = {p for term in row["roles"].values() for _, p, _ in term["visible"]}
    paths.update({a for p in paths for a in packet["papers"][p]["anchors"]})
    sources = {p: {k: v for k, v in packet["papers"][p].items() if k != "value"} for p in sorted(paths)}
    return dict(month=row, sources=sources)


PROOF = "fd4c392193c010196adab15efa6d4034f4858c288acfb1eb503fb75c43ea0939"


def report(base, *, symbol=None, cutoff=None, save=False):
    require((symbol is None) == (cutoff is None), "Supply one security and cutoff together")
    packet = inspect(base)
    require(pin(packet) == PROOF, "Changed documentary cross-check")
    if save:
        require(persist(base / FOLDER / "columns", packet) == PROOF, "Inconsistent filed evidence")
    answer = lookup(packet, symbol, cutoff) if symbol is not None else dict(results=packet["results"],
             initial=packet["initial"] if packet["differences"]["sources"] else None, differences=packet["differences"])
    return dict(proof=PROOF, **answer, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
