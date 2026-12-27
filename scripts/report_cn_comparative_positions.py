"""Recheck all candidate income statement positions on the original collecting host."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts import cn_comparative_flow as flow
from scripts import cn_comparative_scope as scope
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import INVENTORY, ROOT, ledger, locations
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS, pin, require


def decision(page):
    """Keep every raw state. Treat an unresolved shared position as missing under the stricter check."""
    for prop in ("shared", "caution", "repeated"):
        require(type(page[prop]) is bool, "Missing status")
    require(page["certified"] in {None, "group", "mixed", "by_company"}
            and page["amounts"] in {"unverified", "unshared", "unclear", "same", "disagree", "mismatch"}
            and (bool(page["certified"]) == (page["amounts"] != "unverified"))
            and (not page["certified"] or page["shared"] == (page["amounts"] != "unshared")),
            "Inconsistent position check")
    if page["state"] == "solo":
        return "company_only"
    if not page["shared"]:
        return "unshared"
    if not page["certified"]:
        return "no_scope"
    return page["amounts"]


def combine(native, placed):
    require(native.keys() == placed.keys(), "Missing statement review")
    records = {}
    for path in sorted(native):
        reading, geometry = native[path], placed[path]
        results = geometry["pages"]
        statements = reading["statements"]
        require(geometry["record"] == pin(reading) and reading["source"] == geometry["source"]
                and [t["page"] for t in results] == sorted({r["page"] for r in statements})
                and 0 < len(results) <= geometry["inspected"] <= len(results) * 3,
                "Wrong source or statement pages")
        positions = []
        for t in results:
            n = t["page"]
            sources = [r for r in statements if r["page"] == n]
            require(all(t[k] == any(c[k] for c in sources) for k in ("shared", "caution"))
                    and t["state"] == flow.compare(*t["decisions"])
                    and all(t[k] == v for k, v in flow.qualify(t["scopes"], sources, reading["period"]).items()),
                    "Changed role or cross-reader status")
            positions.append([n, t["shared"], t["caution"], t["state"], t["certified"], t["repeated"], decision(t)])
        records[path] = dict(source=reading["source"], version=reading["reading"], observations=positions,
                             record=pin(reading), coordinates=pin(geometry))
    return records


def controls(record):
    positions = record["observations"]
    scope_blocked, signed_blocked = [], []
    for page, shared, caution, state, kind, repeated, result in positions:
        require(result in {"unshared", "company_only", "no_scope", "same", "unclear", "mismatch", "disagree"}
                and (kind is None or kind in {"group", "mixed", "by_company"})
                and type(shared) is type(caution) is type(repeated) is bool
                and (state == "solo") == (result == "company_only"), "Unknown physical result")
        if result == "company_only" or shared and not kind:
            scope_blocked.append(page)
        if result == "company_only" or shared and result != "same":
            signed_blocked.append(page)
    require(set(scope_blocked) <= set(signed_blocked), "Lost scope veto")
    return scope_blocked, signed_blocked


def measure(base, collection, cache, folder, reading, *, refresh=False, progress=False):
    require(collection in INVENTORY and DIGEST.fullmatch(reading), "Wrong population or digest")
    stores = locations(base, collection)
    source = open_register(base / ROOT / "readings", reading)
    require(source["ledger"] == ledger(base, collection), "Different host receipts")
    text = scope.review(base, collection, cache, reading, stores, progress=progress)
    files = text["records"]
    placed = flow.audit(files, stores, folder, refresh=refresh, progress=progress)
    result = dict(host=source["host"], archive=reading, scope=collection, versions=VERSIONS,
                  ledger=pin(source["ledger"]), examined=text["examined"], records=combine(files, placed),
                  text=pin(text), geometry=pin(placed), flags=scope.counts(files), layout=flow.summary(placed),
                  provider_values_used=False, returns_examined=False, **LOCKS)
    return result, text, placed


def summarize(result):
    files = result["records"]
    flags = [controls(r) for r in files.values()]
    decisions = Counter(p[-1] for file in files.values() for p in file["observations"])
    return dict(proof=pin(result), scope=result["scope"], examined=result["examined"], documents=len(files),
                original_flags=result["flags"], positions=result["layout"], decisions=decisions,
                scope_warnings=sum(bool(r[0]) for r in flags), signed_warnings=sum(bool(r[1]) for r in flags),
                provider_values_used=False, **LOCKS)


def report(base, collection, cache, folder, reading, *, save=False, refresh=False, progress=False):
    data, text, placed = measure(base, collection, cache, folder, reading, refresh=refresh, progress=progress)
    result = summarize(data)
    if save:
        full = dict(text=text, positions=placed, summary=result["proof"], provider_values_used=False, **LOCKS)
        persist(base / ROOT / "position-details", full)
        require(persist(base / ROOT / "positions", data) == result["proof"]
                and open_register(base / ROOT / "positions", result["proof"]) == data,
                "Changed position evidence")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("collection", choices=sorted(INVENTORY))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--reading", required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
