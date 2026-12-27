"""Isolate the physical share tables in the earlier original issuer balances and the June repurchase."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts.cn_paired_share_grid import coordinate
from scripts.cn_paired_table_rules import ENGINES, borders, cells, centers, mesh
from scripts.cn_preceding_share_readings import (
    DEFAULT, INDEX, PUBLICATIONS, ROOT, SAFETY, load, local, observation, persist, pin, require,
    resolve, review, stores,
)
from scripts.cn_prior_text import VERSIONS


AREAS = {
    "60593752": [[8, 0, 15], [9, 0, 3]],
    "60872720": [[9, 5, 23]],
    "61364443": [[8, 0, 18]],
    "61400062": [[11, 1, 12], [12, 0, 8]],
    "62196740": [[45, 1, 16]],
    "1205938923": [[56, 1, 18]],
    "1205953433": [[32, 1, 10], [33, 0, 9]],
    "1206516163": [[42, 1, 18]],
    "1206727453": [[25, 3, 16], [26, 0, 6]],
    "1207048422": [[42, 1, 18]],
    "1207408953": [[40, 1, 12], [41, 0, 7]],
    "1207648475": [[59, 1, 18]],
    "1207919637": [[3, 0, 6]],
}
REPURCHASE = "1207919637"
POSITION = "fd0788b4b77235176fcbae82fe7d310af506100bef64d4d8cfc7e60b9ae38abf"


def targets(base):
    published = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    start = load(base / ROOT / "readings-index", INDEX["complete"])["records"]
    selected = {}
    for p, t in published.items():
        n = Path(p).stem
        if n == REPURCHASE or t["form"] == "full" and t["period"][4:] in ("0630", "1231"):
            require(n not in selected and n in AREAS and t["code"] in ("002357", "002358", "601126", "601127"),
                    "Unknown fiscal document")
            pages = {i for a, b in start[p]["events"]["movement"] for i in range(a, b+1)}
            require(all(entry[0] in pages for entry in AREAS[n]), "Unverified physical page")
            selected[n] = p, t, start[p]
    require(selected.keys() == AREAS.keys(), "Incomplete fiscal population")
    return selected


def panel(bounds, begin, stop):
    """Reject unrelated edges that do not intersect the interior of the selected rows."""
    ys = mesh(bounds)[1][begin:stop+1]
    require(0 <= begin < stop and len(ys) == stop-begin+1, "Missing printed horizontal rule")
    xs = centers([(x+r)/2 for x, y, r, t in bounds
                  if 0 <= r-x < 2.5 and t-y >= 7 and y < ys[0]-3 and t > ys[-1]+3])
    return [xs, ys]


def continuity(original, following):
    require(len(original) == len(following) and len(original) > 1 and
            all(abs(x-y) <= 1 for x, y in zip(original, following, strict=True)), "Column positions shifted")


def reading(base, record, roots):
    path, doc, index = record
    value = resolve(path, roots)
    require(value and value[1] == index["source"], "Changed original publication")
    data, proof = local(base, path, observation(*value), roots)
    require(dict(text=proof, source=value[1], **review(data)) == index, "Changed fiscal source")
    return value, data


def outlines(base, number, record, roots):
    import pypdfium2 as pdfium

    require(str(pdfium.PYPDFIUM_INFO) == VERSIONS[0], "Different PDF rules")
    (path, sha), data = reading(base, record, roots)
    views, frames = [[], []], []
    with pdfium.PdfDocument(str(path)) as doc:
        for n, begin, last in AREAS[number]:
            bounds = borders(doc, n)
            grid = panel(bounds, begin, last)
            require(len(grid[0]) == (6 if number == REPURCHASE else 11), "Missing physical columns")
            if frames:
                require(n == frames[-1]["page"]+1 and begin == 0, "Unrelated table continuation")
                continuity(frames[-1]["grid"][0], grid[0])
            coords = coordinate(path, sha, n, base / ROOT / "grid")
            blocks = [cells(coords[k], grid) for k in ENGINES]
            for table, part in zip(views, blocks, strict=True):
                table.extend(part)
            frames.append(dict(page=n, grid=grid, positions=pin(coords), rules=pin(bounds),
                               cells=pin(blocks), common=sum(a == b for a, b in zip(*blocks, strict=True))))
    return dict(source=pin(record), pages=frames, rows=len(views[0]), readings=pin(views)), views, data


def inspect(base):
    roots, evidence = stores(base), {}
    for number, record in sorted(targets(base).items()):
        evidence[number], _, _ = outlines(base, number, record, roots)
    return dict(host="quantitative", sources=[PUBLICATIONS, INDEX["complete"]], blocks=AREAS, records=evidence, **SAFETY)


def counts(data):
    entries = data["records"].values()
    return dict(files=len(entries), pages=sum(len(v["pages"]) for v in entries),
                split=sum(len(v["pages"]) > 1 for v in entries), rows=sum(v["rows"] for v in entries),
                identical=sum(f["common"] for v in entries for f in v["pages"]))


def report(base=DEFAULT.parent, *, save=False):
    packet = inspect(base)
    require(pin(packet) == POSITION, "Changed printed class tables")
    if save:
        persist(base / ROOT / "fiscal-grid", packet)
    return dict(proof=POSITION, counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
