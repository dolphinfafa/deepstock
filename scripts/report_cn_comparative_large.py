"""Reproduce the private two-engine evidence and image-only leads for the two large C1 documents."""
from __future__ import annotations

import argparse
import gzip
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import LARGE, ROOT, ledger, locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_scaled import axes, page_chars
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_advanced_scan import recognize
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_interim_comparisons import norm
from scripts.report_cn_late_grids import QUARTERS, SUMMARY, field, signed

REPORT = "da078c5f5b1f9b40a4398744833c763c46d06e334c75bfc53935b2621067a390"
FIRST = "78ceee37b7b11b31771e67f8140c1e4b4924f20bb81a6944fa4bfec3244b6e3a"
FILES = "d059cb17e2f20f40616bebb953c85d635a913138d4de64c4e9956fedf0aac769"
COVER = "\u6c5f\u82cf\u7d2b\u91d1\u519c\u6751\u5546\u4e1a\u94f6\u884c\u80a1\u4efd\u6709\u9650\u516c\u53f8"
MONEY = re.compile(r"-?(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)\.[0-9]{2}")
WHOLE = re.compile(r"-?(?:0|[1-9][0-9]{0,2}(?:,[0-9]{3})*)")
GRID = [1, 9, 10, 120, 144]


def displayed_thousands(text):
    require(WHOLE.fullmatch(text), "Expected whole thousands of yuan")
    return int(text.replace(",", "")) * 100000


def rounding(value):
    """Nearest thousand in fen. Keep ties visible."""
    result = (abs(value) + 50000) // 100000
    return (-result if value < 0 else result) * 100000


def read_bank(pages):
    cover, summary, quarters, note, detail = pages
    require([field(cover, i, i) for i in (1, 2, 3)] == ["\u516c\u53f8\u4ee3\u7801:601860\u516c\u53f8\u7b80\u79f0:\u7d2b\u91d1\u94f6\u884c", COVER, "2018\u5e74\u5e74\u5ea6\u62a5\u544a"],
            "Wrong annual identity")
    require(field(summary, 3, 3) == field(summary, 41, 41) == "\u5355\u4f4d:\u5343\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01"
            and field(summary, 40, 40) == "\u4e5d\u30012018\u5e74\u5206\u5b63\u5ea6\u4e3b\u8981\u8d22\u52a1\u6570\u636e"
            and field(summary, 5, 5) == "\u4e3b\u8981\u4f1a\u8ba1\u6570\u636e2018\u5e742017\u5e742016\u5e74"
            and field(summary, 5, 5, 248, 325) == "2018\u5e74" and field(summary, 5, 5, 325, 395) == "2017\u5e74"
            and field(summary, 8, 8, 0, 248) == SUMMARY, "Unclear summary units or position")
    top = [displayed_thousands(field(summary, 8, 8, lo, hi)) for lo, hi in [(248, 325), (325, 395)]]
    require(field(quarters, 1, 1) == QUARTERS and field(quarters, 4, 6, 0, 210) == SUMMARY
            and field(quarters, 2, 2) == "(1-3\u6708\u4efd)(4-6\u6708\u4efd)(7-9\u6708\u4efd)(10-12\u6708\u4efd)", "Missing quarter labels")
    quarterly = []
    for lo, hi in ((210, 292), (292, 370), (370, 451), (451, 551)):
        require("\u5b63\u5ea6" in field(quarters, 1, 1, lo, hi), "Shifted physical quarter")
        quarterly.append(displayed_thousands(field(quarters, 4, 6, lo, hi)))
    require(field(note, 15, 15) == "\u9644\u6ce8\u4e94\u3001\u8d22\u52a1\u62a5\u8868\u4e3b\u8981\u9879\u76ee\u6ce8\u91ca(\u9664\u53e6\u6709\u8bf4\u660e\u5916,\u8d27\u5e01\u5355\u4f4d\u5747\u4e3a\u4eba\u6c11\u5e01\u5143)"
            and field(detail, 8, 8) == "46.\u57fa\u672c\u6bcf\u80a1\u6536\u76ca\u548c\u7a00\u91ca\u6bcf\u80a1\u6536\u76ca"
            and field(detail, 11, 11, 270, 422) == "2018\u5e74\u5ea6" and field(detail, 11, 11, 422) == "2017\u5e74\u5ea6"
            and field(detail, 12, 12, 0, 270) == "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u7684\u51c0\u5229\u6da6", "Unverified note or year")
    values = [signed(field(detail, 12, 12, x, y), "601860") for x, y in ((270, 422), (422, 550))]
    return dict(detailed=list(map(amount, values)), summary=list(map(amount, top)), quarters=list(map(amount, quarterly)),
                rounds=[s == rounding(t) for s, t in zip(top, values, strict=True)],
                ties=[abs(x) % 100000 == 50000 for x in values], different=[x != y for x, y in zip(top, values, strict=True)],
                sum_matches=top[0] == sum(quarterly), sum_equal_note=values[0] == sum(quarterly),
                signs=[x * y > 0 for x, y in zip(top, values, strict=True)])


