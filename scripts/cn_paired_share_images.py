"""Inspect the shared native blanks in the C1 paired public documents on the original Windows host."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from scripts.capture_cn_lead_images import BATCH, FOLDER_NAME, PAGES, ROOT as PRIOR, desktop, engine, receipt
from scripts.cn_paired_share_pages import inspect_pages, tags
from scripts.cn_paired_share_readings import (
    DEFAULT, ENGINES, INDEX, ROOT, SAFETY, assignments, load, local, norm, persist, pin, require, resolve, stores,
)


HOST = "quantitative"
EXPECTED = ["Windows.Media.Ocr", "5.16.1", "d2a3b44078dc8d4b2faba12b33a0f5e3306606339dd32b5d8f1736368d6a4bb2", 2.8]
SOURCE = "4a7f714e9934114633a9b4192593ecbefcb8504a1e549b0fa0e98aeafc851b55"
OUTPUT = "dc17259e43a0f680fbc856aa3e913edaab2b800d8c62028bb3a49c30f4c393a5"


def blank_pages(data, prior):
    require(prior["clean"] and not any(data["issues"].values()) and data["source"] == prior["source"],
            "Missing original page agreement")
    numbers = []
    for n, pair in enumerate(zip(*(data["pages"][lib] for lib in ENGINES), strict=True), 1):
        readable = [bool(norm(t)) for t in pair]
        require(readable[0] == readable[1], "Unequal text-layer presence")
        if not readable[0]:
            numbers.append(n)
    require(len(numbers) == prior["blank"] and prior["lengths"] == [len(data["pages"][k]) for k in ENGINES],
            "Changed blank page schedule")
    return numbers


def plan(base):
    info = load(base / ROOT / "indices", INDEX[HOST])
    ledger = assignments(base, HOST)
    require(info["host"] == HOST and info["ledger"] == pin(ledger)
            and info["records"].keys() == ledger.keys() and engine(HOST) == EXPECTED,
            "Unknown source or render profile")
    files, roots = {}, stores(base)
    for p, row in info["records"].items():
        if not row["blank"]:
            continue
        data, key = local(base, p, ledger[p], roots)
        require(key == row["text"], "Changed text cache")
        pp = blank_pages(data, row)
        files[p] = [row["source"], row["lengths"][0], pp]
    require(len(files) == 50 and sum(len(r[2]) for r in files.values()) == 384
            and sum(len(r[2]) == r[1] for r in files.values()) == 20, "Changed empty text coverage")
    return files


def route(base, path, sha, length, n):
    home = base / PRIOR / FOLDER_NAME / PAGES
    for group in ("previous", "additional"):
        old = [group, path, sha, length, n, EXPECTED]
        folder = home / group
        if (folder / (pin(old) + ".json.gz")).is_file():
            return folder, old
    return base / ROOT / "scans", ["paired", path, sha, length, n, EXPECTED]


def capture_missing(base, path, version, length, numbers, source):
    import pypdfium2
    missing = []
    for n in numbers:
        folder, spec = route(base, path, version, length, n)
        if not (folder / (pin(spec) + ".json.gz")).is_file():
            require(spec[0] == "paired", "Lost earlier OCR evidence")
            missing.append(n)
    if not missing:
        return
    dest = base / ROOT / "scans"
    dest.mkdir(parents=True, exist_ok=True)
    with pypdfium2.PdfDocument(str(source)) as doc:
        require(len(doc) == length and BATCH == 4, "Changed engine or document size")
        for i in range(0, len(missing), BATCH):
            require(shutil.disk_usage(base).free > 20 * 2**30, "OCR disk reserve")
            group = missing[i:i+BATCH]
            data = desktop(doc, group)
            for n in group:
                ref = ["paired", path, version, length, n, EXPECTED]
                receipt(dest, ref, data[n])


def hints(words):
    text = norm("".join(w[-1] for line in words for w in line))
    return dict(nonempty=bool(text), tags=sorted(tags(text)))


def read(base, *, collect=False, progress=False):
    scope = plan(base)
    require(pin(scope) == SOURCE, "Changed local render requests")
    roots, results = stores(base), {}
    completed = 0
    for path, (version, length, numbers) in sorted(scope.items()):
        entry = resolve(path, roots)
        require(entry and entry[1] == version, "Incorrect original file")
        if collect:
            capture_missing(base, path, version, length, numbers, entry[0])
        pages, marks = {}, {}
        for n in numbers:
            folder, ref = route(base, path, version, length, n)
            result, stamp = receipt(folder, ref)
            flags = hints(result["words"])
            pages[str(n)] = dict(key=stamp, error=result["error"], retry=result["retry"],
                                 previous=ref[0] != "paired", **flags)
            marks[str(n)] = dict(both=flags["tags"])
        results[path] = dict(pages=pages, all_empty=len(numbers) == length, leads=inspect_pages(marks))
        completed += len(numbers)
        if progress:
            print("files", len(results), "pages", completed, flush=True)
    return dict(host=HOST, source=INDEX[HOST], scope=SOURCE, engine=EXPECTED, records=results,
                native_evidence=False, **SAFETY)


def stats(data):
    docs = list(data["records"].values())
    pages = [v for row in docs for v in row["pages"].values()]
    return dict(files=len(docs), pages=len(pages), nonempty=sum(v["nonempty"] for v in pages),
                errors=sum(bool(v["error"]) for v in pages), fallback=sum(bool(v["retry"]) for v in pages),
                previous=sum(v["previous"] for v in pages),
                locations=Counter(t for doc in docs for t, loc in doc["leads"].items() if loc),
                tags=Counter(t for doc in docs for t in {u for v in doc["pages"].values() for u in v["tags"]}))


def report(base=DEFAULT.parent, *, save=False):
    packet = read(base)
    require(pin(packet) == OUTPUT, "Unverified OCR leads")
    if save:
        persist(base / ROOT / "image-leads", packet)
    return dict(proof=OUTPUT, counts=stats(packet), native_evidence=False, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
