"""Verify the unfiltered dated issuer pages for outstanding C1 timing questions."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
import shutil

import httpx

from scripts.cn_public_reports import resolve
from scripts.capture_cn_advanced_documents import Bounded, observation, retrieve
from scripts.report_cn_issuer_notice_files import EACH, LIMIT, size
from scripts.cn_monthly_minute_source import BASE, SAFETY
from scripts.cn_prior_directory import seeds
from scripts.report_cn_issuer_notice_directory import (
    Directory, _command_lock, page_result, params, persist, pin, read_page, refusal, require, write_json,
)
from scripts.report_cn_monthly_halt_edge_times import PROOF as TIMES, ROOT as SOURCE, load


ROOT = "cn-monthly-halt-continuations-20261228"
ORGS = "54fae44b13a8de334bc31c962eddc6fac2a238471a2c0914d4126d6cebdaec71"
PRIOR = "1ff717320816b6712461bfde5131e46866799bf6ae07c2f063855e9b869ac5b0"
RETURNS = {("000033", "20121205"): "20121219", ("002260", "20130401"): "20130423",
           ("600086", "20130401"): "20130408", ("002089", "20130806"): "20130812"}
PLAN = "5bb8af673ee644b48f6c4bd194aace6697f6392a0c9b80f21f99e388d7d5c072"
QUERIES = "362008e7d6da1d39442dc9869e9b4ab5b320db5b98dc9ba0b49fb2d8cb629281"
PROOF = "fe54c64071b7d50914c707b4118a34924954c6ad262598daa21d522a34cf18bb"


def spans(rows, orgs):
    queries = []
    for code, stamp in sorted(rows):
        start = date.fromisoformat(stamp)-timedelta(days=3)
        last = date.fromisoformat(RETURNS.get((code, stamp), stamp))+timedelta(days=2)
        first, end = start.strftime("%Y%m%d"), last.strftime("%Y%m%d")
        require(code in orgs and "20100101" <= first < stamp < end <= "20201231", "Out of scope issuer date")
        if queries and queries[-1][0] == code and first <= queries[-1][3]:
            queries[-1][3] = max(end, queries[-1][3])
        else:
            queries.append([code, orgs[code], first, end])
    return queries


def selection(base):
    earlier = load(base / SOURCE / "edge-times", TIMES)
    rows = {(r["symbol"][:6], r["day"]): pin(r) for r in earlier["records"]
            if not r["periods"] and r["assessment"] != "conflict"}
    known, version = seeds(base, {k[0] for k in rows})
    require(version == PRIOR and pin(known) == ORGS and len(set(known.values())) == len(known) == 19 and
            len(rows) == 26 and RETURNS.keys() <= rows.keys(), "Changed issuer selection")
    return dict(inputs=[TIMES, PRIOR, ORGS], dates=[[s, d, rows[s, d]] for s, d in sorted(rows)],
                queries=spans(rows, known))


def scan(root, queries, client=None):
    require(pin(queries) == QUERIES and not (root / "refused.json").exists(), "Different request plan or refusal")
    ledger, records, count = {}, {}, []
    for subject in queries:
        total, ordered = None, []
        for i in (1, 2):
            request = params(*subject, i)
            key = pin(request)
            require(key not in ledger and len(ledger) < 40, "Repeated or additional request")
            reader = Directory(client, request, 2**22) if client is not None else None
            data, version = read_page(root, request, reader)
            total, visible = page_result(data, subject, i, total)
            require(total <= 60, "Unexpected issuer count")
            ledger[key] = version
            for row in visible:
                require(row[1] not in records, "Repeated original")
                records[row[1]] = row
                ordered.append(row[1])
            if len(ordered) == total:
                break
        require(len(ordered) == total, "Missing document")
        count.append(ordered)
    return dict(host="quantitative", inputs=[PLAN, QUERIES], receipts=ledger, records=records, groups=count,
                **SAFETY)


def acquire(base, queries, plan):
    require(plan == PLAN and pin(queries) == QUERIES, "Changed public directory plan")
    root = base / ROOT
    with _command_lock(root, "notices") as acquired:
        require(acquired, "Concurrent notice collection")
        target = root / "queries.json"
        if not target.exists():
            write_json(target, queries)
        require(json.loads(target.read_bytes()) == queries, "Changed retained scope")
        with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as client:
            original = scan(root, queries, client)
        require(scan(root, queries) == original, "Changed stored response")
        return original


CHOSEN = "0c7b500173192619c842799c758ac6966f3c437dd1a6c55211758807197eb6a8"
HELD = "35a7dc636cc363c33796adf483cec2f7f8105ad4a09c322f21c35790edf282c7"
NAMES = set((
    "60599698 60618073 60806069 60811577 60942757 60950840 60950844 60951196 60961195 "
    "60961205 61057863 61073963 61073964 61217509 61230351 61353388 61358538 61358856 "
    "61359014 61359021 61359022 61359061 61359192 61364469 61876093 61897932 61924872 "
    "62311183 62312418 62312419 62331623 62331624 62331626 62340439 62370305 62403115 "
    "62912835 62924725 62924727 62924729 62924730 62924736 "
).split())
NEW = set((
    "61073963 61897932 61924872 62312418 62331623 62331624 62331626 62340439 62370305 "
    "62403115 62924725 62924727 62924729 62924730 62924736 "
).split())
FILES = "3ddc46bae02fdeaee0d333daeaf5488e03019467a1e2fa9ec6f34a1dbbe9128b"
DOCS = "520422d31724856a8343591d53925d3474b2dc247942503a875b45c0c571a256"


def subset(doc):
    require(pin(doc) == PROOF and len(doc["records"]) == 133 and len(doc["receipts"]) == 25, "Wrong inventory")
    selected = {p: v for p, v in doc["records"].items() if Path(p).stem in NAMES}
    require(len(selected) == len(NAMES) == 42 and all(r[-1] == "dated" for r in selected.values())
            and pin(selected) == CHOSEN and len(NEW) == 15 and NEW < NAMES, "Different historical path")
    return selected


def additional(base):
    listings = scan(base / ROOT, json.loads((base / ROOT / "queries.json").read_bytes()))
    require(pin(listings) == PROOF, "Directory contents changed")
    return {p: r for p, r in subset(listings).items() if Path(p).stem in NEW}


def receipts(root, files, client=None):
    require(pin(files) == FILES and not (root / "refused.json").exists(), "Different scope or earlier refusal")
    note = root / "ledger.json"
    data = {p: observation(*r) for p in sorted(files) if (r := resolve(p, [root]))}
    total = size(data)
    for p in sorted(files):
        if p not in data:
            require(client is not None and not note.exists(), "No incomplete or automatic collection")
            maximum = min(EACH, LIMIT - total, shutil.disk_usage(root).free - 12 * 2**30 - 2**22)
            require(maximum > 0, "Insufficient capacity")
            data[p] = observation(*retrieve(Bounded(client, maximum), p, root))
            total = size(data)
    if client is not None and not note.exists():
        write_json(note, data)
    require(note.exists() and json.loads(note.read_bytes()) == data, "New receipt version")
    return data


def documents(base, *, confirmed=None):
    root = base / ROOT
    files = additional(base)
    require(pin(files) == FILES, "Unverified document set")
    if confirmed is not None:
        require(confirmed == (PROOF, CHOSEN, FILES), "Disclosure scope changed")
        with _command_lock(root, "documents") as active:
            require(active, "Concurrent disclosure download")
            with httpx.Client(follow_redirects=False, event_hooks={"response": [lambda r: refusal(root, r)]}) as client:
                receipts(root, files, client)
    originals = receipts(root, files)
    require(originals.keys() == files.keys() and len(originals) == 15, "Missing supplementary notice")
    return originals


def report(base=BASE, *, save=False):
    root = base / ROOT
    facts = scan(root, json.loads((root / "queries.json").read_bytes()))
    require(pin(facts) == PROOF, "Changed disclosure directory")
    ledger = documents(base)
    require(pin(ledger) == DOCS, "Changed supplementary documents")
    if save:
        persist(root / "inventory", facts)
    return dict(proof=pin(facts), pages=len(facts["receipts"]), files=len(facts["records"]),
                ledger=DOCS, additional=len(ledger), types=Counter(v[-1] for v in facts["records"].values()), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
