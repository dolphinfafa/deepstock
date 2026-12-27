"""Bind the movement and opening-balance candidate pages to the printed table borders."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import median

from scripts.cn_paired_share_grid import (
    DEFAULT, ENGINES, GRID, LOCATION, PUBLICATIONS, ROOT, SAFETY, axes, coordinate, load, persist, pin,
    require, resolve, sources, stores,
)
from scripts.cn_prior_text import VERSIONS


HOST = "quantitative"
EVIDENCE = "3a56300e69229c9acf72736b9b6a557eec9241f99448cd238562c07a829e902d"


def centers(edges):
    """Treat a thin ruled border printed more than once as one edge."""
    bands = []
    for point in sorted(edges):
        if not bands or point-bands[-1][0] > 2.8:
            bands.append([])
        bands[-1].append(point)
    return [round(median(group), 1) for group in bands]


def mesh(bounds):
    vertical = centers([(x+right)/2 for x, y, right, top in bounds if 0 <= right-x < 2.5 and top-y >= 7])
    horizontal = centers([(y+top)/2 for x, y, right, top in bounds if 0 <= top-y < 2.5 and right-x >= 14])
    return [vertical, horizontal[::-1]]


def borders(doc, n):
    from pypdfium2 import raw

    page = doc[n-1]
    try:
        elements = page.get_objects(filter=[raw.FPDF_PAGEOBJ_PATH])
        return [list(obj.get_bounds()) for obj in elements]
    finally:
        page.close()


def cells(points, grid):
    xs, ys = grid
    require(all(left < right for left, right in zip(xs, xs[1:])) and
            all(top > floor for top, floor in zip(ys, ys[1:])), "Unordered physical grid")
    lines = axes(points)
    return [["".join(text for y, row in lines if bottom <= y < top for x, text in row if left <= x < right)
             for left, right in zip(xs, xs[1:])] for top, bottom in zip(ys, ys[1:])]


def physical(base, file, version, n, reference):
    points = coordinate(file, version, n, base / ROOT / "grid")
    require(pin(points) == reference["proof"] and [len(axes(points[k])) for k in ENGINES] == reference["sizes"],
            "Changed original page positions")
    return points


def review(base, *, progress=False):
    import pypdfium2 as pdfium

    require(str(pdfium.PYPDFIUM_INFO) == VERSIONS[0], "Different path renderer")
    ledger, located, selection = sources(base, HOST)
    packet = load(base / ROOT / "geometry", GRID[HOST])
    require(packet["host"] == HOST and packet["scope"] == pin(selection)
            and packet["records"].keys() == selection.keys(), "Unverified grid scope")
    roots, records = stores(base), {}
    for path, row in sorted(located.items()):
        kinds = row["events"]
        regions = kinds["movement"] + kinds["begin_end"]
        if not regions:
            continue
        pp = sorted({n for a, b in regions for n in range(a, b+1)})
        observed = packet["records"][path]
        entry = resolve(path, roots)
        require(entry and entry[1] == ledger[path][0] and observed["index"] == pin(row)
                and set(pp) <= set(selection[path]), "Changed local source or page")
        file, version = entry
        pages = {}
        with pdfium.PdfDocument(str(file)) as doc:
            for n in pp:
                reference = observed["pages"][str(n)]
                pts = physical(base, file, version, n, reference)
                bounds = borders(doc, n)
                grid = mesh(bounds)
                require(len(grid[0]) * len(grid[1]) <= 30000, "Excessive page complexity")
                tables = [cells(pts[k], grid) for k in ENGINES]
                pages[str(n)] = dict(controls=reference, rules=pin(bounds), grid=grid,
                                     tables=[pin(t) for t in tables], identical=tables[0] == tables[1])
        records[path] = dict(source=version, observations=pin(row), pages=pages)
        if progress and len(records) % 10 == 0:
            print("verified", len(records), flush=True)
    return dict(host=HOST, positions=GRID[HOST], window=LOCATION[HOST], selection=PUBLICATIONS,
                records=records, renderer=VERSIONS[0], **SAFETY)


def stats(data):
    pages = [page for r in data["records"].values() for page in r["pages"].values()]
    return dict(documents=len(data["records"]), pages=len(pages), identical=sum(v["identical"] for v in pages),
                columns=Counter(max(len(v["grid"][0])-1, 0) for v in pages))


def report(base=DEFAULT.parent, *, save=False):
    packet = review(base)
    require(pin(packet) == EVIDENCE, "Changed page boundaries or positioned text")
    if save:
        persist(base / ROOT / "borders", packet)
    return dict(proof=EVIDENCE, summary=stats(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
