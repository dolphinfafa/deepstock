"""Check earlier issuer covers using the first ten pages of each original on the collecting host."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import (
    A_EXISTING, A_REUSE, ANCHORS, PAPERS, YEARS, check_inputs, descriptions, verify,
)
from scripts.cn_contemporary_covers import identify
from scripts.cn_prior_fields import company
from scripts.cn_prior_text import VERSIONS, extract
from scripts.cn_public_reports import resolve
from scripts.report_cn_contemporary_identity import PRINTED, summary_title
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_readings import receipt_time
from scripts.report_cn_statement_evidence import require


def inspect(data, code, period):
    readers = [data["pages"][k] for k in ("pdfium", "pypdf")]
    require(data["readers"] == VERSIONS and max(map(len, readers)) <= 10, "Wrong cover reader")
    a, b = [identify(p, code, period) if p else {} for p in readers]
    status, name = company(a, b)
    complete = len(readers[0]) == len(readers[1]) > 0 and not any(data["issues"].values())
    titles = [summary_title(p, period) for p in readers]
    form = "summary" if all(titles) else "ambiguous" if any(titles) else "full"
    printed = status == "direct" and all(not r["doubled"] and r["printed"] in PRINTED for r in (a, b))
    return dict(code=code, period=period, issues=data["issues"], pages=list(map(len, readers)),
                proof=pin(data), name=name, status=status, complete=complete, printed=printed,
                pdfium=a, pypdf=b, form=form)


def inputs(base, host):
    root = base / ANCHORS
    if host == "server":
        from scripts.report_cn_prior_inventory import retained
        key, roots = A_EXISTING, retained(base)
        extra = {}
    else:
        require(host == "quantitative", "Choose a collection host")
        key, roots = A_REUSE, [base / PAPERS, base / YEARS]
        verify(root, anchors=True)
        extra = descriptions(root, anchors=True)
    files = json.loads((root / "manifests" / (key + ".json")).read_bytes())
    check_inputs(files, key)
    require(not files.keys() & extra.keys(), "Repeated earlier path")
    return files, roots, extra, key


def read(base, host, progress=False):
    files, roots, new, key = inputs(base, host)
    evidence, ledger = {}, {}
    for i, (path, (period, code, _)) in enumerate(sorted({**files, **new}.items()), 1):
        source = resolve(path, roots if path in files else [base / ANCHORS])
        require(source, "Missing earlier identity evidence")
        file, sha = source
        meta = json.loads(file.with_suffix(".json").read_bytes())
        data = extract(file, limit=10)
        require(digest(file) == sha, "Changed identity receipt")
        evidence[path] = inspect(data, code, period)
        ledger[path] = [sha, receipt_time(meta), meta["nbytes"]]
        if progress and (i == 1 or i % 50 == 0):
            print(json.dumps(dict(processed=i, total=len(files)+len(new))), flush=True)
    return dict(ledger=ledger, records=evidence, secondary={}, host=host, source=key, versions=VERSIONS,
                texts=pin({p: a["proof"] for p, a in evidence.items()}), strategy_input_approved=False,
                holdout_locked=True, returns_examined=False)


def report(base, host, *, save=False, progress=False):
    data = read(base, host, progress)
    if save:
        persist(base / ANCHORS / "readings", data)
    records = list(data["records"].values())
    return dict(evidence=pin(data), receipts=pin(data["ledger"]), files=len(records),
                pages=sum(v["pages"][0] for v in records),
                explicit=sum(v["printed"] and v["complete"] for v in records),
                forms=Counter(v["form"] for v in records), status=Counter(v["status"] for v in records),
                holdout_locked=True, strategy_input_approved=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--host", choices=("server", "quantitative"), required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.host, save=args.save, progress=args.progress), sort_keys=True))
