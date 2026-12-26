"""Bounded verification of 135 low-confidence source readings, excluding all subsequent outcomes."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import gzip
import json
from pathlib import Path
import re

from scripts.cn_document_ocr import DPI, page_rows, register
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, INVENTORY, roots
from scripts.report_cn_component_coverage import HIGH
from scripts.report_cn_correction_evidence import amount, pin, values
from scripts.report_cn_interim_comparisons import extract, norm
from scripts.report_cn_native_amounts import LAYOUT, body, signed_pages
from scripts.report_cn_statement_evidence import require

LIST = "6561547b2a5d23cabee86ea3b0912ba8b0faf7aa7a0e92a26da8fce5055d4288"
KINDS = {"one_column": 95, "labels_only": 29, "column_conflict": 5, "missing": 4, "no_text": 2}
SCANS = {"1200935270": 23, "1205545626": 32}
OTHER = {"59839053": 107, "63013640": 169, "63200114": 36, "60913307": 15, "63944877": 16}
OCR_DIGEST = "60475830696e77a4176db23b213864319862c4ebef0e916d9291cbba97a098a1"
OTHER_DIGEST = "860e61e813fc976522ab5a3f84c034942e8e6d477a63d00cb66927a6cd0d6eab"
SPARSE = {**SCANS, "63200114": 36, "63944877": 16, "59839053": 107, "63013640": 169, "60913307": 15}
PAGES = {"59839053": [*range(3, 7), *range(22, 30)], "63013640": [*range(5, 11), *range(69, 76)],
         "60913307": [3, 11]}
SPARSE_DIGEST = "b7a20ff3600d85fb35145d813ee845f47db30e756984a5fc76d94f2f34340707"


def selection(base):
    file = base / DOCUMENTS / "checks" / (LAYOUT + ".json.gz")
    layout = json.loads(gzip.decompress(file.read_bytes()))
    require(pin(layout) == LAYOUT and layout["inventory"] == INVENTORY, "Different primary layout")
    wanted = defaultdict(list)
    for row in layout["observations"]:
        if row["cohort"] != "strict":
            continue
        for part in row["parts"].values():
            for day, _, result, path in part["releases"]:
                if day == part["stamp"] and result not in HIGH:
                    wanted[path].append((row["c"], row["cut"], result, part["token"]))
    require(len(wanted) == 135 and pin(wanted) == LIST and Counter(v[0][2] for v in wanted.values()) == KINDS,
            "Changed secondary population")
    files, docs = {}, layout["documents"]
    for path, rows in wanted.items():
        require(len({(c, stage, token) for c, _, stage, token in rows}) == 1, "Conflicting requested values")
        file, stamp = resolve(path, roots(base) + [base / DOCUMENTS])
        require(stamp == docs[path]["digest"], "Changed source file")
        files[path] = file
    return layout, wanted, files


def save_ocr(base, *, capture=False, progress=False, additional=False, sparse=False):
    _, keys, files = selection(base)
    require(not (sparse and additional), "One OCR profile at a time")
    folder = base / DOCUMENTS / ("sparse" if sparse else "ocr")
    schedule = OTHER if additional else SCANS
    expected = OTHER_DIGEST if additional else OCR_DIGEST
    condition = {"missing", "column_conflict"} if additional else {"no_text"}
    if sparse:
        schedule, expected = SPARSE, SPARSE_DIGEST
        condition |= {"missing", "column_conflict"}
    dpi, language, mode = (275, "eng", 11) if sparse else (DPI, "chi_sim+eng", 6)
    sets = {k: PAGES[k] if sparse and k in PAGES else list(range(1, n + 1)) for k, n in schedule.items()}
    selected = {p: f for p, f in files.items() if Path(p).stem in schedule}
    require({Path(p).stem for p in selected} == schedule.keys()
            and all(keys[p][0][2] in condition for p in selected), "Changed scan set")
    return register(folder, selected, schedule, sets, expected, dpi=dpi, language=language, mode=mode,
                    capture=capture, progress=progress)


BLOCK = re.compile(r"-?(?:\d{1,3}(?:,\d{3})+|\d{4,})\.\d{2}")
NEGATIVE = ("(", "-", "+", "\u2212", "\u02c9", "\u00af", "\u2014", "\u2013")


def numeric(group):
    words = [norm(v[-1]) for v in group]
    if len(words) > 1:
        if not (re.fullmatch(r"-?[0-9]{1,3},", words[0])
                and len(words) >= 3 and all(re.fullmatch("[0-9]{3},", t) for t in words[1:-2])
                and re.fullmatch(r"[0-9]{3}\.", words[-2]) and re.fullmatch("[0-9]{2}", words[-1])):
            return None
    text = "".join(words)
    if not BLOCK.fullmatch(text):
        return None
    return amount(int(text.replace(",", "").replace(".", "")))


def nearby(all_words, group):
    """Reject detached signs, percentages, overlaps and implausible box joins."""
    flags = set()
    if min(w[4] for w in group) < 80:
        flags.add("low_confidence")
    for a, b in zip(group, group[1:]):
        height = min(a[3], b[3])
        if abs(a[1] + a[3] / 2 - b[1] - b[3] / 2) > height * 0.6:
            flags.add("line")
        if b[0] < a[0] + a[2]:
            flags.add("overlap")
        if b[0] - a[0] - a[2] > height:
            flags.add("space")
    x, y, _, height, *_ = group[0]
    right = max(r[0] + r[2] for r in group)
    for word in all_words:
        if word in group:
            continue
        a, b, w, h, _, text = word
        if abs(b + h / 2 - y - height / 2) > max(h, height) * 0.65:
            continue
        t = norm(text)
        if 0 <= x - (a + w) <= 1.6 * height and t.endswith(NEGATIVE):
            flags.add("ambiguous_sign")
        if 0 <= a - right <= 1.6 * height and t.startswith((")", "%", "\u2030")):
            flags.add("ambiguous_suffix")
        if a < right and a + w > x and t:
            flags.add("overlap")
    return sorted(flags)


def token_rows(rows, wanted):
    matches = []
    all_words = [word for row in rows for word in row]
    for number, group in enumerate(rows, 1):
        separate = [[w] for w in group]
        if len(group) > 1:
            separate.append(group)
        for sequence in separate:
            token = numeric(sequence)
            if token not in wanted:
                continue
            matches.append(dict(line=number, pieces=len(sequence), flags=nearby(all_words, sequence),
                                boxes=[w[:5] for w in sequence], token=token))
    return matches


def conflict(pages, token):
    """Independent amounts on the explicit summary and consolidated rows must remain different."""
    a, b = pages[2].splitlines()[46], pages[10].splitlines()[41]
    before = [amount(v) for v in values(a)]
    after = [amount(v) for v in values(b)]
    require(len(before) == len(after) == 2 and before[0] == before[1] != token == after[0]
            and "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6" in norm(a)
            and "\u5f52\u5c5e\u4e8e\u6bcd\u516c\u53f8\u6240\u6709\u8005\u7684\u51c0\u5229\u6da6" in norm(b)
            and "\u5408\u5e76\u5229\u6da6\u8868" in norm(pages[10]), "Missing contradictory printed amounts")
    return before[0]


def page_evidence(base, code, wanted):
    results = {}
    for kind in ("ocr", "sparse"):
        selected = PAGES[code] if kind == "sparse" and code in PAGES else range(1, SPARSE[code] + 1)
        pages = []
        for num in selected:
            lines = page_rows(base / DOCUMENTS / kind, code, num)
            for rec in token_rows(lines, wanted):
                pages.append(dict(rec, page=num))
        results[kind] = pages
    return results


def secondary(base, originals, keys, files, progress=False):
    out = {}
    for i, (path, events) in enumerate(keys.items(), 1):
        code = Path(path).stem
        token = events[0][-1]
        value, pages = signed_pages(body(files[path]), token)
        primary = originals["documents"][path]
        original = {r[0] for r in primary["locations"] if any(t == token for _, t in r[6])}
        new = {r[0] for r in pages}
        row = dict(issuer=events[0][0], status=events[0][2], months=sorted({d for _, d, _, _ in events}),
                   raw=pages, shared=sorted(new.intersection(original)), signed=token if value is not None else None)
        if code in SPARSE:
            targets = {token}
            if code == "60913307":
                other = conflict(extract(files[path]), token)
                targets.add(other)
                row["other"] = other
            result = page_evidence(base, code, targets)
            row.update(result, expected=token)
        out[path] = row
        if progress and i % 25 == 0:
            print(json.dumps(dict(checked=i, total=len(keys))), flush=True)
    return out


def token_support(rows, condition):
    counts = Counter()
    for item in rows:
        pages = {r["page"] for r in item["sparse"] if r["token"] == item["expected"] and condition(r)}
        counts[min(len(pages), 2)] += 1
    return {str(k): v for k, v in sorted(counts.items())}


def report(base, *, save=False, progress=False):
    sources = [save_ocr(base, additional=a, sparse=b) for a, b in [(False, False), (True, False), (False, True)]]
    originals, keys, files = selection(base)
    out = secondary(base, originals, keys, files, progress)
    touched, counts = set(), {}
    for label in KINDS:
        group = [r for r in out.values() if r["status"] == label]
        windows = {(r["issuer"], k) for r in group for k in r["months"]}
        touched.update(windows)
        counts[label] = dict(files=len(group), months=len(windows), issuers=len({r["issuer"] for r in group}),
                             raw_any=sum(bool(r["raw"]) for r in group), raw_two=sum(len(r["raw"]) >= 2 for r in group),
                             common_two=sum(len(r["shared"]) >= 2 for r in group))
    focused = [v for v in out.values() if "sparse" in v and "other" not in v]
    audit = next(v for v in out.values() if "other" in v)
    require(any(r["page"] == 3 and r["token"] == audit["other"] and not r["flags"] for r in audit["sparse"])
            and any(r["page"] == 11 and r["token"] == audit["expected"] and not r["flags"] for r in audit["sparse"]),
            "Unverified amount conflict")
    record = dict(population=LIST, input_layout=LAYOUT, receipts=sources, support=out,
                  holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)
    if save:
        persist(base / DOCUMENTS / "secondary", record)
    return dict(files=len(out), months=len(touched), primary=counts, reads=[r["pages"] for r in sources],
                sparse=dict(entered=len(focused), all=token_support(focused, lambda _: True),
                            unflagged=token_support(focused, lambda r: not r["flags"]),
                            intact=token_support(focused, lambda r: not r["flags"] and r["pieces"] == 1)),
                conflicting=1, input_changes=0, evidence=pin(record),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, save=args.save, progress=args.progress), sort_keys=True))
