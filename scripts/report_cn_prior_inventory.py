"""Bind the development directory to the exact earlier and current public filings without any strategy output."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
import gzip
import json
from pathlib import Path

from deepstock.data.store import write_json
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_prior_documents import ADDITIONAL, EXISTING, check_inputs
from scripts.cn_contemporary_directory import FOLDER as ANCHORS
from scripts.cn_issuer_directory import metadata
from scripts.cn_prior_directory import FOLDER, directories, fetch_page, queue
from scripts.cn_public_reports import resolve
from scripts.report_cn_component_catalog import DOCUMENTS, fits, roots
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import check_entry, naming
from scripts.report_cn_statement_evidence import require

PAGES = "29afafacc48ab52851643a9970b32f93a6c05ba20ac1618ec3029a3ed9de77d0"
HISTORICAL = "54ef9fa0b7643dd474b44c46744b4af5b5bcd09d71fd03badd664930195e3442"
DIRECTORY = "4605c2be9121e1602ff766fbef01f2a79e2223c11320b2aace49fa17d918db21"
INVENTORY = "1949cbf710c6446b27d5d66c1d3612f4b42a1898261721e1154ec05e2fe3d069"
EXTRA_PAGES = "3ef8b33996d4cc833ac1e185ca70047b2a6e87c4b697f3e2b802f050560083a5"
EXCEPTIONS = {
    "59839495.PDF": ("000156", "20110819", "20110331", "audit"),
    "1200309824.PDF": ("600217", "20141018", "20140630", "audit"),
    "1207271573.PDF": ("600677", "20200121", "20190930", "combined"),
    "1207271585.PDF": ("600677", "20200121", "20190930", "correction"),
    "63423827.PDF": ("600691", "20131228", "20130930", "rectification"),
}


def supplements(base, papers):
    from scripts.report_cn_issue_directory import params as unfiltered
    from scripts.cn_issuer_directory import inspect
    proofs, uploads = {}, {}
    for c, d in sorted({(code, day) for code, day, *_ in EXCEPTIONS.values()}):
        day = date.fromisoformat(d).isoformat()
        orgs = {str(r[5]) for r in papers[c]}
        require(len(orgs) == 1, "Different historical issuer")
        org = orgs.pop()
        pages = {}
        for i in range(1, 9):
            args = unfiltered("", day, day, i, c + "," + org)
            path, version = fetch_page(base / FOLDER / "additional", args, None)
            pages[i] = (args, org, path, version)
            n = json.loads(gzip.decompress(path.read_bytes()))["totalAnnouncement"]
            require(0 <= n <= 240, "Unexpected number of supplements")
            if n <= i * 30:
                break
        entries, refs = inspect({(c, day + "~" + day, ""): pages}, c, d, d, "")
        proofs.update(refs)
        for r in entries:
            name = r[1].split("/")[-1]
            if name in EXCEPTIONS:
                code, day_stamp, period, category = EXCEPTIONS[name]
                require(c == code and d == day_stamp and name not in uploads, "Wrong supplementary issuer")
                uploads[name] = (period, r)
    require(pin(proofs) == EXTRA_PAGES and uploads.keys() == EXCEPTIONS.keys(), "Different additional publications")
    return {r[1]: [p, r] for p, r in uploads.values()}


def selected(rows, papers):
    requests, lookup, related = defaultdict(set), {}, defaultdict(list)
    for code, prior, then, _, comp, token, cut, _, current, now, _ in rows:
        for term, p, d in (("prior", prior, then), ("comparison", current, comp), ("current", current, now)):
            requests[code[:6], p].add((term, d, cut, token == "?"))
    for (c, p), uses in sorted(requests.items()):
        limit = max(t[2] for t in uses)
        for entry in papers[c]:
            if metadata(entry[:4]):
                continue
            day = check_entry(entry[:4], c)
            if not p < day < limit or not fits(entry, p):
                continue
            require(lookup.setdefault(entry[1], [p, entry]) == [p, entry], "Conflicting filing period")
            related[c, p].append(entry)
    return requests, lookup, related


def retained(base):
    return [base / DOCUMENTS, *roots(base), base / ANCHORS]


def inventory(base, lookup, requests):
    local = retained(base)
    store = {}
    for path, (p, entry) in sorted(lookup.items()):
        found = resolve(path, local)
        tags = requests[entry[0], p]
        require(tags and entry[1] == path, "Unrequested filing")
        cohort = "amb" if any(t[3] for t in tags) else "flip"
        term = "current" if any(t[0] == "current" for t in tags) else "prior"
        store[path] = [cohort, term, p, entry[0], entry[4], found[1] if found else None]
    return store


def directory(base):
    papers, summary = directories(base)
    require(summary["pages"] == PAGES and summary["additional"] == HISTORICAL
            and pin(papers) == DIRECTORY and len(papers) == 225, "Different public directory")
    requests, lookup, related = selected(queue(base), papers)
    require(len(lookup) == 926 and len(requests) == len(related) == 877 and requests.keys() == related.keys(),
            "Changed issuer-period inventory")
    missing = set()
    for (c, period), records in requests.items():
        for role, day, *_ in records:
            if not any(check_entry(r[:4], c) == day for r in related[c, period]):
                missing.add((c, period, day, role))
    extra = supplements(base, papers)
    require(len(missing) == 5 and {(c, p, d) for c, p, d, _ in missing} == {
        (c, p, d) for c, d, p, _ in EXCEPTIONS.values()
    } and not extra.keys() & lookup.keys(), "Scope of separate audit documents changed")
    lookup.update(extra)
    storage = inventory(base, lookup, requests)
    require(pin(storage) == INVENTORY, "Different original inventory")
    return lookup, storage, summary


def split(storage):
    old = {k: v[2:5] for k, v in storage.items() if v[-1]}
    new = {k: v[2:5] for k, v in storage.items() if not v[-1]}
    check_inputs(old, EXISTING)
    check_inputs(new)
    return old, new


def report(base=DEFAULT.parent, save=False):
    lookup, storage, summary = directory(base)
    old, new = split(storage)
    if save:
        for version, data in ((EXISTING, old), (ADDITIONAL, new)):
            output = base / FOLDER / "manifests" / (version + ".json")
            if not output.exists():
                write_json(output, data)
            require(pin(json.loads(output.read_bytes())) == version, "Different public document descriptions")
    titles = Counter(naming(entry) for path, (_, entry) in lookup.items() if path.split("/")[-1] not in EXCEPTIONS)
    return dict(historical=summary, inventory=INVENTORY, unfiltered=EXTRA_PAGES, titles=titles, existing=len(old),
                new=len(new), kb=sum(v[-1] for v in new.values()), additional=ADDITIONAL, retained=EXISTING,
                strategy_input_approved=False, holdout_locked=True, returns_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, args.save), sort_keys=True))
