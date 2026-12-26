"""Replay literal page checks for the thirteen other comparisons. Human column labels remain separate."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import re
import unicodedata

from deepstock.data.store import ROOT
from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import PAPERS
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import cached, supplement
from scripts.cn_public_reports import resolve
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_prior_matches import PROOFS
from scripts.report_cn_statement_evidence import require

PAGES = ROOT / "docs/research/cn-prior-comparison-pages-20261227.csv"
CELLS = "898cd6a4c3426baba677de7d2fd434b40a76a3c75d81f7093b2bb4ef1b032fcc"
PREFIX = "https://static.cninfo.com.cn/"
PRECISION = {"fen": 2, "yuan": 0, "milliyuan": 3}
LITERAL = re.compile(r"(?<![\d.,(+-])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d{2,3})?(?![\d.,%])")


def sheet(path=PAGES):
    require(text_sha256(path) == CELLS, "Changed manually reviewed locations")
    with path.open(encoding="ascii", newline="") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == 49 and len({r["source"] for r in rows}) == 28
            and len({(r["code"], r["period"]) for r in rows}) == 13, "Different remaining cases")
    for row in rows:
        require(row["source"].startswith(PREFIX + "finalpage/") and re.fullmatch(r"-?\d+(\.\d{2,3})?", row["value"])
                and -Decimal(row["value"]).as_tuple().exponent == PRECISION[row["unit"]],
                "Unexpected public amount or scale")
    return rows


def occurrences(page, value):
    text = unicodedata.normalize("NFKC", page).replace("\u2212", "-")
    hits = []
    for match in LITERAL.finditer(text):
        before = text[:match.start()].rstrip()
        if before.endswith(("+", "-", "(", "\u2014", "\u2013")):
            continue
        if match.group().replace(",", "") == value:
            hits.append(match.start())
    return hits


def verify(base, folder, rows, host):
    proof, _, receipts = PROOFS[host]
    packet = open_register(base / PAPERS / "readings", proof)
    require(packet["host"] == host and pin(packet["ledger"]) == receipts, "Different native receipt inventory")
    if host == "server":
        from scripts.report_cn_prior_inventory import retained
        roots = retained(base)
    else:
        roots = [base / PAPERS]
    readings, result = {}, {}
    for i, cell in enumerate(rows):
        path = cell["source"].removeprefix(PREFIX)
        if path not in packet["records"]:
            continue
        original = packet["records"][path]
        if path not in readings:
            file, version = resolve(path, roots)
            doc, check = cached(file, version, folder)
            require(check == original["proof"] and version == original["source"] == packet["ledger"][path][0],
                    "Different manual page source")
            if not original["complete"]:
                recorded = packet["secondary"][path]
                extra = supplement(file, doc)
                require(extra and extra["outcome"] == recorded["outcome"] == "expanded"
                        and extra["proof"] == recorded["proof"], "Changed legacy page expansion")
                doc = dict(doc, pages=dict(doc["pages"], pypdf=extra["pages"]),
                           issues=dict(doc["issues"], pypdf=[]))
                require(recorded["reading"]["complete"] and pin(doc) == recorded["reading"]["proof"],
                        "Unverified supplemental text")
            require(not any(doc["issues"].values()), "Unreadable page set")
            readings[path] = doc["pages"]
        expected = cell["period"] if cell["stage"].endswith("prior") else str(int(cell["period"]) + 10000)
        pg = int(cell["page"])
        require(expected == original["period"] and cell["code"] == original["code"]
                and 0 < pg <= original["pages"], "Different historical period or physical page")
        hits = {key: occurrences(pages[pg-1], cell["value"]) for key, pages in readings[path].items()}
        result[str(i)] = dict(hits=hits, readings=sum(bool(v) for v in hits.values()),
                              path=path, page=pg, digest=original["source"])
    return dict(host=host, evidence=proof, sheet=CELLS, records=result, strategy_input_approved=False,
                returns_examined=False, holdout_locked=True)


def report(base, folder, host, path=PAGES, *, save=False):
    packet = verify(base, folder, sheet(path), host)
    if save:
        from scripts.audit_cn_statement_timeline import persist
        persist(base / PAPERS / "pages", packet)
    return dict(cells=len(packet["records"]), proof=pin(packet), strategy_input_approved=False, holdout_locked=True,
                readings=Counter(v["readings"] for v in packet["records"].values()),
                unresolved=[int(k) for k, v in packet["records"].items() if v["readings"] < 2])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--host", choices=("server", "quantitative"), required=True)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.cache, args.host, save=args.save), sort_keys=True))
