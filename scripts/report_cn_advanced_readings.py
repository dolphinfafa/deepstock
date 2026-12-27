"""Use two independent native readers on public C1 advance filings, with notices kept separate."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import DOCUMENTS, FOLDER, NOTES, claims, locations, verify
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_prior_annual_fields import document as annual
from scripts.cn_prior_fields import document as interim
from scripts.cn_public_reports import pin, resolve
from scripts.report_cn_prior_readings import expanded, read_files
from scripts.report_cn_statement_evidence import require


def notice(path):
    return path.split("/")[-1].split(".")[0] in NOTES


def flagged(schedule, stores):
    files = set()
    for name in schedule:
        if notice(name):
            found = resolve(name, stores)
            require(found is not None, "Missing supplementary evidence")
            files.add(found[1])
    return files


def reader(excluded, *, first_pass=False):
    def fields(item, code, period, proof):
        if item["source"] in excluded:
            sizes = [len(item["pages"][k]) for k in ("pdfium", "pypdf")]
            ok = sizes[0] == sizes[1] > 0 and not any(item["issues"].values())
            return dict(code=code, period=period, source=item["source"], proof=proof, status="notice", name=None,
                        pages=sizes[0], errors=item["issues"], complete=ok, pdfium={}, pypdf={}, common=[], conflict=[])
        if first_pass and period[4:] == "1231":
            return annual(item, code, period, proof, first_pass=True)
        read = annual if period[4:] == "1231" else interim
        return read(item, code, period, proof)
    return fields


def measure(base, scope, cache, *, progress=False, refresh=False, first_pass=False):
    schedule = claims(base, scope)
    stores = locations(base, scope)
    manifest = verify(base, scope)
    host = "server" if scope == "server" else "quantitative"
    excluded = flagged(schedule, stores)
    sample = read_files(host, cache, schedule, stores, DOCUMENTS[scope][-1],
                        reader(excluded, first_pass=first_pass), progress, refresh)
    require(sample["records"].keys() == schedule.keys() and pin(sample["ledger"]) == manifest["proof"]
            and all((r["status"] == "notice") == notice(p) for p, r in sample["records"].items()),
            "Different local evidence or supplemental identities")
    return sample


def summary(records):
    public = [r for r in records.values() if r["status"] != "notice"]
    return dict(documents=len(records), full=len(public), notices=len(records) - len(public),
                periods=Counter(r["period"][4:] for r in public), pages=sum(r["pages"] for r in records.values()),
                issues=sum(not r["complete"] for r in public), status=Counter(r["status"] for r in public),
                shared=sum(bool(r["common"]) for r in public), conflicting=sum(any(r["conflict"]) for r in public),
                annual_matches=sum(r.get("balanced", False) for r in public))


def report(base, scope, cache, *, save=False, progress=False, refresh=False, first_pass=False):
    data = measure(base, scope, cache, progress=progress, refresh=refresh, first_pass=first_pass)
    key = pin(data)
    result = dict(proof=key, host=data["host"], ledger=pin(data["ledger"]), source=data["source"], texts=data["texts"],
                  initial=summary(data["records"]), supplemental=summary(expanded(data)),
                  holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)
    if save:
        require(persist(base / FOLDER / "readings", data) == key, "Different native readings")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(DOCUMENTS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    cli.add_argument("--first-pass", action="store_true", help="Reproduce the archived pre-correction comparison")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
