"""Read the public statements on the original collection host and export only checks and digests."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import ADDITIONAL, EXISTING, PAPERS, check_inputs, descriptions, verify
from scripts.cn_prior_fields import count, document
from scripts.cn_prior_text import VERSIONS, cached, supplement
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_statement_evidence import require


def inputs(base, host):
    if host == "server":
        from scripts.report_cn_prior_inventory import FOLDER, retained

        source = json.loads((base / FOLDER / "manifests" / (EXISTING + ".json")).read_bytes())
        check_inputs(source, EXISTING)
        return source, retained(base), EXISTING
    require(host == "quantitative", "Choose the original collection host")
    root = base / PAPERS
    source = descriptions(root)
    return source, [root], ADDITIONAL


def receipt_time(meta):
    observed = {meta[k] for k in ("received_at", "captured", "seen") if meta.get(k)}
    require(len(observed) == 1, "Missing or conflicting public receipt clocks")
    timestamp, = observed
    require(datetime.fromisoformat(timestamp).tzinfo is not None, "No observation timezone")
    return timestamp


def verified_file(found, item, extra=False):
    file, sha = found
    require(item["source"] == sha and digest(file) == sha, "Source document changed")
    if not extra or not any(item["issues"].values()):
        return
    return supplement(file, item)


def read(base, host, folder, *, progress=False, refresh=False):
    source, stores, inputs_sha = inputs(base, host)
    if host == "quantitative":
        verify(base / PAPERS)
    return read_files(host, folder, source, stores, inputs_sha, document, progress, refresh)


def read_files(host, folder, source, stores, inputs_sha, reader, progress, refresh):
    ledger, texts, records, secondary = {}, {}, {}, {}
    for i, (p, (period, code, _)) in enumerate(sorted(source.items()), 1):
        found = resolve(p, stores)
        require(found is not None, "Missing original PDF")
        file, sha = found
        meta = json.loads(file.with_suffix(".json").read_bytes())
        ledger[p] = [sha, receipt_time(meta), meta["nbytes"]]
        item, proof = cached(file, sha, folder, refresh=refresh)
        texts[p] = proof
        records[p] = reader(item, code, period, proof)
        audit = verified_file(found, item, extra=True)
        if audit:
            if audit["outcome"] == "expanded":
                pages = audit.pop("pages")
                adjusted = dict(item, pages=dict(item["pages"], pypdf=pages), issues=dict(item["issues"], pypdf=[]))
                audit["reading"] = reader(adjusted, code, period, pin(adjusted))
            secondary[p] = audit
        if progress and (i == 1 or i % 100 == 0):
            print(json.dumps(dict(checked=i, total=len(source), legacy=len(secondary))), flush=True)
    return dict(ledger=ledger, records=records, secondary=secondary, host=host, source=inputs_sha,
                versions=VERSIONS, texts=pin(texts), strategy_input_approved=False, holdout_locked=True,
                returns_examined=False)


def expanded(packet):
    result = dict(packet["records"])
    for key, detail in packet["secondary"].items():
        if detail["outcome"] != "expanded":
            continue
        orig, extra = result[key], detail["reading"]
        require(not orig["complete"] and all(extra[k] == orig[k] for k in ("code", "period", "pages", "source", "pdfium")),
                "Supplement changed primary evidence")
        result[key] = extra
    return result


def summary(packet):
    return dict(original=count(packet["records"]), supplemental=count(expanded(packet)),
                statuses=Counter(r["outcome"] for r in packet["secondary"].values()),
                source=packet["source"], texts=packet["texts"], receipts=pin(packet["ledger"]),
                evidence=pin(packet), holdout_locked=True, strategy_input_approved=False)


def report(base, host, cache, *, save=False, progress=False, refresh=False):
    packet = read(base, host, cache, progress=progress, refresh=refresh)
    if save:
        persist(base / PAPERS / "readings", packet)
    return summary(packet)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--host", choices=("server", "quantitative"), required=True)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.host, args.cache, save=args.save, progress=args.progress,
                            refresh=args.refresh), sort_keys=True))
