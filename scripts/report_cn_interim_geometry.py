"""Check a fixed set of physical interim tables. Compare only after the column is identified."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
from xml.etree.ElementTree import ParseError

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_interim_coordinates import page_cells
from scripts.cn_issuer_coordinates import geometry
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_pages import INTERIM, scope
from scripts.report_cn_revised_amounts import REVIEW, reviewed
from scripts.report_cn_statement_evidence import require

PLAN = "5ed7198287d2279e7e5e79827a446ef554f50c5e80efe0c8efc860f3ab5c47b7"
ADDITIONAL = "214f75534cccaa627a0fa5ae2774bb2283a66de736c19cba8e0b124c02263268"


def load(base):
    data = json.loads(gzip.decompress((base / DOCUMENTS / "interim-pages" / (PLAN + ".json.gz")).read_bytes()))
    require(pin(data) == PLAN and data["source"] == REVIEW and data["targets"] == INTERIM
            and not data["strategy_input_approved"] and data["holdout_locked"], "Unverified page plan")
    docs = data["documents"]
    extended = {p: r for p, r in docs.items() if r["grade"] not in ("two_columns", "column_and_label")}
    require(len(docs) == 1639 and len(extended) == 118 and pin(extended) == ADDITIONAL, "Changed geometry sample")
    return docs, set(extended)


def extract_pages(file, rec, all_pages):
    """A malformed page fails in full. Keep every damaged page, its index and status."""
    boxes, failed = {}, []
    if all_pages:
        ranges = [(k, min(rec["pages"], k + 2)) for k in range(1, rec["pages"] + 1, 3)]
    else:
        needed = {j for n in rec["selected"] for j in range(max(1, n - 2), n + 1)}
        ranges = []
        for n in sorted(needed):
            if ranges and n == ranges[-1][1] + 1 and n - ranges[-1][0] < 3:
                ranges[-1] = (ranges[-1][0], n)
            else:
                ranges.append((n, n))
    for first, last in ranges:
        try:
            boxes.update(geometry(file, first, last))
        except ParseError:
            for n in range(first, last + 1):
                try:
                    boxes.update(geometry(file, n, n))
                except ParseError:
                    failed.append(n)
                    boxes[n] = []
    require(not set(failed).intersection(rec["selected"]), "Unreadable original candidate page")
    return boxes, failed


def combine(record, existing, cells):
    """Keep the source extraction separate from geometry and require a common physical page."""
    token = record["token"]
    raw = {v[0] for v in record["raw"]}
    main = defaultdict(set)
    named = set()
    different = record["grade"] == "column_conflict"
    for n, _, _, kind, _, signed, hits in existing["locations"]:
        if signed:
            if signed == token:
                main[kind].add(n)
            else:
                different = True
        if any(v == token for _, v in hits):
            named.add(n)
    initial = {k: sorted(v) for k, v in main.items()}
    extra = defaultdict(set)
    for cell in cells:
        if cell["token"] != token:
            different = True
        else:
            extra[cell["role"]].add(cell["page"])
            named.add(cell["page"])
            main[cell["role"]].add(cell["page"])
    if different:
        state = "conflict"
    elif any(a != b for a in main["summary"] & raw for b in main["consolidated"] & raw):
        state = "dual"
    elif (main["summary"] | main["consolidated"]) & raw and len(named & raw) >= 2:
        state = "label"
    else:
        state = "insufficient"
    separate = any(i != j for i in extra.get("summary", ()) for j in extra.get("consolidated", ()))
    return dict(grade=record["grade"], initial=initial, raw=sorted(raw), named=sorted(named), separate=separate,
                supported=sorted(named & raw), checked=state,
                added={k: sorted(v) for k, v in extra.items()}, contrary=different)


def run(base, docs, extended, original, progress):
    stores = roots(base) + [base / DOCUMENTS]
    results = {}
    for i, (path, r) in enumerate(sorted(docs.items()), 1):
        file, sha = resolve(path, stores)
        prior = original[path]
        require(sha == r["digest"] == prior["digest"] and r["period"] == prior["period"]
                and r["day"] == prior["date"], "Wrong statement, period or date")
        expand = path in extended
        selection = list(range(1, r["pages"] + 1)) if expand else r["selected"]
        pages, failed = extract_pages(file, r, expand)
        cells = [cell for n in selection for cell in page_cells(pages, n, r["period"])]
        require(not set(failed).intersection(c["page"] for c in cells), "Invalid page treated as evidence")
        result = combine(r, prior, cells)
        results[path] = dict(cells=cells, unreadable=failed, considered=len(selection), expanded=expand, digest=sha,
                             additional_pages=sorted({c["page"] for c in cells} - set(r["selected"])), **result)
        if progress and i % 100 == 0:
            print(json.dumps(dict(geometry=i, total=len(docs))), flush=True)
    return results


def profile(records):
    rows = list(records.values())
    return dict(reports=len(rows), pages=sum(r["considered"] for r in rows),
                outside_original=sum(len(r["additional_pages"]) for r in rows),
                malformed=sum(len(r["unreadable"]) for r in rows),
                headers=Counter(c["pattern"] for r in rows for c in r["cells"]),
                continuation=sum(bool(c["continuation"]) for r in rows for c in r["cells"]),
                standalone=Counter("conflict" if r["contrary"] else "dual" if r["separate"]
                                   else "coincident" if len(r["added"]) == 2 else next(iter(r["added"]), "none") for r in rows),
                combined=Counter(r["checked"] for r in rows),
                by_grade={grade: Counter(r["checked"] for r in rows if r["grade"] == grade)
                          for grade in sorted({r["grade"] for r in rows})})


def report(base, *, progress=False, save=False):
    data = reviewed(base)
    _, _, targets = scope(data["reviewed"])
    docs, weaker = load(base)
    require(set(docs) == set(targets) and all(tuple(docs[p][k] for k in ("code", "period", "day", "token", "grade"))
            == fields for p, fields in targets.items()), "Changed interim identity or amount")
    results = run(base, docs, weaker, data["documents"], progress)
    packet = dict(source=PLAN, records=results, strategy_input_approved=False, outcomes_examined=False,
                  holdout_locked=True)
    if save:
        persist(base / DOCUMENTS / "interim-geometry", packet)
    return dict(evidence=pin(packet), all=profile(results), weak=profile({p: results[p] for p in weaker}),
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True, input_changes=0)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
