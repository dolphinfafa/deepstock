"""Dated report manifests for the full remaining development comparative cohort. No financial values read."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from deepstock.data.store import write_json
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import observation
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_covers import NAMES
from scripts.cn_advanced_identity import previous
from scripts.capture_cn_comparative_cover import PAPER, RECEIPT
from scripts.capture_cn_comparative_documents import DATES, HELD, INVENTORY, LARGE, ROOT, check
from scripts.cn_comparative_day import DIRECTORY, supplement
from scripts.cn_comparative_titles import chronology
from scripts.cn_preceding_fields import EARLIER, READINGS
from scripts.cn_prior_sample import open_register
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_advanced_names import RECEIPTS as FIRST
from scripts.report_cn_preceding_names import RECEIPTS as LAST


SPELLINGS = {
    ("600123", PAPER): ("2016\u5e74\u7b2c\u4e09\u5b63\u5ea6\u62a5\u544a(\u4fee\u8ba2\u7248)", "20150930"),
    ("600328", "finalpage/2020-10-28/1208623293.PDF"): ("600328_2020\u5e74_\u4e09\u5b63\u5ea6\u62a5\u544a", "20200930"),
    ("600708", "finalpage/2020-10-31/1208663285.PDF"): ("2020\u5e74\u4e09\u5b63\u62a5\u5168\u6587", "20200930"),
    ("600810", "finalpage/2020-10-31/1208663385.PDF"): ("2020\u5e74\u7b2c\u4e09\u5b63\u62a5\u62a5\u544a", "20200930"),
    ("601118", "finalpage/2019-08-31/1206868640.PDF"): ("2019\u5e74\u7b2c\u4e00\u5b63\u5ea6\u62a5\u544a(\u5168\u6587)(2019\u5e748\u6708\u4fee\u8ba2)", "20190331"),
    ("603929", "finalpage/2020-10-30/1208649353.PDF"): ("2020\u5e74\u4e09\u5b63\u62a5\u5168\u6587", "20200930"),
}


def archived(base):
    known = previous(base)
    for area, readings in ((EARLIER, READINGS), (COVERS, FIRST), (NAMES, LAST)):
        for scope in ("previous", "additional"):
            key, proof = readings[scope]
            data = open_register(base / area / "readings", key)
            require(data["host"] == "quantitative" and pin(data["ledger"]) == proof, "Changed prior host")
            for path, row in data["ledger"].items():
                require(known.setdefault(path, row) == row, "Different original receipts")
    require(len(known) == 5242 and pin(known) == "1c00a804cd11582ab5f169c71b78bc7dfab18cad782b56baf816c50ccd88005d"
            and PAPER not in known, "Earlier quantitative receipts changed")
    known[PAPER] = RECEIPT
    return known


def ownership(base, titles):
    previous_host = archived(base)
    roots = [d.parent for d in sorted(base.glob("cn-*/pdf")) if d.parent != base / ROOT]
    files = {k: {} for k in ("server", "previous", "additional", "large")}
    proofs = {k: {} for k in ("server", "previous")}
    for path, (code, period, stamp, label, size) in sorted(titles.items()):
        require(path[10:20].replace("-", "") == stamp and label in {"unmarked", "cancelled", "revised", "qualified"},
                "Unknown title date or revision label")
        local = resolve(path, roots)
        if local:
            key = "server"
            proofs[key][path] = observation(*local)
            require(path not in previous_host or previous_host[path][0] == proofs[key][path][0],
                    "Conflicting archival originals")
        elif path in previous_host:
            key = "previous"
            proofs[key][path] = previous_host[path]
        else:
            key = "large" if path in LARGE else "additional"
        files[key][path] = [period, code, size]
    return files, proofs


def manifests(files):
    return {k: [len(group), sum(x[-1] for x in group.values()), pin(group)] for k, group in files.items()}


def counts(dates):
    rows = dates["records"]
    missing = {(r[0], d[0]) for r in rows for d in r[-1].values() if not d[4]}
    return dict(records=len(rows), pairs=dates["pairs"], months=dates["groups"], states=dates["states"],
                same_day=dates["same_day"], metadata=dates["metadata"], titles=dates["labels"],
                periods=len({(r[0], d[0]) for r in rows for d in r[-1].values()}),
                unseen=len(missing), issuers=len({c for c, _ in missing}))


def report(base, *, save=False):
    rows, terms, papers, _, _ = supplement(base)
    require(pin(papers) == DIRECTORY, "Inconsistent directory")
    dates = chronology(rows, terms, papers, SPELLINGS)
    require(pin(dates) == DATES and len(dates["reorganized"]) == 11
            and all(path in dates["titles"] for _, path in SPELLINGS), "Changed comparative chronology")
    files, proofs = ownership(base, dates["titles"])
    require(manifests(files) == INVENTORY and {k: pin(v) for k, v in proofs.items()} == HELD,
            "Unexpected prior ownership")
    for scope, group in files.items():
        check(group, scope)
    if save:
        root = base / ROOT
        require(persist(root / "dates", dates) == DATES, "Changed attachment dates")
        for scope, group in files.items():
            file = root / (scope + ".json")
            if not file.is_file():
                write_json(file, group)
            require(json.loads(file.read_bytes()) == group, "Changed public inventory")
    return dict(proof=DATES, directory=DIRECTORY, scopes=manifests(files), receipts=HELD,
                reorganized=len(dates["reorganized"]), **counts(dates), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
