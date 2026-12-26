"""Recheck period, release, identity and signed money for the fixed three-term issuer-months."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import resolve
from scripts.report_cn_annual_geometry import REVISED
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_component_coverage import HIGH
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_interim_geometry import PLAN, load
from scripts.report_cn_interim_pages import MONTHS, TERMS, physical, scope
from scripts.report_cn_layout_review import match, names_index
from scripts.report_cn_native_amounts import body, reading, signed_pages
from scripts.report_cn_revised_amounts import REVIEW, classify, reviewed
from scripts.report_cn_statement_evidence import require

ANNUAL = "37a0827eefe3cbb535a62330c313eadc5df31bad22ac65581c02077a2829c6f7"
INTERIM = "afbb82f260a5e0331c5be568713e34fdbbd1e5d8989618c273418baf33fb5ea7"
GOOD = {"direct", "prior"}


def packet(base, path, sha, key, source):
    data = json.loads(gzip.decompress((base / DOCUMENTS / path / (sha + ".json.gz")).read_bytes()))
    require(pin(data) == sha and data[key] == source and data["holdout_locked"]
            and not data["strategy_input_approved"] and not data["outcomes_examined"], "Changed evidence")
    return data


def source_checks(base, papers, layout, identities, progress=False):
    """The amount has to be read again, including for reports with insufficient field-level evidence."""
    planned, _ = load(base)
    checks, extra = {}, {}
    values = {}
    stores = roots(base) + [base / DOCUMENTS]
    for i, (path, (issuer, period, day, token, grade)) in enumerate(sorted(papers.items()), 1):
        code = exchange_symbol(issuer, day)[:6]
        row = identities[path]
        orig = layout[path]
        require(code == row["code"] and row["status"] == "unmarked" and row["organization"]
                and orig["period"] == period == row["period"] and orig["date"] == day == row["day"]
                and path[10:20].replace("-", "") == day, "Wrong issuer, period, release status or date")
        if path in planned:
            file, sha = resolve(path, stores)
            doc = planned[path]
            require(doc["digest"] == sha == orig["digest"] and doc["grade"] == grade and doc["token"] == token
                    and doc["period"] == period and doc["day"] == day and doc["code"] == issuer,
                    "Changed interim report")
            pages = physical(body(file))
            value, found = signed_pages(pages, token)
            require(found == doc["raw"] and len(pages) == doc["pages"], "Different raw locations")
            checks[path] = dict(code=code, digest=sha, period=period, token=token, found=found)
            values[path] = value
        else:
            require(grade in HIGH, "Unverified source outside geometry review")
            extra[path] = (code, period, token)
        if progress and i % 200 == 0:
            print(json.dumps(dict(source_terms=i, outside=len(extra))), flush=True)
    outside, amounts = reading(base, extra, layout, progress=progress)
    checks.update(outside)
    values.update(amounts)
    require(checks.keys() == values.keys() == papers.keys() and planned.keys() <= papers.keys(),
            "Unreconciled readback")
    return checks, values


def support(path, grade, raw, interim, annual):
    """An annual box is a separately measured diagnostic, never an extra raw occurrence."""
    pages = {n for n, _ in raw["found"]}
    if path in interim:
        rec = interim[path]
        require(raw["digest"] == rec["digest"] and grade == rec["grade"]
                and rec["raw"] == sorted(pages) and rec["supported"] == sorted(set(rec["named"]) & pages),
                "Interim physical pages disagree")
        checked = rec["checked"]
        enough = checked in {"dual", "label"}
        require(not enough or (not rec["contrary"] and len(rec["supported"]) >= 2),
                "Unsafe interim corroboration")
        return checked, enough, False
    require(grade in HIGH, "Unverified report outside the interim test")
    anchored = set(raw["corroborated"])
    require(anchored == pages & set(raw["original"]), "Raw corroboration changed")
    extra = False
    if path in annual:
        record = annual[path]
        require(record["digest"] == raw["digest"] and record["code"] == raw["code"]
                and raw["period"].endswith("1231"), "Different annual PDF")
        require(not any(q["grade"] in ("multiple", "differs") for q in record["checks"]),
                "Contrary annual cell")
        if record["tested"]:
            cell, = record["checks"]
            require(len(anchored) == 1 and cell["page"] in set(raw["original"]) - anchored, "Wrong annual page")
            extra = cell["grade"] == "matches" and len(cell["cells"]) == 1 and cell["cells"][0]["token"] == raw["token"]
    return {"verified_register": "register", "two_columns": "dual", "column_and_label": "label"}[grade], len(anchored) >= 2, extra


def evaluate(row, checks, values, identities, index, interim, annual):
    """Retain every scheduled observation. A matching sum cannot override a wrong individual amount."""
    current = row["parts"]["current"]["period"]
    year = str(int(current[:4]) - 1)
    expected = {"current": current, "annual": year + "1231", "interim": year + current[4:]}
    require(row["parts"].keys() == expected.keys() and current[4:] in {"0331", "0630", "0930"},
            "Wrong component set")
    details, terms = {}, {}
    for role, part in row["parts"].items():
        release, = part["releases"]
        day, mark, grade, path = release
        raw = checks[path]
        require(mark == "unmarked" and expected[role] == part["period"] == raw["period"]
                and grade == part["evidence"] and raw["token"] == part["token"]
                and raw["period"] < day == part["stamp"] == identities[path]["day"] < row["cut"]
                and path[10:20].replace("-", "") == day and raw["code"] == exchange_symbol(row["c"], day)[:6],
                "Non-original, wrong role or late")
        value = values[path]
        require((value is None) == (not raw["found"]), "Missing amount or location")
        if value is not None:
            require(type(value) is int and amount(value) == part["token"], "Different individual term")
            terms[role] = value
        level, peer = match(path, row["cut"], identities, index)
        status, common, extra = support(path, grade, raw, interim, annual)
        details[role] = dict(path=path, original=grade, state=status, shared=common, supplement=extra,
                             link=level, peer=peer, raw_pages=len(raw["found"]))
    arithmetic = len(terms) == 3
    if arithmetic:
        require(amount(terms["current"] + terms["annual"] - terms["interim"]) == row["signed"],
                "Wrong three-term amount")
    combined = {role: dict(rec, shared=rec["shared"] or rec["supplement"]) for role, rec in details.items()}
    fields = {v["state"] for v in details.values()}
    regular = classify(details, arithmetic)
    augmented = classify(combined, arithmetic)
    if "conflict" in fields:
        regular = augmented = "conflict"
    return dict(code=row["c"], cut=row["cut"], before=row["complete"], issues=row["issues"],
                arithmetic=arithmetic, sources=details, raw=regular, augmented=augmented,
                columns=fields <= {"dual", "register"}, register=sum(r["state"] == "register" for r in details.values()),
                all_fields=not (fields - {"dual", "label", "register"}))


def previous_case(result, previous):
    """Reproduce the earlier screening independently and match all identity links for the same sources."""
    matched = previous.get((result["code"], result["cut"]))
    require(bool(matched) == result["before"], "Incorrect baseline membership")
    if not matched:
        return dict(baseline="field_gap", prior_columns=False)
    for role, prior in matched["detail"].items():
        item = result["sources"][role]
        require((prior["path"], prior["grade"], prior["link"], prior["corroboration"]) ==
                (item["path"], item["original"], item["link"], item["peer"]), "Different original support")
    return dict(baseline=matched["layer"], prior_columns=matched["columns"])


def comparison(rows, mode):
    passed = [r for r in rows if r[mode] in GOOD]
    stronger = [r for r in passed if r["columns"]]
    return dict(level=Counter(r[mode] for r in rows), direct_or_prior=len(passed),
                unique_issuers=len({r["code"] for r in passed}), two_columns_or_register=len(stronger),
                sources_from_register=Counter(r["register"] for r in stronger),
                added=sum(r["baseline"] not in GOOD for r in passed),
                lost=sum(r["baseline"] in GOOD and r[mode] not in GOOD for r in rows),
                strong_added=sum(r["baseline"] not in GOOD or not r["prior_columns"] for r in stronger),
                strong_lost=sum(r["baseline"] in GOOD and r["prior_columns"]
                                and (r[mode] not in GOOD or not r["columns"]) for r in rows))


def assemble(base, rows, papers, checks, values, identities, targets, save=False):
    interims = packet(base, "interim-geometry", INTERIM, "source", PLAN)["records"]
    yearly = packet(base, "coordinates", ANNUAL, "source", REVISED)["files"]
    earlier = packet(base, "recheck", REVISED, "identity", REVIEW)
    previous = {(r["code"], r["cut"]): r for r in earlier["results"] if r["cohort"] == "strict"}
    require(len(previous) == sum(r["complete"] for r in rows) and interims.keys() == targets.keys()
            and checks.keys() == values.keys() == papers.keys(), "Changed reference set")
    index = names_index(identities)
    cases = []
    for row in rows:
        result = evaluate(row, checks, values, identities, index, interims, yearly)
        cases.append({**result, **previous_case(result, previous)})
    require(len({(r["code"], r["cut"]) for r in cases}) == len(rows), "Duplicated issuer-month")
    record = dict(interim=INTERIM, annual=ANNUAL, source=REVIEW, earlier=REVISED, months=MONTHS, terms=TERMS,
                  reports=checks, cases=cases, strategy_input_approved=False, holdout_locked=True, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "component-geometry", record)
    sub = [r for r in cases if not r["before"]]
    return dict(evidence=pin(record), months=len(rows), terms=len(checks), baseline=len(previous),
                raw_reports=sum(bool(v["found"]) for v in checks.values()),
                signed=sum(r["arithmetic"] for r in cases), sufficient_fields=sum(r["all_fields"] for r in cases),
                raw=comparison(cases, "raw"), augmented=comparison(cases, "augmented"), gaps=len(sub),
                new_fields=sum(r["all_fields"] for r in sub), new_raw=comparison(sub, "raw"),
                new_augmented=comparison(sub, "augmented"), holdout_locked=True, outcomes_examined=False,
                input_changes=0, strategy_input_approved=False)


def report(base, *, progress=False, save=False):
    data = reviewed(base)
    rows, papers, targets = scope(data["reviewed"])
    checks, values = source_checks(base, papers, data["documents"], data["identities"], progress)
    return assemble(base, rows, papers, checks, values, data["identities"], targets, save=save)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
