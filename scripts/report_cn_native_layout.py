"""Second pypdf reading of the exact citations with all controls. No adjustments to signed text."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import logging
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_native_components import AREA, GOOD, pages, selection
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_native_components import REGISTER, read_one
from scripts.report_cn_native_review import VERIFIED, read
from scripts.report_cn_statement_evidence import require

LAYOUT = "7fbaaa208fe74a54d9dd9e5947cc4ee5d0e7cc8658b857510e0551720ec38d12"


def capture(path, target):
    import pypdf

    require(pypdf.__version__ == VERSIONS[1], "Different layout reader")
    logging.getLogger("pypdf").setLevel(logging.ERROR)
    doc = pypdf.PdfReader(str(path), strict=False)
    text, errors = {}, {}
    try:
        total = len(doc.pages)
        for n in pages(target, total):
            try:
                text[str(n)] = doc.pages[n - 1].extract_text(extraction_mode="layout")
            except Exception as exc:
                errors[str(n)] = type(exc).__name__
    finally:
        doc.close()
    return dict(total=total, pages=text, issues=errors)


def check(spec, previous, body):
    planned = {str(n) for n in pages(spec, body["total"])}
    require(spec["digest"] == previous["source"] and len(planned) == previous["pages"]
            and set(body["pages"]).isdisjoint(body["issues"])
            and set(body["pages"]) | set(body["issues"]) == planned, "Changed page selection")
    item, _ = read_one(spec, body)
    support = set(spec["prior"]) & set(spec["named"]) & {x[0] for x in previous["readers"]["pdfium"]["positions"]}
    plain = support & {x[0] for x in previous["readers"]["pypdf"]["positions"]}
    layout = support & {x[0] for x in item["positions"]}
    require(sorted(plain) == previous["cited"], "Changed native citations")
    left, right = previous["readers"]["pdfium"]["cover"], item["cover"]
    flags = {left["printed"], right["printed"]}
    names = {left["legal"], right["legal"]} - {None}
    contrary = previous["contrary"] or "other_code" in flags or len(names) > 1 or right["corrected"] in ("multiple", "other")
    clean = previous["complete"] and not item["issues"] and not contrary
    return dict(capture=pin(body), evidence=item, source=spec["digest"], empty=sum(not t.strip() for t in body["pages"].values()),
                pages=len(planned), old=sorted(plain), fresh=sorted(layout), common=sorted(plain & layout),
                added=sorted(layout - plain), lost=sorted(plain - layout), contrary=contrary, clean=clean)


def metrics(items):
    return dict(reports=len(items), pages=sum(r["pages"] for r in items),
                errors=Counter(s for r in items for s in r["evidence"]["issues"].values()),
                empty=sum(r["empty"] for r in items), opposing=sum(r["contrary"] for r in items),
                support={k: sum(len(r[k]) >= 2 for r in items) for k in ("old", "fresh", "common")},
                changed={k: sum(len(r[k]) for r in items) for k in ("added", "lost")},
                both_clean=sum(r["clean"] and len(r["common"]) >= 2 for r in items))


def summarize(data):
    missing = set(data["missing"])
    controls = [r for p, r in data["records"].items() if p not in missing]
    changed = [data["records"][p] for p in sorted(missing)]
    primary = [r for r in data["cases"] if r["primary"] in GOOD]
    gaps = [r for r in primary if not r["original"]]
    return dict(proof=pin(data), gaps=metrics(changed), controls=metrics(controls),
                primary=len(primary), missed=len(gaps),
                counts={k: [sum(x[k] for x in group) for group in (primary, gaps)]
                        for k in ("original", "layout", "same", "supplement", "either")},
                unrepeated=sum(r["original"] and not r["layout"] for r in primary),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False, input_changes=0)


def assess(row, records):
    papers = [records[path] for path in row["paths"].values()]
    require(row["cited"] == min(len(p["old"]) for p in papers), "Different original support")
    allowed = all(p["clean"] for p in papers)
    return dict(primary=row["original"], code=row["code"], cutoff=row["cutoff"],
                original=row["cited"] >= 2 and row["clean"] and not row["contrary"],
                layout=allowed and all(len(p["fresh"]) >= 2 for p in papers),
                same=allowed and all(len(p["common"]) >= 2 for p in papers),
                supplement=allowed and all(max(len(p["old"]), len(p["fresh"])) >= 2 for p in papers),
                either=allowed and all(len(set(p["old"]) | set(p["fresh"])) >= 2 for p in papers))


def inspect(base, progress=False):
    prior = read(base, AREA, REGISTER)
    first = read(base, "native-review", VERIFIED)
    targets = selection(base)[0]
    require(len(first["missing"]) == 17 and len(first["gaps"]) == 57 and len(targets) == 2069
            and targets.keys() == prior["records"].keys() == first["records"].keys(), "Changed control scope")
    records = {}
    stores = roots(base) + [base / DOCUMENTS]
    for i, (path, spec) in enumerate(targets.items(), 1):
        file, digest = resolve(path, stores)
        require(digest == spec["digest"], "Changed document")
        body = capture(file, spec)
        records[path] = check(spec, prior["records"][path], body)
        if progress and (i == 1 or i % 100 == 0):
            print(json.dumps(dict(files=i, total=len(targets))), flush=True)
    return dict(original=REGISTER, focus=VERIFIED, missing=first["missing"], records=records,
                cases=[assess(r, records) for r in prior["cases"]], holdout_locked=True,
                strategy_input_approved=False, outcomes_examined=False)


def report(base, *, progress=False, save=False):
    packet = inspect(base, progress)
    result = summarize(packet)
    require(result["proof"] == LAYOUT, "Changed layout evidence")
    if save:
        persist(base / DOCUMENTS / "native-layout", packet)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