def bank(file):
    pages = [page_chars(file, n) for n in GRID]
    first, second = [read_bank([axes(r[k]) for r in pages]) for k in ("pdfium", "pypdf")]
    require(first == second, "Conflicting bank readings")
    return dict(pages=GRID, proof=pin(pages), **first)

SCALES = (2.2, 2.8, 3.4)
WORDS = ("601117", "\u4e2d\u56fd\u5316\u5b66\u5de5\u7a0b\u80a1\u4efd\u6709\u9650\u516c\u53f8", "2014\u5e74\u534a\u5e74\u5ea6\u62a5\u544a", "\u5408\u5e76\u5229\u6da6\u8868", "\u6bcd\u516c\u53f8\u5229\u6da6\u8868", "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8",
         "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8", "\u51c0\u5229\u6da6", "\u5c11\u6570\u80a1\u4e1c\u635f\u76ca", "\u5355\u4f4d:\u5143", "2013\u5e741", "2014\u5e741")
SCANNED = "6c74e4aea0b53c55cd112ea324ae65b6b2a4bdc61a731526594cdc32ab84b933"
IMAGES = "1f4b2d8ad2eb8d35dc347dcba14f71697c9c03ea6b91e48c1ee7255fba0a1bef"


def observed(folder, source, page, scale, document=None):
    path = folder / source / f"{page}-{scale}.json.gz"
    if document is None or path.exists():
        row = json.loads(gzip.decompress(path.read_bytes()))
        require(row["source"] == source and row["page"] == page and row["scale"] == scale
                and row["proof"] == pin(row["lines"]) and row["lines"], "Different scan or blank reading")
    else:
        row = None
    if document is not None:
        lines = recognize(document, scale, page_number=page)
        new = dict(source=source, page=page, scale=scale, proof=pin(lines), lines=lines)
        require(lines and (row is None or row == new), "OCR not reproducible")
        row = new
    return row


def tags(row):
    text = norm("".join(w[-1] for line in row["lines"] for w in line))
    return {k for k, phrase in enumerate(WORDS) if phrase in text}


def select_pages(rows):
    picks = {1}
    for row in rows:
        page, found = row["page"], tags(row)
        if found & {3, 5, 6, 8}:
            picks.add(page)
        if 3 in found and page < 118:
            picks.add(page + 1)
    return sorted(picks)


def sequences(folder, source, *, is_bank, document=None):
    def get(page, scale):
        return observed(folder, source, page, scale, document)
    if is_bank:
        rows = [get(n, size) for n in range(97, 103) for size in SCALES]
        expected = IMAGES
    else:
        rows = [get(n, SCALES[0]) for n in range(1, 119)]
        choices = select_pages(rows)
        require(choices == [1, 5, 12, 28, 29, 30, 31, 32, 41, 42, 43, 92], "Different candidate pages")
        rows += [get(n, size) for n in choices for size in SCALES[1:]]
        expected = SCANNED
    require(pin([[v["page"], v["scale"], v["proof"]] for v in rows]) == expected, "Unexpected local OCR")
    return rows


def probe(row, x, y, width=4):
    scale = row["scale"]
    items = [norm("".join(w[-1] for w in line)) for line in row["lines"]
             if abs(line[0][0] / scale - x) <= width and abs(line[0][1] / scale - y) <= 3]
    return items[0] if len(items) == 1 else ""


