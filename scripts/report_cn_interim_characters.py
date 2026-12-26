"""Separate physical words from PDFium character positions on the original interim table sample."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_interim_coordinates import page_cells
from scripts.cn_issuer_coordinates import Word
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, roots
from scripts.report_cn_component_geometry import INTERIM, packet
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_interim_geometry import PLAN, load
from scripts.report_cn_statement_evidence import require

EVIDENCE = "1df467c65f05adadc077687a9ce0292b6ddc9e76ca688384f35dc5a0d6d5d0e1"
AREA = "interim-characters"


def words(glyphs):
    """Respect spaces, line jumps and gaps. Keep isolated signs available to the cell checks."""
    result = []
    group = []

    def finish():
        if group:
            result.append(Word(min(g.x for g in group), min(g.y for g in group),
                               max(g.right for g in group), max(g.bottom for g in group),
                               "".join(g.value for g in group)))
            group.clear()

    for g in glyphs:
        if g is None:
            finish()
            continue
        if group:
            last = group[-1]
            center_gap = abs((g.y + g.bottom) - (last.y + last.bottom)) / 2
            if not (-2.0 <= g.x - last.right <= 2.5 and center_gap <= 2.5):
                finish()
        group.append(g)
    finish()
    return sorted(result, key=lambda w: (w.y, w.x))


def characters(text, height):
    from pypdfium2 import raw

    for n in range(text.count_chars()):
        code = raw.FPDFText_GetUnicode(text, n)
        if code in (0, 0xfffd) or 0xd800 <= code <= 0xdfff:
            raise ValueError("unreadable character")
        value = norm(chr(code)).replace("\u2212", "-")
        if not value:
            yield None
            continue
        x, low, end, top = text.get_charbox(n, loose=True)
        if not (all(math.isfinite(t) for t in (x, low, end, top)) and x <= end and low <= top):
            raise ValueError("invalid position")
        yield Word(x, height - top, end, height - low, value)


def page_words(doc, n):
    page = doc[n - 1]
    try:
        if page.get_rotation() != 0:
            return [], "rotated"
        text = page.get_textpage()
        try:
            return words(characters(text, page.get_height())), None
        finally:
            text.close()
    finally:
        page.close()


def groups(record, expanded):
    n = record["pages"]
    target = list(range(1, n + 1)) if expanded else record["selected"]
    require(target == sorted(set(target)) and all(1 <= i <= n for i in target), "Different geometry pages")
    return target, sorted({j for i in target for j in range(max(1, i - 2), i + 1)})


def results(path, record, expanded):
    import pypdfium2 as pdfium

    selected, context = groups(record, expanded)
    data, errors = {}, {}
    doc = pdfium.PdfDocument(str(path))
    try:
        require(str(pdfium.PYPDFIUM_INFO) == VERSIONS[0] and len(doc) == record["pages"], "Different physical file")
        for n in context:
            try:
                seq, error = page_words(doc, n)
            except (ValueError, pdfium.PdfiumError) as exc:
                seq, error = [], type(exc).__name__
            if error:
                errors[str(n)] = error
            data[n] = seq
    finally:
        doc.close()
    cells = []
    for n in selected:
        if any(str(k) in errors for k in range(max(1, n - 2), n + 1)):
            continue
        active = {k: data[k] for k in range(max(1, n - 2), n + 1)}
        if n + 1 in data and str(n + 1) not in errors:
            active[n + 1] = data[n + 1]
        cells.extend(page_cells(active, n, record["period"]))
    sequence = pin([[i, [[w.box(), w.value] for w in data[i]]] for i in context])
    return dict(source=record["digest"], selected=selected, context=context, expanded=expanded, errors=errors,
                layout=sequence, cells=cells)


def compare(old, new, token):
    """The legacy selected pages are the denominator, irrespective of any token in new cells."""
    def positions(cells):
        return {(c["page"], c["role"]) for c in cells if c["token"] == token}
    a, b = positions(old["cells"]), positions(new["cells"])
    different = [i for i, c in enumerate(new["cells"]) if c["token"] != token]
    require(old["considered"] == len(new["selected"]) and old["expanded"] == new["expanded"]
            and old["digest"] == new["source"], "Changed physical population")

    def pairs(items):
        return [list(pair) for pair in sorted(items)]

    return dict(old=pairs(a), fresh=pairs(b), shared=pairs(a & b), added=pairs(b - a),
                missing=pairs(a - b), repeated=len(new["cells"]) - len(different) - len(b), different=different,
                previous=old["checked"], contrary=old["contrary"])


def inspect(base, progress=False):
    inputs, extra = load(base)
    original = packet(base, "interim-geometry", INTERIM, "source", PLAN)["records"]
    require(inputs.keys() == original.keys(), "Different interim reports")
    stores = roots(base) + [base / DOCUMENTS]
    checks = {}
    for i, (path, rec) in enumerate(sorted(inputs.items()), 1):
        file, revision = resolve(path, stores)
        require(revision == rec["digest"], "Wrong original file")
        current = results(file, rec, path in extra)
        joined = compare(original[path], current, rec["token"])
        checks[path] = dict(current, **joined)
        if progress and (i == 1 or i % 100 == 0):
            print(json.dumps(dict(documents=i, pages=sum(len(v["selected"]) for v in checks.values()))), flush=True)
    require(len(checks) == 1639 and sum(len(r["selected"]) for r in checks.values()) == 9067,
            "Changed original geometry scope")
    return dict(readers=VERSIONS[:1], source=PLAN, original=INTERIM, records=checks, outcomes_examined=False,
                holdout_locked=True, strategy_input_approved=False)


def profile(entries):
    return dict(documents=len(entries), selected=sum(len(r["selected"]) for r in entries),
                with_context=sum(len(r["context"]) for r in entries),
                errors=Counter(e for r in entries for e in r["errors"].values()),
                placements={k: sum(len(r[k]) for r in entries)
                            for k in ("cells", "old", "fresh", "shared", "added", "missing", "different")},
                added=Counter(r["previous"] for r in entries if r["added"]),
                contrary=Counter(r["previous"] for r in entries if r["different"]),
                covered=sum(bool(r["fresh"]) for r in entries), repeated=sum(r["repeated"] for r in entries))


def summary(out):
    rows = list(out["records"].values())
    return dict(proof=pin(out), all_documents=profile(rows), complete_group=profile([r for r in rows if r["expanded"]]),
                others=profile([r for r in rows if not r["expanded"]]), input_changes=0, holdout_locked=True,
                strategy_input_approved=False, outcomes_examined=False)


def report(base, progress=False, save=False):
    packet = inspect(base, progress)
    result = summary(packet)
    require(result["proof"] == EVIDENCE, "Different physical evidence")
    if save:
        persist(base / DOCUMENTS / AREA, packet)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
