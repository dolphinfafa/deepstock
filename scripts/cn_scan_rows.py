"""Check the thirteen retained English search hits against their printed table cells, locally."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import shutil

import numpy as np

from deepstock.data.store import digest
from scripts.cn_document_ocr import register, run
from scripts.cn_public_reports import resolve
from scripts.report_cn_primary_positions import (
    AUDIT, DESTINATION, DOCUMENTS, RESERVE, SCANS, SECONDARY, SPARSE, load, original_scans, pin, require, stores,
)

LABELS = "8bea7ff5756ef505d20094151eed12caa58ef17f3e52467186bc0c172631f646"
PAGES = {
    "63013640": [1, 6, 7, 8, 69, 70, 71, 72, 73],
    "63200114": [1, 2, 3, 4, 28, 29, 30, 31, 32],
    "63944877": [1, 3, 4, 5, 10, 11, 12, 13],
    "1200935270": [1, 2, 3, 4, 15, 16, 17, 18, 19],
    "1205545626": [1, 2, 3, 4, 22, 23, 24, 25, 26],
}
# Sparse page, sparse line, whole-row vertical limits, table bounds, ownership label end, amount column.
# Coordinates refer to rules on the 275 dpi grayscale page, never the preferred amount or sign.
BANDS = {
    "63013640": [(7, 24, 1003, 1080, 216, 2043, 826, 826, 1232),
                 (7, 71, 2268, 2345, 216, 2043, 652, 652, 984),
                 (7, 85, 2819, 2896, 216, 2043, 652, 652, 984),
                 (72, 40, 1477, 1554, 216, 2043, 782, 782, 1412)],
    "63200114": [(3, 34, 1353, 1489, 216, 2043, 716, 1380, 1711),
                 (31, 61, 2227, 2304, 216, 2043, 782, 782, 1412)],
    "63944877": [(4, 46, 1477, 1581, 312, 1920, 734, 734, 1103),
                 (12, 48, 2081, 2154, 319, 1908, 1132, 1132, 1519),
                 (12, 67, 2565, 2639, 317, 1907, 1131, 1131, 1518)],
    "1200935270": [(3, 45, 2013, 2080, 412, 1960, 909, 909, 1259),
                   (18, 11, 527, 608, 324, 2044, 1234, 1234, 1639)],
    "1205545626": [(3, 24, 1411, 1547, 265, 2071, 758, 1416, 1744),
                   (25, 48, 2357, 2494, 257, 2061, 818, 818, 1440)],
}
RESOLUTIONS = (275, 400)
METHODS = {"label": ("chi_sim", 6), "number": ("eng", 7), "context": ("chi_sim", 6)}


def zones(band, hit):
    page, line, top, bottom, left, right, label, start, end = band
    require((hit["page"], hit["line"]) == (page, line) and 0 < left < label <= start < end < right
            and top > 0 and bottom - top >= 50 and hit["boxes"], "Different row or column boundaries")
    # Leave the entire left side of the cell in place. With a narrow gap the right rule is also significant.
    for x, y, w, h, _ in hit["boxes"]:
        require(w > 0 and h > 0 and start + 28 <= x < x+w <= end-3 and top+2 <= y < y+h <= bottom-2,
                "Truncated cell or insufficient sign margin")
    return dict(label=[left+3, top+3, label-3, bottom-3], number=[start+3, top+3, end-2, bottom-3],
                context=[left-6, top-10, right+6, bottom+10])


def raster(document, page, dpi):
    require(dpi in RESOLUTIONS, "Unsupported resolution")
    raw = run(["pdftoppm", "-r", str(dpi), "-gray", "-f", str(page), "-l", str(page),
               "-singlefile", str(document)])
    tag, dimensions, tone, buf = raw.split(b"\n", 3)
    w, h = map(int, dimensions.split())
    require(tag == b"P5" and tone == b"255" and 10000 <= w*h == len(buf) <= 32_000_000, "Bad grayscale image")
    return np.frombuffer(buf, dtype=np.uint8).reshape(h, w), sha256(raw).hexdigest()


def crop(array, region, dpi):
    require(dpi in RESOLUTIONS, "Unscheduled scale")
    x, y, r, b = rect = [round(n*dpi/275) for n in region]
    h, w = array.shape
    require(array.dtype == np.uint8 and 0 <= x < r <= w and 0 <= y < b <= h, "Invalid row crop")
    return rect, f"P5\n{r-x} {b-y}\n255\n".encode("ascii") + array[y:b, x:r].tobytes()


def extract(array, region, dpi, kind):
    rect, raw = crop(array, region, dpi)
    lang, mode = METHODS[kind]
    result = run(["tesseract", "stdin", "stdout", "--dpi", str(dpi), "-l", lang, "--psm", str(mode)], raw)
    require(len(result) <= 8192, "Unexpected OCR size")
    return dict(box=rect, language=lang, mode=mode, image=sha256(raw).hexdigest(),
                text=result.decode("utf-8"), output=sha256(result).hexdigest())


def crop_file(root, k, document, version, band, hit, dpi, *, capture=False):
    page, line = band[:2]
    file = root / f"{k}-{page:02d}-{line:02d}-{dpi}.json"
    areas = zones(band, hit)
    spec = dict(source=version, page=page, line=line, dpi=dpi, areas=areas, hit=pin(hit))
    original = root.parents[1] / DOCUMENTS / "sparse" / f"{k}-{page:02d}.tsv.json"
    sparse = json.loads(original.read_bytes())
    require(sparse["source"] == version and sparse["dpi"] == 275, "Sparse input version changed")
    if capture and not file.exists():
        require(shutil.disk_usage(root).free >= RESERVE and digest(document) == version, "Reserve or source changed")
        pixels, proof = raster(document, page, dpi)
        require(dpi != 275 or proof == sparse["image"], "Changed source raster")
        words = {kind: extract(pixels, bounds, dpi, kind) for kind, bounds in areas.items()}
        tool = run(["tesseract", "--version"]).decode().splitlines()[0]
        with file.open("x", encoding="ascii") as out:
            json.dump(dict(spec=spec, image=proof, tool=tool, reads=words), out, sort_keys=True, ensure_ascii=True)
    data = json.loads(file.read_bytes())
    require(data["spec"] == spec and set(data["reads"]) == set(METHODS)
            and (dpi != 275 or data["image"] == sparse["image"]) and data["tool"] == sparse["tool"],
            "Image, OCR configuration or provenance changed")
    for key, row in data["reads"].items():
        require((row["language"], row["mode"]) == METHODS[key]
                and row["box"] == [round(n*dpi/275) for n in areas[key]]
                and row["output"] == sha256(row["text"].encode("utf-8")).hexdigest(), "Changed local OCR receipt")
    return data


def inputs(base):
    old = load(base / DESTINATION / "positions", AUDIT)
    scans = old["scans"]
    ids = {Path(p).stem: p for p in scans}
    require(pin(ids) == SCANS and ids.keys() == BANDS.keys() == PAGES.keys(), "Different scan list")
    files = {}
    roots = stores(base)
    for p in scans:
        file, proof = resolve(p, roots)
        require(proof == scans[p]["source"], "Different retained scan")
        files[p] = file
    require(original_scans(base, {p: [s["source"]] for p, s in scans.items()}) == scans, "Prior readings changed")
    labels = base / DESTINATION / "labels"
    check = register(labels, files, {k: SPARSE[k] for k in ids}, PAGES, LABELS,
                     dpi=230, language="chi_sim", mode=6)
    require(check["pages"] == 44, "Missing Chinese profile")
    secondary = load(base / DOCUMENTS / "secondary", SECONDARY)
    return files, scans, secondary["support"]


def local_rows(base, *, capture=False, progress=False):
    files, scans, evidence = inputs(base)
    root = base / DESTINATION / "cells"
    if capture:
        root.mkdir(mode=0o700, exist_ok=True, parents=True)
    rows = {}
    for p, file in sorted(files.items()):
        k = Path(p).stem
        readings = []
        for band, hit in zip(BANDS[k], evidence[p]["sparse"], strict=True):
            observed = [crop_file(root, k, file, scans[p]["source"], band, hit, dpi,
                                  capture=capture) for dpi in RESOLUTIONS]
            readings.append(dict(hit=hit, clips=observed))
        rows[k] = readings
        if progress:
            print(json.dumps(dict(completed=len(rows), positions=len(readings))), flush=True)
    require(sum(map(len, rows.values())) == 13, "Incomplete row register")
    return rows

ROW_REGISTER = "83cc9a595539f1b96f051209a6ddc09c8e7aa9da01742b83a4ca0965dca9dc34"
COLUMNS = {
    "63013640": [(7, 790, 927, 826, 1232, 1638), (71, 1223, 1300, 782, 1412, 2043)],
    "63200114": [(3, 1140, 1276, 1380, 1711, 2043), (30, 1956, 2033, 782, 1412, 2043)],
    "63944877": [(4, 1324, 1424, 735, 1104, 1551), (11, 2350, 2413, 1132, 1519, 1908)],
    "1200935270": [(3, 1814, 1949, 910, 1259, 1598), (17, 480, 533, 1235, 1640, 2045)],
    "1205545626": [(3, 1199, 1335, 1418, 1745, 2073), (24, 1474, 1551, 820, 1442, 2063)],
}


def columns(band, header, summary):
    page, top, bottom, a, b, c = header
    require(0 < top < bottom and 0 < a < b < c and page == band[0] - (0 if summary else 1)
            and (not summary or bottom < band[2]) and abs(a-band[7]) <= 3 and abs(b-band[8]) <= 3,
            "Unrelated statement or drifting column boundaries")
    return [[left+3, top+3, right-3, bottom-3] for left, right in [(a, b), (b, c)]]


def headings(base, *, capture=False, repeat=False):
    root = base / DESTINATION / ("boundary" if repeat else "headings")
    if capture:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    inputs_by_path = load(base / DESTINATION / "positions", AUDIT)["scans"]
    roots = stores(base)
    result = {}
    for path, record in sorted(inputs_by_path.items()):
        source, version = resolve(path, roots)
        require(version == record["source"], "Original scan changed")
        k = Path(path).stem
        if repeat and k != "1200935270":
            continue
        data = []
        for i, header in enumerate(COLUMNS[k]):
            if repeat and not i:
                continue
            if repeat:
                require(header == (17, 480, 533, 1235, 1640, 2045), "Incorrect rejected header")
                header = (17, 533, 615, *header[3:])
            boxes = columns(BANDS[k][0 if i == 0 else -1], header, i == 0)
            page = header[0]
            require(page in PAGES[k], "Outside label archive")
            for dpi in RESOLUTIONS:
                output = root / f"{k}-{page:02d}-{dpi}.json"
                spec = dict(source=version, page=page, boxes=boxes, dpi=dpi)
                if capture and not output.exists():
                    require(shutil.disk_usage(root).free >= RESERVE, "Low disk reserve")
                    pixels, proof = raster(source, page, dpi)
                    reads = [extract(pixels, box, dpi, "label") for box in boxes]
                    tool = run(["tesseract", "--version"]).decode().splitlines()[0]
                    with output.open("x", encoding="ascii") as out:
                        json.dump(dict(spec=spec, image=proof, tool=tool, reads=reads), out,
                                  sort_keys=True, ensure_ascii=True)
                saved = json.loads(output.read_bytes())
                require(saved["spec"] == spec and len(saved["reads"]) == 2
                        and all(r["output"] == sha256(r["text"].encode("utf-8")).hexdigest()
                                and r["language"] == "chi_sim" and r["mode"] == 6 for r in saved["reads"]),
                        "Unverified header cells")
                data.append(saved)
        result[k] = data
    require(result.keys() == ({"1200935270"} if repeat else COLUMNS.keys()), "Missing header pair")
    return result
