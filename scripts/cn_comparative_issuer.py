"""Complete the dated issuer search for the 650 eligible name-only C1 reports. No amounts or outcomes."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts import cn_advanced_identity as advanced
from scripts import cn_preceding_identity as preceding
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_directory import API, ordinal, ranges
from scripts.cn_comparative_directory import ROOT, verify
from scripts.cn_comparative_gaps import LOCKS, load, pin, require
from scripts.cn_comparative_retained import ARCHIVE, SPECIAL, archives
from scripts.cn_contemporary_directory import classify, earlier, start
from scripts.report_cn_interim_comparisons import check_entry


AREA = "cn-comparative-identity-20261227"
RETAINED = "f9323bda0bae7bb99f51885bf2fd4e7c60cde062e3573fe086d32323264d97a7"
FIELDS = "a36da68f67bfc03742ee31551950524fb0493da2c88a9e8678d6adb031c29481"
BEFORE = "d2593562806f751a9d8f67b3e295a665b3b5ccc9b2a69f0ab1652c064b852399"
ORIGINS = (*advanced.ORIGINS, advanced.COVERS, preceding.EARLIER, preceding.NAMES,
           "cn-missing-chronology-20261227", ROOT + "/day-index", ROOT)
MAX_PAGES = 512


def extend(known, days, listings, wanted, found, spans):
    for _, code, first, last in spans:
        require(code in wanted and "20100101" <= first <= last <= "20201231", "Unexpected retained span")
        days[code].update(wanted[code].intersection(range(ordinal(first), ordinal(last) + 1)))
    for code, entries in found.items():
        for path, row in entries.items():
            require(row[1] == path and row[5] == known[code] and ordinal(check_entry(row[:4], code)) in days[code]
                    and listings[code].setdefault(path, row) == row, "Changed retained issuer or document")
    return [[code, a, b] for code in sorted(wanted) for a, b in ranges(wanted[code] - days[code])]


def plan(base):
    retained = load(base / ROOT / "retained-identity", RETAINED)
    require(retained["fields"] == FIELDS and not retained["provider_values_used"]
            and not retained["input_changes"] and retained["earlier"] == ARCHIVE, "Changed earlier research")
    known, days, listings, catalog, covers, meta = archives(base)
    require(pin(meta) == ARCHIVE, "Changed retained issuers")
    people = {}
    for path, row in sorted(retained["subjects"].items()):
        if "choices" not in row:
            require(row["result"] in ("marked", "transition"), "Unexpected subject exclusion")
            continue
        code = row["code"]
        require(code not in SPECIAL and row["title"] == "unmarked", "Ineligible issuer")
        people[path] = dict(code=code, period=row["period"], day=row["day"], organization=known[code])
    needed, orgs = advanced.target_days(people)
    previous = sum(len(needed[c] - days[c]) for c in needed)
    found, receipts, spans, _ = advanced.schedule(base, people, origins=ORIGINS)
    gaps = extend(known, days, listings, needed, found, spans)
    stats = dict(hashes=[pin(r) for r in (people, found, receipts, spans, gaps)], active=len(people),
                 companies=len(orgs), held_pages=len(receipts), held=len(spans), missing=len(gaps),
                 absent=sum(ordinal(b) - ordinal(a) + 1 for _, a, b in gaps), previous=previous,
                 wanted=sum(map(len, needed.values())), combined=sum(map(len, listings.values())))
    require(pin(stats) == BEFORE and len(gaps) <= MAX_PAGES, "Unregistered additional issuer windows")
    return people, known, days, listings, catalog, covers, gaps, stats


def select(people, days, listings):
    chosen, candidates = {}, {}
    for path, item in sorted(people.items()):
        code, stamp = item["code"], item["day"]
        require(code not in SPECIAL and set(range(ordinal(start(stamp)), ordinal(stamp))) <= days[code],
                "Incomplete or ineligible issuer window")
        before = []
        for p, entry in sorted(listings[code].items()):
            label = classify(entry)
            if label:
                issued = check_entry(entry[:4], code)
                if start(stamp) <= issued < stamp and label[0] < min(item["period"], issued):
                    before.append(entry)
        chosen[path] = earlier(item, before)
        for r in chosen[path]["chosen"]:
            require(r["path"] != path and candidates.setdefault(r["path"], r) == r, "Competing cover")
    return chosen, candidates


def directory(base, client=None, *, progress=False):
    people, known, days, listings, catalog, covers, gaps, stats = plan(base)
    top = base / AREA
    require(not (top / "refused.json").exists(), "Review prior refusal")
    receipts = {}
    for i, (code, first, last) in enumerate(gaps, 1):
        interval = set(range(ordinal(first), ordinal(last) + 1))
        require(interval and interval.isdisjoint(days[code]), "Unnecessary issuer request")
        rows, hashes = advanced.history(top, code, known[code], first, last, client)
        require(not receipts.keys() & hashes.keys() and all(r[5] == known[code] for r in rows),
                "Repeated request or changed historical issuer")
        receipts.update(hashes)
        advanced.include(listings[code], rows, interval)
        days[code].update(interval)
        if progress and (i == 1 or i % 25 == 0 or i == len(gaps)):
            print(json.dumps(dict(complete=i, pages=len(receipts))), flush=True)
    choices, selected = select(people, days, listings)
    for p in selected.keys() & catalog.keys():
        require(catalog[p] == selected[p], "Changed retained issuer cover")
    record = dict(before=BEFORE, earlier=RETAINED, people=pin(people), pages=receipts, gaps=gaps,
                  listings=pin(listings), choices=choices, selected=selected, provider_values_used=False, **LOCKS)
    return record, stats, (known, days, listings, catalog, covers)


def request_budget(top):
    count = len(list((top / "directory").glob("*.json.gz")))

    def limit(request):
        nonlocal count
        require(count < MAX_PAGES and request.method == "POST" and str(request.url) == API
                and shutil.disk_usage(top).free > 12 * 2**30 + 2**23, "Directory scope or local limit")
        count += 1

    return limit


def report(base, *, fetch=False, save=False, progress=False):
    top = base / AREA
    if fetch:
        top.mkdir(parents=True, exist_ok=True)
        with _command_lock(top, "directory") as acquired:
            require(acquired, "Parallel issuer search")
            hooks = {"request": [request_budget(top)], "response": [lambda response: verify(top, response)]}
            with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
                record, stats, _ = directory(base, client, progress=progress)
    else:
        record, stats, _ = directory(base, progress=progress)
    key = pin(record)
    if save:
        require(persist(top / "selected", record) == key and load(top / "selected", key) == record,
                "Different registered selection")
    rows = record["selected"]
    return dict(proof=key, pages=len(record["pages"]), paths=len(rows), selected=pin(rows), before=stats,
                summaries=sum(v["role"] == "summary" for v in rows.values()),
                warned=sum(bool(v["warnings"]) for v in record["choices"].values()),
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
