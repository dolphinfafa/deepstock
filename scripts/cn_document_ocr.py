"""Local OCR of explicitly listed pages on the retained mainland issuer originals."""
from __future__ import annotations

import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from deepstock.data.store import digest, write_json
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require

DPI = 240


def run(command, data=None):
    env = dict(os.environ, OMP_THREAD_LIMIT="1", LC_ALL="C")
    return subprocess.run(command, input=data, env=env, check=True, capture_output=True, timeout=150).stdout


def recognize(document, page, dpi=DPI, language="chi_sim+eng", mode=6):
    raw = run(["pdftoppm", "-r", str(dpi), "-gray", "-f", str(page), "-l", str(page),
               "-singlefile", str(document)])
    require(raw.startswith(b"P5") and 10000 < len(raw) < 16_000_000, "Unexpected page raster")
    output = run(["tesseract", "stdin", "stdout", "--dpi", str(dpi), "-l", language, "--psm", str(mode), "tsv"], raw)
    require(output.startswith(b"level\tpage_num\tblock_num") and len(output) > 90, "Missing OCR coordinates")
    return sha256(raw).hexdigest(), output


def register(folder, selected, schedule, sets, expected, *, dpi=DPI, language="chi_sim+eng", mode=6,
             capture=False, progress=False):
    config = f"{language}/{mode}"
    total = sum(map(len, sets.values()))
    require((dpi, language, mode) in {(240, "chi_sim+eng", 6), (275, "eng", 11), (230, "chi_sim", 6)}
            and {Path(k).stem for k in selected} == schedule.keys() == sets.keys()
            and len(selected) == len(sets) and total > 0, "Unregistered OCR input")
    for k, pages in sets.items():
        require(re.fullmatch("[0-9]+", k) and list(pages) == sorted(set(pages))
                and pages and 1 <= pages[0] <= pages[-1] <= schedule[k], "Wrong OCR pages")
    if capture:
        folder.mkdir(mode=0o700, exist_ok=True)
    receipts = []
    for path, file in sorted(selected.items()):
        code = Path(path).stem
        doc = digest(file)
        pages = schedule[code]
        if capture:
            info = run(["pdfinfo", str(file)]).decode("utf-8")
            require(re.search(r"^Pages:\s+" + str(pages) + "$", info, re.MULTILINE), "Different physical page count")
            version = run(["tesseract", "--version"]).decode().splitlines()[0]
        for number in sets[code]:
            target = folder / f"{code}-{number:02d}.tsv.gz"
            record = target.with_suffix(".json")
            if capture and not record.exists():
                require(not target.exists(), "Incomplete OCR receipt")
                raster, tsv = recognize(file, number, dpi, language, mode)
                with target.open("xb") as out:
                    out.write(gzip.compress(tsv, mtime=0))
                write_json(record, dict(page=number, image=raster, source=doc, dpi=dpi, tool=version,
                                        mode=config, sha256=digest(target)))
            meta = json.loads(record.read_bytes())
            require(meta["page"] == number and meta["dpi"] == dpi and meta["mode"] == config
                    and meta["source"] == doc and meta["sha256"] == digest(target)
                    and re.fullmatch("[0-9a-f]{64}", meta["image"]), "Invalid OCR receipt")
            receipts.append(meta)
            if progress and len(receipts) % 5 == 0:
                print(json.dumps(dict(checked=len(receipts), expected=total)), flush=True)
    require(len(receipts) == total and ((capture and not expected) or pin(receipts) == expected),
            "Different OCR register")
    return dict(pages=len(receipts), proof=pin(receipts), versions=sorted({r["tool"] for r in receipts}),
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


def lines_from_tsv(raw):
    """Group Tesseract words without combining blocks, paragraphs or lines."""
    from collections import defaultdict

    rows = defaultdict(list)
    lines = raw.decode("utf-8").splitlines()
    require(lines and lines[0].endswith("height\tconf\ttext"), "Unknown OCR data")
    for line in lines[1:]:
        parts = line.split("\t", 11)
        require(len(parts) == 12 and parts[1] == "1", "Unreadable or multi-page OCR")
        if parts[0] != "5":
            continue
        key = tuple(map(int, parts[2:5]))
        index, x, y, w, h = map(int, parts[5:10])
        score = float(parts[10])
        require(index == len(rows[key]) + 1 and x >= 0 and y >= 0 and min(w, h) > 0
                and 0 <= score <= 100, "Broken OCR word geometry")
        rows[key].append([x, y, w, h, score, parts[11]])
    return list(rows.values())


def page_rows(folder, code, page):
    file = folder / f"{code}-{page:02d}.tsv.gz"
    meta = json.loads(file.with_suffix(".json").read_bytes())
    require(meta["page"] == page and digest(file) == meta["sha256"], "Different page or OCR data")
    return lines_from_tsv(gzip.decompress(file.read_bytes()))
