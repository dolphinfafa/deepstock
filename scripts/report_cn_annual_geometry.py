"""Measure signed parent amounts in fixed annual PDF cells, independently of the target."""
from __future__ import annotations

import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import gzip
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_issuer_coordinates import annual_cells, annual_header, first_column, geometry, label_run, SHARE
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import amount, pin
from scripts.report_cn_native_amounts import body, signed_pages
from scripts.report_cn_revised_amounts import REVIEW, classify
from scripts.report_cn_statement_evidence import require

REVISED = "33b107b6bbae4ade33e9ec0712b7b5363eade9a07615a700fe6805dd45f9e25f"
FILES = "35847725ebd91e3ed22bdf47d37fbe62ea123f7b2c590406732c3263f1acb17a"
MONTHS = "1c7089eb2696be0fd5db35d25be4e950b616262400312a61cd0ac28a8893b15c"


def inputs(base):
    records = json.loads(gzip.decompress((base / DOCUMENTS / "recheck" / (REVISED + ".json.gz")).read_bytes()))
    require(pin(records) == REVISED and records["identity"] == REVIEW and not records["strategy_input_approved"]
            and records["holdout_locked"], "Different component evidence")
    docs = records["checks"]
    limited = {k: v for k, v in docs.items() if len(v["corroborated"]) < 2}
    affected = [r for r in records["results"] if r["layer"] == "insufficient_common_pages"]
    years = {p: rec for p, rec in docs.items() if rec["period"].endswith("1231")}
    require(len(years) == 399 and pin(limited) == FILES and len(limited) == 11 and limited.keys() <= years.keys()
            and len(affected) == 74 and all(r["cohort"] == "strict" and r["detail"]["annual"]["path"] in limited
                                            for r in affected)
            and pin(sorted([r["code"], r["cut"]] for r in affected)) == MONTHS, "Different comparison groups")
    return years, limited, affected


def rounded_check(file, words, rec):
    """One named annual summary has a unit declaration immediately under the table."""
    hits = []
    for word in words:
        if word.value != "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229":
            continue
        label = label_run(words, word)
        if not label or "".join(w.value for w in label) != SHARE:
            continue
        header = annual_header([w for w in words if w.y < word.y - 13], label, "2012", False)
        foot = [w for w in words if 0 < w.y - word.y < 170 and w.value.startswith("\u5355\u4f4d:")]
        if header and len(foot) == 1 and foot[0].value == "\u5355\u4f4d:\u4e07\u5143":
            hits.append(first_column(words, label, header))
    require(len(hits) == 1 and hits[0], "Unverified rounded column")
    value, boxes = hits[0]
    signed, pages = signed_pages(body(file), rec["token"])
    require(signed is not None and [p for p, _ in pages] == [p for p, _ in rec["found"]], "Different exact annual")
    rounded = Decimal(signed).scaleb(-4).quantize(Decimal(1), rounding=ROUND_HALF_UP)
    return dict(rounded_agreement=value == rounded, precision_yuan=100, cell=[w.box() for w in boxes])


def verify(base, years, limited, progress):
    stores = roots(base) + [base / DOCUMENTS]
    result = {}
    for i, (path, rec) in enumerate(sorted(years.items()), 1):
        file, sha = resolve(path, stores)
        require(sha == rec["digest"], "Changed annual document")
        pages = sorted(set(rec["original"]) - set(rec["corroborated"]) if path in limited else set(rec["original"]))
        require(pages and (path not in limited or len(pages) == 1), "Changed annual comparisons")
        checks = []
        for n in pages:
            boxes = geometry(file, max(1, n - 1), n)
            cells = annual_cells(boxes[n], boxes.get(n - 1, []), rec["period"][:4])
            rounded = None
            if Path(path).stem == "62345174" and n == 7:
                require(not cells, "Rounded cell mistaken for exact amount")
                rounded = rounded_check(file, boxes[n], rec)
            for c in cells:
                c["token"] = amount(c.pop("fen"))
            grade = ("rounded" if rounded else "not_read" if not cells else "multiple" if len(cells) > 1
                     else "matches" if cells[0]["token"] == rec["token"] else "differs")
            checks.append(dict(page=n, cells=cells, grade=grade, rounded=rounded))
        result[path] = dict(tested=path in limited, checks=checks, code=rec["code"], digest=sha)
        if progress and i % 50 == 0:
            print(json.dumps(dict(annual=i)), flush=True)
    return result


def effect(rows, files):
    result = []
    for row in rows:
        detail = row["detail"]
        require({k for k, v in detail.items() if not v["shared"]} == {"annual"}, "Additional non-overlap")
        path = detail["annual"]["path"]
        check, = files[path]["checks"]
        secondary = {**detail, "annual": dict(detail["annual"], shared=check["grade"] == "matches")}
        result.append(dict(code=row["code"], cut=row["cut"], path=path, columns=row["columns"],
                           grade=check["grade"], diagnostic=classify(secondary, row["arithmetic"])))
    return result


def profile(files):
    all_checks = [q for v in files for q in v["checks"]]
    matching = [q["cells"][0] for q in all_checks if q["grade"] == "matches"]
    return dict(documents=len(files), issuers=len({v["code"] for v in files}),
                matched_documents=sum(any(q["grade"] == "matches" for q in r["checks"]) for r in files),
                readings=Counter(q["grade"] for q in all_checks), forms=Counter(v["form"] for v in matching),
                two_parts=sum(len(v["cell"]) == 2 for v in matching),
                rounded_agreement=sum(bool(q["rounded"] and q["rounded"]["rounded_agreement"]) for q in all_checks))


def report(base, *, save=False, progress=False):
    years, limited, rows = inputs(base)
    records = verify(base, years, limited, progress)
    impact = effect(rows, records)
    packet = dict(source=REVISED, files=records, effects=impact, holdout_locked=True,
                  strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "coordinates", packet)
    return dict(evidence=pin(packet), target=profile([v for v in records.values() if v["tested"]]),
                controls=profile([v for v in records.values() if not v["tested"]]),
                months=Counter(r["grade"] for r in impact), levels=Counter(r["diagnostic"] for r in impact),
                strong_columns=sum(r["columns"] and r["diagnostic"] in ("prior", "direct") for r in impact),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
