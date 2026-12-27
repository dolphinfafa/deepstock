"""Keep nontext C1 publication evidence local and separate from signed native witnesses."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

from scripts.cn_prior_annual_fields import signed
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_corrected_signs import BASELINE, CORROBORATION
from scripts.cn_document_ocr import page_rows, register
from scripts.report_cn_other_controls import DEFAULT, FOLDER, READINGS, SAFETY, load, persist, pin, require
from scripts.report_cn_other_readings import RESERVE, resolve, stores

TARGET = {
    "finalpage/2012-04-26/60913129.PDF": ("002506", "20120331", 11,
        "65bcba73402a491c3fe8899aec991e25a948d0255d4433eaec343290be507472"),
    "finalpage/2017-10-27/1204078586.PDF": ("000519", "20170930", 26,
        "c719ab62c47577e196fd68a92f1c315cf836b3d33638799d16898bf766cc5c37"),
}
PROFILES = {"full": (240, "chi_sim+eng", 6), "sparse": (275, "eng", 11), "labels": (230, "chi_sim", 6)}
RECEIPTS = {
    "full": "0b92974acdb705145bebae7c32a5b9782573e7af74af05bd010496ffbbfa286f",
    "sparse": "70789f29c7395255e158d4676bf8f2f76fc18cc4208496b311efced8f217bee4",
    "labels": "82ea669baf7fc6901e6b03738abc80e4759a91f45e262b79e8b4af4c04d36d16",
}
SUBDIR = "cn-print-limits-20261228"


def verify(base):
    originals = load(base / FOLDER / "readings", READINGS["server"])["results"]
    roots = stores(base)
    files = {}
    for path, (_, _, n, sha) in TARGET.items():
        evidence = originals[path]
        file, source = resolve(path, roots)
        require(source == sha == evidence["source"] and n == evidence["pages"]
                and evidence["complete"] and not evidence["native"] and evidence["table"]["status"] == "none",
                "Changed nontext source")
        files[path] = file
    return files


def profiles(base, *, capture=False, progress=False):
    files = verify(base)
    lengths = {Path(k).stem: v[2] for k, v in TARGET.items()}
    sets = {k: list(range(1, n+1)) for k, n in lengths.items()}
    receipts = {}
    if capture:
        (base / SUBDIR).mkdir(mode=0o700, exist_ok=True)
    for key, (dpi, language, mode) in PROFILES.items():
        require(shutil.disk_usage(base).free >= RESERVE, "Insufficient disk space")
        receipts[key] = register(base / SUBDIR / key, files, lengths, sets, None if capture else RECEIPTS[key],
                                 dpi=dpi, language=language, mode=mode, capture=capture, progress=progress)
        if progress:
            print(key, receipts[key]["proof"], flush=True)
    return receipts


def hits(lines, token):
    result = []
    for i, group in enumerate(lines):
        values = signed(" ".join(box[-1] for box in group))
        same = [n for n, v in enumerate(values) if amount(v) == token]
        if same:
            result.append(dict(line=i+1, positions=same, count=len(values), proof=pin(group)))
    return result


def inspect(base, original, checked):
    valid = {}
    for path, (c, p, count, sha) in TARGET.items():
        matches = [t for row in original["records"] for t in row["terms"].values() if path in t["exact"]]
        amounts = {t["amount"] for t in matches}
        doc = original["documents"][path]
        require(len(amounts) == 1 and (doc["issuer"], doc["period"]) == (c, p)
                and all(t["exact"] == [path] for t in matches)
                and checked["documents"][path]["current"] is None
                and checked["documents"][path]["displayed"] is None, "Unexpected native or ambiguous witness")
        reports = {}
        for key in PROFILES:
            region = base / SUBDIR / key
            found = {}
            for j in range(1, count+1):
                occurrences = hits(page_rows(region, Path(path).stem, j), next(iter(amounts)))
                if occurrences:
                    found[str(j)] = occurrences
            reports[key] = found
        valid[path] = dict(source=sha, uses=len(matches), occurrences=reports, native=False, substitute=False)
    return valid


def report(base=DEFAULT, *, save=False, capture=False, progress=False):
    receipts = profiles(base, capture=capture, progress=progress)
    require({k: v["proof"] for k, v in receipts.items()} == RECEIPTS, "Changed OCR controls")
    original = load(base / FOLDER / "comparison", BASELINE)
    audited = load(base / FOLDER / "corroboration", CORROBORATION)
    results = inspect(base, original, audited)
    out = dict(sources=[BASELINE, CORROBORATION, READINGS["server"]], receipts=receipts, reports=results, **SAFETY)
    if save:
        persist(base / SUBDIR / "ocr", out)
    matches = {Path(path).stem: {k: sorted(map(int, v)) for k, v in item["occurrences"].items()}
               for path, item in results.items()}
    return dict(proof=pin(out), matches=matches, pages=sum(v[2] for v in TARGET.values()),
                uses=sum(v["uses"] for v in results.values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--capture", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