def position(row, x, y):
    term = probe(row, x, y)
    return amount(signed(term, "601117")) if MONEY.fullmatch(term) else None


def interim(rows):
    cells = []
    for size in SCALES:
        paper = {r["page"]: r for r in rows if r["scale"] == size}
        cover, summary, statement = (paper[k] for k in (1, 5, 29))
        require({0, 1} <= tags(cover) and {1, 3, 5} <= tags(statement)
                and probe(statement, 69, 395) == "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
                and probe(statement, 442, 80) == "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143" and probe(statement, 350, 95) == "\u672c\u671f\u91d1\u989d"
                and probe(statement, 446, 95) == "\u4e0a\u671f\u91d1\u989d" and probe(summary, 334, 212) == "\u8c03\u6574\u540e"
                and probe(summary, 424, 212) == "\u8c03\u6574\u524d", "Unconfirmed OCR context")
        cells.append(dict(scale=size, period=2 in tags(summary), summary=position(summary, 227, 260),
                          after=position(summary, 317, 260), before=position(summary, 406, 260),
                          current=position(statement, 350, 395), prior=position(statement, 445, 395)))
    counts, mismatches = {}, {}
    for key in ("summary", "after", "before", "current", "prior"):
        visible = [r[key] for r in cells if r[key]]
        counts[key] = len(visible)
        mismatches[key] = len(set(visible)) > 1
    return dict(results=cells, counts=counts, conflicts=mismatches, confirmed=False)


def measure(base, cache, scans, *, refresh=False):
    import pypdfium2 as renderer

    original = open_register(base / ROOT / "readings", FIRST)
    retained = ledger(base, "large")
    require(pin(retained) == FILES and retained == original["ledger"], "Wrong large files")
    checks, native = {}, None
    for path, (period, code, _) in sorted(LARGE.items()):
        file, source = resolve(path, locations(base, "large"))
        record = original["records"][path]
        item, proof = cached(file, source, cache)
        is_bank = code == "601860"
        expected = list(range(97, 103)) if is_bank else list(range(1, 119))
        require(record["code"] == code and record["period"] == period and record["source"] == source
                and record["proof"] == proof and record["complete"] and not record["common"]
                and not record["physical"]["common"] and record["pages"] == (189 if is_bank else 118)
                and all([i for i, s in enumerate(pages, 1) if not s.strip()] == expected
                        for pages in item["pages"].values()), "Different native readings")
        if refresh:
            with renderer.PdfDocument(file) as document:
                rows = sequences(scans, source, is_bank=is_bank, document=document)
        else:
            rows = sequences(scans, source, is_bank=is_bank)
        checks[code] = dict(file=source, proof=IMAGES if is_bank else SCANNED, renderings=len(rows),
                            recognized=sum(bool(r["lines"]) for r in rows))
        if is_bank:
            native = bank(file)
            readings = [row for row in rows if row["page"] == 99]
            checks[code].update(statement=sum("\u5229\u6da6\u8868" in norm("".join(x[-1] for l in r["lines"] for x in l))
                                              for r in readings),
                                income=sum(probe(r, 82, 454) == "\u4e94\u3001\u51c0\u5229\u6da6" for r in readings),
                                attributed=sum(5 in tags(r) for r in readings))
        else:
            checks[code].update(interim(rows))
    return dict(images=checks, bank=native, source=FIRST, ledger=FILES,
                confirmed_by_ocr=False, input_changes=0, strategy_input_approved=False,
                holdout_locked=True, outcomes_examined=False)


def report(base, cache, scans, *, refresh=False, save=False):
    data = measure(base, cache, scans, refresh=refresh)
    key = pin(data)
    require(key == REPORT, "Changed scanned pages, readings or bank notes")
    if save:
        require(persist(base / ROOT / "large-check", data) == key, "Different image analysis")
    image = data["images"]["601117"]
    return dict(proof=key, bank={k: data["bank"][k] for k in ("rounds", "ties", "sum_matches", "sum_equal_note",
                                                              "different", "signs")},
                scanned=data["images"]["601860"], periods=sum(v["period"] for v in image["results"]),
                reads=image["counts"], conflicts=image["conflicts"], confirmed_by_ocr=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--scans", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
