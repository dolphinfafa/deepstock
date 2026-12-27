"""Recheck fixed advance layouts on the collecting host. No provider comparison or new downloads."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import DOCUMENTS, FOLDER, claims, locations, observation
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_layout import evidence
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS, cached
from scripts.cn_public_reports import pin, resolve
from scripts.report_cn_statement_evidence import require

CORRECTED = {
    "server": ["5d83921a59bd0fb55f65eb9efe22c629fa7243b130327831d9745b90bf53965d",
               "21f6c5fd9d515e3ce3401101e91b4bea25fdfc1e92f82d867276902dfd4427e5"],
    "previous": ["a42b76d5fb9cafc3f1ed514d2f745360d6ed6e4e088f28b733b2510e256fc7da",
                 "8c2c9f7c2721632fa27d9d0ab2f373e3668054dd2450f1dda8db1d0a83f85f58"],
    "additional": ["e64e403be78644b2a4777f94173e91b30277e56ab3650e82aa548000f2d4e564",
                   "31520eab70b38c9b53175c6396f629b195ba2546c3b6b63965d87fde97e34015"],
}


def read(base, scope, cache, *, progress=False):
    host = "server" if scope == "server" else "quantitative"
    proof, ledger = CORRECTED[scope]
    current = open_register(base / FOLDER / "readings", proof)
    expected = claims(base, scope)
    require(current["source"] == DOCUMENTS[scope][-1] and current["host"] == host
            and pin(current["ledger"]) == ledger and current["versions"] == VERSIONS
            and expected.keys() == current["records"].keys() == current["ledger"].keys() and not current["secondary"],
            "Wrong first document population")
    records = {}
    roots = locations(base, scope)
    for i, (path, item) in enumerate(sorted(current["records"].items()), 1):
        entry = resolve(path, roots)
        require(entry and observation(*entry) == current["ledger"][path] and entry[1] == item["source"]
                and expected[path][:2] == [item["period"], item["code"]], "Different document or ledger")
        if item["status"] == "notice":
            records[path] = dict(source=item["source"], proof=item["proof"], notice=True)
        else:
            data, key = cached(*entry, cache)
            require(key == item["proof"], "Different native text")
            records[path] = evidence(data, item)
        if progress and (i == 1 or i % 250 == 0 or i == len(expected)):
            print(json.dumps(dict(scope=scope, processed=i, total=len(expected))), flush=True)
    return dict(host=host, records=records, ledger=current["ledger"], versions=VERSIONS, source=proof,
                secondary={}, texts=pin({p: v["proof"] for p, v in records.items()}),
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


def summary(records):
    full = [v for v in records.values() if not v.get("notice")]
    hits = [v for v in full if v["common"]]
    new = [v for v in hits if not v["control"]]
    checked = [v["quarter"] for v in full if v["quarter"]]
    return dict(documents=len(records), periodic=len(full), shared=len(hits), additional=len(new),
                layouts=Counter(c[1] for v in new for c in v["common"]),
                repeated=sum(len({c[0] for c in v["common"]}) > 1 for v in hits),
                current_conflicts=sum(v["conflict"] for v in full),
                prior_conflicts=sum(v["prior_conflict"] for v in full),
                differences=Counter(v["distance"] for v in checked),
                opposite=sum(v["opposite"] for v in checked), zero=sum(v["zero"] for v in checked))


def report(base, scope, cache, *, progress=False, save=False):
    packet = read(base, scope, cache, progress=progress)
    if save:
        persist(base / FOLDER / "layouts", packet)
    return dict(proof=pin(packet), scope=scope, **summary(packet["records"]),
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(DOCUMENTS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
