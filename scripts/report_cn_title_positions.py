"""Independently re-open the four pre-registered title candidates. Work offline on the original archive."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from scripts import cn_comparative_flow as flow
from scripts import cn_comparative_scope as scope
from scripts import report_cn_september_attribution as september
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import ROOT
from scripts.capture_cn_comparative_supplement import DEFAULT, EXTRA, ledger
from scripts.cn_comparative_fields import HELD_SOURCES
from scripts.cn_comparative_gaps import ADDITIONS, CANDIDATES, LOCKS, REGISTER, pin, require
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_comparative_positions import combine
from scripts.report_cn_comparative_segments import validate
from scripts.report_cn_prior_readings import expanded


def approved(packet, receipts, main):
    validate(packet, ADDITIONS)
    require(packet["candidates"] == CANDIDATES and packet["missing"] == REGISTER
            and packet["previous"] == {"additional": main, "large": HELD_SOURCES["large"][1]}
            and DIGEST.fullmatch(main) and DIGEST.fullmatch(receipts) and pin(packet["ledger"]) == receipts,
            "Different supplemental inputs or earlier receipts")
    result = expanded(packet)
    for path, r in result.items():
        require([r["period"], r["code"]] == ADDITIONS[path][:2] and r["source"] == packet["ledger"][path][0]
                and bool(r["physical"]) == r["complete"] and (not r["physical"]
                or r["physical"]["source"] == r["source"] and r["physical"]["proof"] == r["proof"]),
                "Unverified period or signed positions")
    return result


def verify(base, reading, receipts, cache, folder, *, refresh=False):
    require(DIGEST.fullmatch(reading), "Invalid supplemental proof")
    root = base / ROOT
    source = open_register(root / "readings", reading)
    original, previous = ledger(base)
    require(original == source["ledger"] and previous == source["previous"], "Different original files")
    files = approved(source, receipts, previous["additional"])
    stores = [root / EXTRA]
    text = scope.audit(source, cache, stores)
    layout = flow.audit(text, stores, folder / "scope-pages", refresh=refresh)
    evidence = dict(host=source["host"], scope=EXTRA, versions=VERSIONS, archive=reading, ledger=receipts,
                    examined=len(files), provider_values_used=False, returns_examined=False, **LOCKS)
    positions = dict(**evidence, records=combine(text, layout), text=pin(text), geometry=pin(layout),
                     flags=scope.counts(text), layout=flow.summary(layout))
    records = september.audit(EXTRA, source["records"], stores, cache, folder, refresh=refresh)
    require(records.keys() == {p for p, row in files.items() if row["period"].endswith("0930")},
            "Changed September coverage")
    for path, item in records.items():
        item["registered"] = pin(files[path])
        if files[path] != source["records"][path]:
            require(not source["records"][path]["complete"] and item["result"] == "incomplete",
                    "Substitution in native audit")
            item["result"] = "legacy"
    return positions, dict(**evidence, records=records)


def report(base, reading, receipts, cache, folder, *, refresh=False, save=False):
    pages, quarter = verify(base, reading, receipts, cache, folder, refresh=refresh)
    if save:
        for name, packet in [("positions", pages), ("september", quarter)]:
            require(persist(base / ROOT / name, packet) == pin(packet), "Different supplementary content")
    return dict(proof=pin(pages), september=pin(quarter), examined=pages["examined"], layout=pages["layout"],
                summaries=september.summarize(quarter["records"]), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--reading", required=True)
    cli.add_argument("--receipts", required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
