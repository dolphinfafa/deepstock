"""Keep readings of the last primary tables, conflicting publications and OCR-only hits in separate records."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import shutil

from scripts.cn_primary_covers import DESTINATION
from scripts.cn_primary_locations import PAGES as TARGET, cell, conflict, footer
from scripts.cn_prior_text import cached
from scripts.cn_public_reports import resolve
from scripts.report_cn_issue_versions import VERSIONS_PROOF, statistics
from scripts.report_cn_primary_pages import (
    AREA, DEFAULT, PAGES, READING, RESERVE, SAFETY, assessment, focus, load, persist, pin, require, stores, update,
)
from scripts.report_cn_secondary_amounts import DOCUMENTS, SPARSE, page_evidence, save_ocr

AUDIT = "53436f626866436417b2038467291d714538584ff328c8d146ff1866c74a9b45"
REMAINING = "104d55aa93df28d09f1c53ede8f17bd78d0dfe9fe40f83890519a649fad1f96d"
MAPPING = "7149d569b17093584f221372d35ff5d4a5a35ad1cbc81546cada4c7c267ca8fa"
POSITIONS = "dc9607c18093f481ea8829dbe39f057824e8969e12a723da12d6cea546ccfaf9"
SCANS = "1a8eaf685c27560f16f2c200a7de2086ab5454c48ec06344c7418f94d8a3a835"
SECONDARY = "00d294460f2975d045191c7d92a8b1106b204df017314f40f07db903e6fa4e50"


def original_scans(base, absent):
    paths = {Path(p).stem: p for p in absent}
    require(pin(paths) == SCANS and len(paths) == 5 and paths.keys() <= SPARSE.keys(),
            "Unexpected non-native positions")
    old = load(base / DOCUMENTS / "secondary", SECONDARY)
    profiles = [save_ocr(base, additional=a, sparse=b) for a, b in ((False, False), (True, False), (False, True))]
    require(profiles == old["receipts"], "Different OCR inputs")
    records = {}
    for code, path in paths.items():
        previous = old["support"][path]
        support = page_evidence(base, code, {previous["expected"]})
        require(all(support[k] == previous[k] for k in support), "Changed scan corroboration")
        evidence = support["sparse"]
        records[path] = dict(source=absent[path][-1], proof=pin(support),
                             pages=sorted({r["page"] for r in evidence}),
                             unflagged=sorted({r["page"] for r in evidence if not r["flags"]}),
                             multilingual=sorted({r["page"] for r in support["ocr"]}),
                             comparable=False)
    return records


def verify(base, pending, controls, earlier):
    roots = stores(base)
    native = base.parent / "takeover-20261224" / "filing-readers30"
    cells, notes, scans = {}, {}, {}
    for path, info in sorted((pending | controls).items()):
        code, period, stamp, sha = info
        require(period < stamp < "20201130" and path[10:20].replace("-", "") == stamp
                and shutil.disk_usage(native).free > RESERVE, "Changed publication or space reserve")
        file, proof = resolve(path, roots)
        require(proof == sha == earlier[path]["source"] and file.stem == Path(path).stem,
                "Different source document")
        available = sorted(native.glob("*/" + sha + ".json.gz"))
        require(available, "Original native evidence unavailable")
        data, current = cached(file, sha, available[0].parent)
        require(current == earlier[path]["text"] and not any(data["issues"].values()), "Different native reading")
        if file.stem not in TARGET:
            scans[path] = info
            continue
        cells[path] = cell(file, data, code, period)
        if file.stem == "62345174":
            notes[path] = footer(file, data, cells[path], earlier[path])
        if file.stem == "60913307":
            notes[path] = conflict(data, cells[path])
    require(pin(cells) == POSITIONS and pin(TARGET) == MAPPING and len(notes) == 2 and len(cells) == 21
            and controls.keys() <= cells.keys(), "Different fixed field positions or controls")
    return cells, notes, original_scans(base, scans)


def amended(doc, observation, notes):
    require(not doc["value"] and observation["location"] and observation["token"],
            "Cannot overwrite an earlier primary reading")
    where = observation["location"][-1]
    return dict(doc, value=observation["token"], pages=[where], location=pin(observation), footer=pin(notes))


def inspect(base):
    original = load(base / AREA / "readings", READING)
    prior = load(base / AREA / "versions", VERSIONS_PROOF)
    pages = load(base / AREA / "pages", PAGES)
    missing, _, controls = focus(original, prior)
    details = pages["actual"]
    pending = {p: v for p, v in missing.items() if not details[p]["current"]}
    require(len(pending) == 21 and pin(pending) == REMAINING, "Changed outstanding report set")
    cells, notes, scans = verify(base, pending, controls, details)
    revised = original["docs"].copy()
    for p in missing:
        revised[p] = update(revised[p], details[p])
    for p in controls:
        require(revised[p]["value"] == cells[p]["token"], "Original disagreement or version not reproduced")
    for path in pending.keys() & cells.keys():
        require(not details[path]["opposing"] or notes[path]["summary_rounded"],
                "Unresolved conflict in a native amount")
        revised[path] = amended(revised[path], cells[path], notes.get(path))
    rows = []
    for row, before in zip(original["records"], pages["records"], strict=True):
        after = assessment(row, revised)
        require(pin(row) == before["source"] == after["source"]
                and before["tests"]["previous_dispute"] == after["tests"]["previous_dispute"]
                and (not before["tests"]["same"] or after["tests"]["same"]),
                "Changed historical term, lost agreement or dispute")
        rows.append(after)
    groups = {key: statistics([r for r in rows if key == "all" or r["normal"]])
              for key in ("all", "normal")}
    hits = Counter()
    for row in rows:
        for term in row["fields"].values():
            for path in term["paths"]["exact"]:
                if path in pending:
                    hits["physical" if path in cells else "scans"] += 1
    return dict(inputs=[READING, VERSIONS_PROOF, PAGES, REMAINING, MAPPING, POSITIONS, SCANS, SECONDARY],
                cells=cells, controls=notes, scans=scans, records=rows, groups=groups, hits=hits, **SAFETY)


def report(base=DEFAULT, *, save=False):
    packet = inspect(base)
    require(pin(packet) == AUDIT, "Different primary field evidence")
    if save:
        persist(base / DESTINATION / "positions", packet)
    return dict(proof=pin(packet), native=len(packet["cells"])-5, scans=len(packet["scans"]),
                locations=packet["hits"], results=packet["groups"], **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
