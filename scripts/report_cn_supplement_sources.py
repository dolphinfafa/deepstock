"""Freeze the supplemental title or September controls separately, before reading daily provider fingerprints."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from scripts import cn_september_links as links
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, DATES, INVENTORY, ROOT
from scripts.capture_cn_comparative_supplement import EXTRA
from scripts.cn_advanced_fields import documents
from scripts.cn_comparative_adjustments import examine
from scripts.cn_comparative_fields import (
    HELD_FIELDS, HELD_SOURCES, attach_positions, counts, link, reading,
)
from scripts.cn_comparative_gaps import ADDITIONS, CANDIDATES, LOCKS, REGISTER, pin, require
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_title_positions import approved


HELD_LINKS = "705862b23cca666fa16eb029d49e85c1cc5896f1c4ea98545a6198f9f2f137b2"
FOUR = "title-fields"
ALL = "september-fields"


def dates(titles, archive):
    require(pin(titles) == CANDIDATES and titles.keys() == ADDITIONS.keys(), "Changed title register")
    for path, (code, period, stamp, label, size) in titles.items():
        source, observed, length = archive["ledger"][path]
        require(ADDITIONS[path] == [period, code, size] and label == "unmarked"
                and period < stamp == path[10:20].replace("-", "") and length > 0
                and datetime.fromisoformat(observed).utcoffset() is not None
                and archive["records"][path]["source"] == source, "Different title, receipt or issuer")


def supplement(base, archive, receipts, prior, positions, september):
    """Reconstruct the four paths from their own originals. Identity links outside the four are prohibited."""
    require(all(DIGEST.fullmatch(k) for k in (archive, receipts, prior, positions, september)),
            "Unpinned supplemental proof")
    root = base / ROOT
    originals = open_register(root / "readings", archive)
    rows = approved(originals, receipts, prior)
    titles = load(root / "missing", REGISTER)["proposed"]
    dates(titles, originals)
    base_fields = documents(rows, titles)
    papers = {p: reading(base_fields[p], r) for p, r in rows.items()}
    link(papers)
    checks = open_register(root / "positions", positions)
    require(checks["scope"] == EXTRA and checks["host"] == "quantitative" and checks["versions"] == VERSIONS
            and checks["archive"] == archive and checks["ledger"] == receipts and checks["examined"] == 4
            and not checks["provider_values_used"] and all(checks[k] == v for k, v in LOCKS.items())
            and not any(t["anchors"] or t["publisher"] == "earlier" for t in papers.values()),
            "Changed position proof or later legal name")
    visited = set()
    attach_positions(rows, checks["records"], papers, visited)
    require(visited == papers.keys(), "Incomplete supplementary verification")
    previous = {p: item for p in rows if (item := examine(rows[p], papers[p]))}
    grids = links.verify(base, september, EXTRA, [archive, receipts], originals, papers)
    return dict(records=papers, adjustments=previous, grids=grids, archive=archive, ledger=receipts, prior=prior,
                positions=positions, september=september, missing=REGISTER, candidates=CANDIDATES,
                provider_values_used=False, **LOCKS)


def all_september(base, fields, september):
    """Recover every previously verified control and every later September position using the frozen field set."""
    require(DIGEST.fullmatch(fields) and DIGEST.fullmatch(september), "Invalid field or September register")
    packet = load(base / ROOT / "fields", fields)
    papers = packet["records"]
    require(packet["titles"] == DATES and len(papers) == 12141 and packet["held"] == HELD_FIELDS
            and packet["sources"].keys() == packet["positions"].keys() == INVENTORY.keys()
            and not packet["provider_values_used"] and not packet["input_changes"], "Changed original register")
    controls = {**links.HELD, "additional": september}
    records = {}
    for group, key in controls.items():
        source = packet["sources"][group]
        raw = open_register(base / ROOT / "readings", source[0])
        require(group == "additional" or source == HELD_SOURCES[group], "Changed control sources")
        checked = links.verify(base, key, group, source, raw, papers)
        require(not records.keys() & checked.keys(), "Repeated original")
        records.update(checked)
    previous = {p: r for p, r in records.items() if r["cohort"] in HELD_SOURCES}
    require(pin(previous) == HELD_LINKS and records.keys() == {p for p, r in papers.items()
            if r["period"].endswith("0930")}, "Lost original control or September filing")
    return dict(records=records, fields=fields, sources=controls, previous=HELD_LINKS, first=links.PREFIX,
                provider_values_used=False, **LOCKS)


def report(base, september, *, fields=None, archive=None, receipts=None, prior=None, positions=None, save=False):
    title = [archive, receipts, prior, positions]
    require((fields and not any(title)) or (not fields and all(title)), "Supply one complete source group")
    if fields:
        group, result = ALL, all_september(base, fields, september)
        stats = links.counts(result["records"])
        stats["cohorts"] = Counter(r["cohort"] for r in result["records"].values())
    else:
        group, result = FOUR, supplement(base, archive, receipts, prior, positions, september)
        stats = dict(**counts(result["records"]), september=links.counts(result["grids"]),
                     adjustments=Counter(r["state"] for r in result["adjustments"].values()))
    key = pin(result)
    if save:
        require(persist(base / ROOT / group, result) == key, "Changed source-only check")
    return dict(proof=key, group=group, **stats, provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--september", required=True)
    for k in ("fields", "archive", "receipts", "prior", "positions"):
        cli.add_argument("--" + k)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
