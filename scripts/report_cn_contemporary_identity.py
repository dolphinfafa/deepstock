"""Recheck issuer-months with strictly prior, directly identified reports and unchanged amount evidence."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_contemporary_covers import decision, identify, inspect_papers, opening
from scripts.cn_contemporary_directory import FOLDER, PICK, SELECTION, SUBJECTS, selection, start
from scripts.cn_public_reports import collect, resolve
from scripts.report_cn_component_geometry import GOOD, INTERIM, packet
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_interim_pages import scope
from scripts.report_cn_native_amounts import YEARS
from scripts.report_cn_layout_review import match, names_index
from scripts.report_cn_revised_amounts import classify, reviewed
from scripts.report_cn_statement_evidence import require

GEOMETRY = "86b363c6a4374a578ccde82200ffbc23ec061b5c3604d70db81ee70ec9d603ea"
COVERS = "88526a3d9b21cd16e00706cbeb781bd1977d0c56eadd315433d150a9dec75132"
RECEIPTS = "a9f887372b0ad4d5b97a432365a961f459b37b0df29064bc79969333fd69d951"
PRINTED = {"label", "market_row"}
VETO = {"competing_caption", "other_name", "other_code"}


def summary_title(pages, period):
    text = norm("".join(pages[:2]))[:1200].translate(YEARS)
    form = ("\u5e74\u5ea6" if period.endswith("1231") else "\u534a\u5e74\u5ea6") + "\u62a5\u544a\u6458\u8981"
    return any(period[:4] + suffix + form in text for suffix in ("", "\u5e74"))


def anchors(base, request, prior, progress=False):
    results = {}
    for i, (path, entry) in enumerate(request.items(), 1):
        file, sha = resolve(path, prior + [base / FOLDER])
        versions = [opening(file, order, 10) for order in ("-layout", "-raw")]
        layout, raw = [identify(v, entry["code"], entry["period"]) for v in versions]
        state = decision(layout, raw, dict(identifier="absent", company=None, caption="exact"))
        if layout["doubled"] or raw["doubled"]:
            state = "competing_caption"
        title = [summary_title(v, entry["period"]) for v in versions]
        if any(t != (entry["role"] == "summary") for t in title):
            state = "wrong_form"
        dual = layout["printed"] in PRINTED and raw["printed"] in PRINTED
        results[path] = dict(entry, digest=sha, layout=layout, raw=raw, verdict=state, fields=dual, title=title,
                             anchor=state == "standard" and dual)
        if progress and i % 100 == 0:
            print(json.dumps(dict(anchor_reports=i, total=len(request))), flush=True)
    return results


def map_names(identities, covers, proof):
    names = defaultdict(set)
    for path, item in identities.items():
        issuer = (item["code"], item["organization"])
        if item["company"]:
            names[item["company"]].add(issuer)
        if path in covers:
            for key in ("layout", "raw"):
                word = covers[path][key]["legal"]
                if word:
                    names[word].add(issuer)
    for r in proof.values():
        for key in ("layout", "raw"):
            word = r[key]["legal"]
            if word:
                names[word].add((r["code"], r["organization"]))
    return names


def verify_link(subject, cover, candidates, proof, names):
    """Use all earlier eligible observations. Keep a separate veto for a warning on a counterpart."""
    issuer = (subject["code"], subject["organization"])
    prior = []
    warnings, uncollected = [], []
    if cover["verdict"] not in {"standard", "doubled"} or subject["identifier"] == "other_code":
        return dict(source="unverified", prior=prior, warnings=warnings, missing=uncollected)
    legal = cover["layout"]["legal"]
    require(legal and legal == cover["raw"]["legal"] and subject["status"] == "unmarked",
            "Invalid corporate name or publication")
    if names[legal] != {issuer}:
        return dict(source="ambiguous_name", prior=prior, warnings=warnings, missing=uncollected)
    if (subject["identifier"] in PRINTED and cover["layout"]["printed"] in PRINTED
            and cover["raw"]["printed"] in PRINTED):
        return dict(source="printed", prior=prior, warnings=warnings, missing=uncollected)
    for row in candidates["chosen"]:
        path = row["path"]
        if path not in proof:
            uncollected.append(path)
            continue
        evidence = proof[path]
        require((evidence["code"], evidence["organization"]) == issuer
                and all(evidence[k] == v for k, v in row.items())
                and evidence["period"] != subject["period"] and evidence["period"] < evidence["day"]
                and start(subject["day"]) <= evidence["day"] < subject["day"], "Wrong anchor or publication order")
        if not evidence["anchor"]:
            continue
        require(evidence["verdict"] == "standard" and evidence["raw"]["printed"] in PRINTED
                and evidence["layout"]["printed"] in PRINTED and evidence["layout"]["legal"] == evidence["raw"]["legal"],
                "An inferred name cannot be an anchor")
        if evidence["layout"]["legal"] != legal:
            continue
        if any(period == evidence["period"] for period, _, _ in candidates["warnings"]):
            warnings.append(path)
            continue
        prior.append(path)
    roles = {proof[p]["role"] for p in prior}
    return dict(source="both" if len(roles) == 2 else next(iter(roles), "none"), prior=sorted(prior),
                warnings=sorted(warnings), missing=sorted(uncollected))


def review_case(case, identities, index, links, covers):
    detail = {}
    for role, value in case["sources"].items():
        path = value["path"]
        old, reference = match(path, case["cut"], identities, index)
        require(old == value["link"] and reference == value["peer"], "Different historical identification")
        update = links[path]["source"] if path in links else "old"
        level = old
        if covers[path]["verdict"] in VETO:
            level = "conflict"
        elif old not in {"direct", "earlier"}:
            if update == "printed":
                level = "direct"
            elif update in {"full", "both", "summary"}:
                level = "earlier"
        detail[role] = dict(link=level, shared=value["shared"], supplement=value["supplement"],
                            use=update if level != old else "unchanged")

    def status(full_only, with_annual):
        readings = {}
        for role, d in detail.items():
            level = case["sources"][role]["link"] if full_only and d["use"] == "summary" else d["link"]
            readings[role] = dict(link=level, shared=d["shared"] or (with_annual and d["supplement"]))
        return classify(readings, case["arithmetic"]) if case["raw"] != "conflict" else "conflict"

    return dict(code=case["code"], cut=case["cut"], columns=case["columns"], original=case["raw"],
                annual_original=case["augmented"], full=status(True, False), primary=status(False, False),
                annual_full=status(True, True), annual=status(False, True), detail=detail)


def metrics(rows, level, original):
    good = [r for r in rows if r[level] in GOOD]
    added = [r for r in good if r[original] not in GOOD]
    return dict(status=Counter(r[level] for r in rows), supported=len(good), issuers=len({r["code"] for r in good}),
                columns=sum(r["columns"] for r in good), added=len(added),
                added_columns=sum(r["columns"] for r in added),
                lost=sum(r[original] in GOOD and r[level] not in GOOD for r in rows))


def deltas(first, second):
    compare = list(zip(first, second, strict=True))
    require(all((a["code"], a["cut"], a["columns"]) == (b["code"], b["cut"], b["columns"])
                for a, b in compare), "Changed original issuer-months")
    result = {}
    for k in ("primary", "full", "annual", "annual_full"):
        result[k] = dict(added=sum(a[k] not in GOOD and b[k] in GOOD for a, b in compare),
                         lost=sum(a[k] in GOOD and b[k] not in GOOD for a, b in compare))
    return result


def compute(base, geometry, identities, covers, choices, proof, save=False, receipts=RECEIPTS, *, previous=None):
    require(pin(covers) == COVERS and pin({p: identities[p] for p in choices}) == SUBJECTS
            and pin(choices) == SELECTION and pin(geometry) == GEOMETRY and covers.keys() == geometry["reports"].keys(),
            "Changed issuer or original component population")
    index = names_index(identities)
    names = map_names(identities, covers, proof)
    links = {p: verify_link(identities[p], covers[p], v, proof, names) for p, v in choices.items()}
    results = [review_case(row, identities, index, links, covers) for row in geometry["cases"]]
    record = dict(original=GEOMETRY, covers=COVERS, selection=SELECTION, inventory=receipts, reports=proof,
                  subjects=links, results=results, holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(base / FOLDER / "checked", record)
    difference = {}
    if previous is not None:
        difference["difference"] = deltas(previous, results)
    return dict(evidence=pin(record), **difference, introductions=Counter(r["verdict"] for r in covers.values()),
                subjects=Counter(covers[p]["verdict"] for p in links), role=Counter(r["role"] for r in proof.values()),
                readers={k: Counter(r["verdict"] for r in proof.values() if r["role"] == k) for k in ("full", "summary")},
                anchors=Counter(r["role"] for r in proof.values() if r["anchor"]),
                sources=Counter(r["source"] for r in links.values()), warnings=sum(bool(r["warnings"]) for r in links.values()),
                unresolved_papers=sum(r["source"] in {"unverified", "ambiguous_name", "none"} for r in links.values()),
                full=metrics(results, "full", "original"), primary=metrics(results, "primary", "original"),
                annual_full=metrics(results, "annual_full", "annual_original"),
                annual=metrics(results, "annual", "annual_original"), months=len(results),
                strategy_input_approved=False, input_changes=0, outcomes_examined=False, holdout_locked=True)


def report(base, *, save=False, progress=False):
    data = reviewed(base)
    _, papers, _ = scope(data["reviewed"])
    reference = packet(base, "component-geometry", GEOMETRY, "interim", INTERIM)
    choices, _, request, prior = selection(base)
    require(pin(request) == PICK and collect(list(request), base / FOLDER, prior, "anchors") == RECEIPTS,
            "Changed anchor inventory")
    covers = inspect_papers(base, data["documents"], data["identities"], papers, progress)
    if save:
        require(pin(covers) == COVERS, "Changed cover evidence")
        persist(base / FOLDER / "covers", dict(readings=covers, holdout_locked=True,
                                              strategy_input_approved=False, outcomes_examined=False))
    proof = anchors(base, request, prior, progress)
    return compute(base, reference, data["identities"], covers, choices, proof, save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
