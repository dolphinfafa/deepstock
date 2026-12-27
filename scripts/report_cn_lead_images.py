"""Locate possible period, earnings and version markers on previously empty C1 pages, using a single OCR."""
from __future__ import annotations

import argparse
from collections import Counter
import gzip
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_leads import AREAS, DEFAULT, FOLDER_NAME, ROOT, check, site
from scripts.capture_cn_lead_images import BLANK, LOCATIONS, PAGES, SCALE, engine, receipt, schedule, work
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_public_reports import resolve
from scripts.report_cn_lead_locations import locate
from scripts.report_cn_lead_statements import DOCUMENTS, IMAGES, audit_images


DEST = "image-locators"


def single(positions, period):
    found = {**positions["terms"], **positions["fiscal"][period]}
    term = set(found.get("date", []) + found.get("heading", []))
    versions = set(found.get("earlier", [])) & set(found.get("later", [])) | set(found.get("audit_columns", []))
    owner = {n for n, _, _ in positions["owner"]}
    nearby = {n for n, _, values in positions["owner"] if values}
    two = {n for n, _, values in positions["owner"] if len(values) >= 2}
    found.update(period=term, version=versions, owner=owner, nearby=nearby, two=two, dated=term & nearby,
                 dated_scope=term & nearby & set(found.get("scope", [])), aligned=versions & two)
    return {k: sorted(set(v)) for k, v in found.items() if v}


def earlier(base, group, root, pages):
    path, length, sha, key = DOCUMENTS[4]
    if group != "additional":
        require(path not in pages, "Unexpected audit file")
        return {}
    require(root is not None and pages[path][:2] == [sha, length], "Missing audit source")
    file, source = resolve(path, site(base, group))
    require(sha == source and audit_images(root, file) == IMAGES, "Changed audit receipts")
    prior = json.loads(gzip.decompress((root / "lead-ocr43" / (IMAGES + ".json.gz")).read_bytes()))
    require(pin(prior) == IMAGES, "Audit changed while reading")
    overlap = {r["page"]: r["words"] for r in prior["rows"] if r["scale"] == SCALE}
    require(len(overlap) == 9 and overlap.keys() <= set(pages[path][2]), "Changed overlap")
    return {path: overlap}


def describe(length, rows, terms, overlap):
    pages = [""] * length
    failed, empty, retry, clipped, repeat = {}, [], {}, [], {}
    require(rows and overlap.keys() <= rows.keys() and terms, "Missing image inputs")
    for n, row in sorted(rows.items()):
        require(1 <= n <= length, "Outside source")
        if row["error"]:
            failed[str(n)] = row["error"]
        if row["retry"]:
            retry[str(n)] = row["retry"]
        if row["scale"] and row["scale"] < SCALE:
            clipped.append(n)
        if n in overlap:
            repeat[str(n)] = row["words"] == overlap[n] and row["scale"] == SCALE and not row["error"]
        pages[n - 1] = "\n".join(" ".join(w[-1] for w in line) for line in row["words"])
        if not pages[n - 1].strip() and not row["error"]:
            empty.append(n)
    result = locate(pages, terms)
    return dict(pages=sorted(rows), full=len(rows) == length, text=pin(pages), failed=failed,
                empty=empty, retried=retry, reduced=clipped, repeated=repeat,
                signals={t: single(result, t) for t in terms})


def counts(entries):
    all_kinds = {k for r in entries.values() for signals in r["signals"].values() for k in signals}
    stats = {}
    for k in sorted(all_kinds | {"any", "dated", "dated_scope", "aligned"}):
        pages, dates, uses, files, periods = set(), set(), set(), set(), set()
        for path, r in entries.items():
            for i, t, role in r["uses"]:
                pp = r["pages"] if k == "any" else r["signals"][t].get(k, [])
                if pp:
                    dates.add((r["code"], r["day"]))
                    uses.add(i)
                    files.add(path)
                    periods.add((r["code"], r["day"], t))
                    pages.update((path, n) for n in pp)
        stats[k] = [len(files), len(pages), len(dates), len(periods), len(uses)]
    runs = [v for r in entries.values() for v in r["repeated"].values()]
    extras = {k: sum(len(r[k]) for r in entries.values()) for k in ("empty", "failed", "reduced", "retried")}
    return dict(**extras, repeat=len(runs), same=sum(runs), full=sum(r["full"] for r in entries.values()),
                types=Counter(r["kind"] for r in entries.values()), signals=stats)


def report(base, group, *, root=None, save=False):
    top = base / ROOT / FOLDER_NAME
    checked = work(base, group)
    files = check(group, json.loads((top / (group + ".json")).read_bytes()))
    pages, version = schedule(base, group), engine(group)
    overlap = earlier(base, group, root, pages)
    records, keys = {}, {}
    for path, (sha, length, pp) in pages.items():
        code, day, _, kind, _, uses = files[path]
        rows, keys[path] = {}, []
        for n in pp:
            rows[n], proof = receipt(top / PAGES / group, [group, path, sha, length, n, version])
            keys[path].append([n, proof])
        details = describe(length, rows, sorted({v[1] for v in uses}), overlap.get(path, {}))
        records[path] = dict(source=sha, code=code, day=day, kind=kind, uses=uses, **details)
    require(pin(keys) == checked["proof"], "Changed page receipts")
    stats = counts(records)
    require(stats["signals"]["any"][:2] == [len(pages), checked["pages"]]
            and stats["failed"] == checked["errors"] and stats["retried"] == checked["retries"],
            "Changed scope or results")
    obj = dict(group=group, native=LOCATIONS[group], schedule=BLANK[group], version=version,
               images=checked["proof"], audit=IMAGES if overlap else None, records=records,
               single_reader=True, provider_values_used=False, **LOCKS)
    proof = pin(obj)
    if save:
        require(persist(top / DEST, obj) == proof and load(top / DEST, proof) == obj, "Different replay")
    return dict(group=group, proof=proof, images=checked["proof"], counts=stats, single_reader=True,
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=sorted(AREAS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--root", type=Path, help="Local parent of lead-ocr43 for the additional group")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
