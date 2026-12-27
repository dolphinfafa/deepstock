"""Recover the directory chronology for all 97 documentary calculations in the remaining historical gaps."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import gzip
from hashlib import sha256
import json
from pathlib import Path
import shutil

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_missing_original import PAPER, PROOF as ORIGINAL, read
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_comparative_directory import API, TREES, historical_coverage, reuse, retrieve, verify
from scripts.cn_comparative_titles import historical
from scripts.cn_dated_evidence import FORMER_PROOF, former
from scripts.cn_missing_earnings import COMPONENTS, EVIDENCE, MISSING, ORGS, pin, population, require
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_advanced_periods import relative
from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_historical_disclosures import ADDITIONS, FORMER, documents, originals, prior_observation
from scripts.report_cn_residual_terms import REGISTER, measure

REPLAY = "fba9a8c57aca21edf1c87e4859939620f5536bc89d3dd89559ea9dd2d49912eb"
ADDED = "8026777a0a635f62e953d1b7aed71dd71e3a74fd338198a06121d7a93a5c0fd2"
PUBLIC = "cc334aeaa89d0730755333fdd8e6f2e04726e3b4ea87f950e509103fc4e262f1"
WINDOWS = [
    ("600087", "20101001", "20140530"),
    ("601268", "20101001", "20150430"),
    ("601558", "20101001", "20101231"),
]
REUSE = [
    "2ef03d5aca6824a1f497b77811e7b2365b81e33f0a41003e2c330dcb6b04604f",
    "b9d5eff47e4916a01976a417ee7fd4e6eac93ade3bc708751d986dd30810d95f",
    "4ac41482b1d0dc1cc1e1cf06fecb5ebbd612100bf16cbda57e81e26bf014f504",
    "85ffc5b51a20f2b79b32d2a9f8de22a4f4e760aac2bc36b7536f80cbacc7f81d",
]


def directory(base, client=None, *, progress=False):
    root = base / MISSING
    require(not (root / "refused.json").exists(), "Review earlier refusal")
    cases, _, terms, orgs = population(base)
    wanted = historical_coverage(terms)
    gaps, papers, spans, old = reuse(base, wanted, orgs, trees=TREES)
    require(gaps == WINDOWS and len(old) == 7 and sum(map(len, wanted.values())) == 5015
            and sum(map(len, papers.values())) == 42 and [pin(k) for k in (gaps, papers, spans, old)] == REUSE,
            "Unexpected documentary history")
    new = retrieve(root, orgs, wanted, gaps, papers, client, progress=progress)
    require(len(new) == 3 and not old.keys() & new.keys() and pin(new) == ADDED and pin(papers) == PUBLIC, "Unexpected additional requests")
    return cases, terms, papers, new


def guard(root):
    count = len(list((root / "directory").glob("*.json.gz")))

    def consume(request):
        nonlocal count
        require(request.method == "POST" and str(request.url) == API and count < 12
                and shutil.disk_usage(root).free > 12 * 2**30 + 2**23, "Excessive public lookup")
        count += 1

    return consume


def collect(base, *, fetch=False, progress=False):
    if not fetch:
        return directory(base, progress=progress)
    root = base / MISSING
    root.mkdir(parents=True, exist_ok=True)
    with _command_lock(root, "directory") as acquired:
        require(acquired, "Concurrent directory lookup")
        hooks = {"request": [guard(root)], "response": [lambda response: verify(root, response)]}
        with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
            return directory(base, client, progress=progress)


Q3 = "c2a890bbf3a6a53ab02ddc6c1794bf1c72ba45799fe9f59dcc5ba2cc18467114"
LEGACY = "2e7d468a8ebd42178ca97cd159c55bf8428cd7faa30dc9882cd1934cf4f1293b"
COMPARATIVES = ("former_comparative", "prior_comparison")


def prelisting(base, papers):
    path = base / EVIDENCE.name / "raw" / LEGACY / "2026-12-25T083332.json"
    meta = json.loads(path.read_bytes())
    expected = dict(category="category_sjdbg_szsh;", column="szse", isHLtitle="false",
                    pageNum="1", pageSize="30", plate="", seDate="2010-01-01~2010-12-31", searchkey="",
                    secid="", sortName="", sortType="", stock="601558,9900017027", tabName="fulltext", trade="")
    raw = gzip.decompress(path.with_name(path.name + ".gz").read_bytes())
    data = json.loads(raw)
    require(meta["params"] == expected and meta["url"] == API and meta["http"] == 200
            and datetime.fromisoformat(meta["captured"]).tzinfo and sha256(raw).hexdigest() == meta["sha256"] == Q3
            and data["totalAnnouncement"] == 0 and not data["announcements"], "Different original negative result")
    return sorted(p for p in papers["601558"] if "2010-10-01" <= p[10:20] <= "2010-12-31")


def document_role(code, cutoff, data, current, series, origin):
    """Record both the attributed period and the report actually used for an earlier comparative."""
    stamp = data["published"]
    attributed = data["period"]
    prior = data["source"] in COMPARATIVES
    fiscal = current if prior else attributed
    dated = series.get((code[:6], fiscal), [])
    state, allowed = relative(dated, stamp, cutoff)
    history = series.get((code[:6], attributed), [])
    _, separate = relative(history, stamp, cutoff)
    citations = [c["path"] for c in data["citations"]]
    relevant = [v[1] for v in allowed]
    earlier = [v[1] for v in separate] if prior else []
    require(len(citations) == len(set(citations)) and citations
            and earlier == ([PAPER] if data["source"] == "former_comparative" else []),
            "Duplicate citation or unregistered original to the comparative")
    for item in data["citations"]:
        path = item["path"]
        require(path in relevant and origin[path][:3] == [data["code"][:6], fiscal, item["issued"]]
                and item["issued"] < cutoff and item["pages"], "Missing dated original or attribution")
    other = sorted(set(relevant) - set(citations))
    return dict(source=data["source"], attributed=attributed, report=fiscal, publication=stamp, state=state,
                citations=citations, unreferenced=other, history=relevant, comparative=prior, originals=earlier,
                same_day=any(d == cutoff for d, *_ in dated), original_at_cutoff=any(d == cutoff for d, *_ in history))


def recompute(cases, base, origin):
    """Reconstruct the 71 former listings and 26 other cases. Preserve every original time and caution."""
    first, value = read(base)
    require(pin(first) == ORIGINAL and origin[PAPER] == ["601268", "20100930", "20101022", "unmarked", 191],
            "Changed newly located report")
    earlier = measure(base)
    require(pin(earlier) == REGISTER, "Changed preceding calculation")
    previous = {(v["code"], v["cutoff"]): v for v in earlier["cases"]}
    keys = {(r["code"], r["cutoff"]) for r, _, refs in cases if refs and r["history"] == "absent"}
    archive = former(base, keys)
    require(len(archive) == 71 and len(previous) == 26 and not archive.keys() & previous.keys(),
            "Unexpected overlap in documentary checks")
    extracted = documents(base / FORMER.name, base / ADDITIONS.name)
    statements, proof = originals(base / FORMER.name, extracted)
    require(proof == FORMER_PROOF, "Different predecessor pages")
    name, period, stamp = first["code"], first["period"], first["issued"]
    require(period not in statements[name] and stamp < "20111025", "Older original unexpectedly present")
    alternate = {**statements[name], period: {stamp: {value}}}
    changed, reviewed = [], set()
    for r, _, refs in cases:
        if not refs:
            continue
        owner, cut = key = r["code"], r["cutoff"]
        item = (archive if key in keys else previous)[key]
        require(item["signed"] == r["documentary_sum"] and key not in reviewed, "Changed original arithmetic")
        reviewed.add(key)
        if key in keys:
            require(item["group"] == r["status"] and item["facts"] == refs, "Different original references")
        else:
            require(item["disclosures"] == {k: [p["path"] for p in v["citations"]] for k, v in refs.items()}
                    and bool(item["issues"]) == (r["status"] == "prior_caution"), "Changed earlier warnings")
        if owner != name:
            continue
        mode, signature = prior_observation(alternate, cut, None)
        require(mode == "original", "Absent standalone calculation")
        if r["status"] != "former_comparative":
            require(prior_observation(statements[name], cut, None) == (mode, signature),
                    "Changed another historical month")
            continue
        a, b = refs["current"], refs["annual"]
        c, = alternate[a["period"]][a["published"]]
        y, = alternate[b["period"]][b["published"]]
        check = refs["interim"]
        require(check["period"] == period and check["published"] == "20111025" < cut
                and amount(c) == a["token"] and amount(y) == b["token"]
                and check["token"] == amount(extracted["prior"][1]), "Changed original term")
        direct = amount(c + y - value)
        chain = [["current", a["period"], a["published"], a["token"]],
                 ["prior_annual", b["period"], b["published"], b["token"]],
                 ["prior_period", period, stamp, first["token"]]]
        require(pin([chain, direct]) == signature and (value == extracted["prior"][1]) == (item["signed"] == direct),
                "Different earlier source or calculation")
        changed.append(dict(cutoff=cut, before=check["published"], first=stamp, comparative=check["token"],
                            original=first["token"], earlier=direct, historical=item["signed"], combination=signature))
    require(len(changed) == 4 and reviewed == archive.keys() | previous.keys(), "Missing documentary recomputation")
    return changed, first


def reconcile(base, cases, terms, papers, receipts):
    series, origin, metadata = historical(terms, papers)
    prior = prelisting(base, papers)
    compared, first = recompute(cases, base, origin)
    results, checked = [], {}
    roots = [d.parent for d in sorted(base.glob("cn-*/pdf")) if d.parent != base / MISSING]
    for row, _, docs in cases:
        if not docs:
            continue
        code, cut = row["code"], row["cutoff"]
        date = docs["current"]["period"]
        checks = {}
        for name, data in sorted(docs.items()):
            checks[name] = document_role(code, cut, data, date, series, origin)
            for citation in data["citations"]:
                path, sha = citation["path"], citation["digest"]
                if path not in checked:
                    evidence = resolve(path, roots)
                    require(evidence is not None and evidence[1] == sha, "Missing or changed locally held evidence")
                    checked[path] = sha
                require(checked[path] == sha, "Conflicting documentary input")
        results.append(dict(code=code, cutoff=cut, reference=row["evidence"], original=row["status"], roles=checks))
    require(len(results) == len({(r["code"], r["cutoff"]) for r in results}) == 97
            and sum(len(r["roles"]) for r in results) == 287, "Incomplete documentary coverage")
    require(checked.keys() | {PAPER} == origin.keys() and not prior, "Unreviewed original")
    return dict(records=results, titles=origin, checked=checked, exclusions=metadata, overlap=prior,
                added=first, repeated=compared,
                sources=[COMPONENTS, ORGS, Q3, *REUSE, pin(receipts), pin(papers), ORIGINAL, FORMER_PROOF, REGISTER],
                **LOCKS)


def describe(packet):
    records = packet["records"]
    roles = [v for r in records for v in r["roles"].values()]
    return dict(months=len(records), terms=len(roles), cited=len(packet["checked"]), titles=len(packet["titles"]),
                labels=Counter(v[3] for v in packet["titles"].values()), overlap=len(packet["overlap"]),
                states=Counter(v["state"] for v in roles), comparative=sum(v["comparative"] for v in roles),
                same_day=sum(v["same_day"] or v["original_at_cutoff"] for v in roles),
                remaining=sum(bool(v["unreferenced"]) for v in roles),
                supported=sum(bool(v["originals"]) for v in roles),
                unchanged=sum(r["earlier"] == r["historical"] for r in packet["repeated"]),
                versions=sum(len(v["history"]) > 1 for v in roles),
                groups=Counter(r["original"] + "/" + "+".join(sorted({v["state"] for v in r["roles"].values()}))
                               for r in records))


def report(base, *, fetch=False, save=False, progress=False):
    cases, terms, papers, receipts = collect(base, fetch=fetch, progress=progress)
    packet = reconcile(base, cases, terms, papers, receipts)
    key = pin(packet)
    require(key == REPLAY, "Different documentary cutoffs")
    if save:
        require(persist(base / MISSING / "documentary", packet) == key, "Different chronology register")
    return dict(proof=key, receipts=pin(receipts), pages=len(receipts), directory=pin(papers),
                entries=sum(map(len, papers.values())), **describe(packet), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
