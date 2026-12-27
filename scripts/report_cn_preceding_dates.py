"""Inspect all categories on the exact unmatched dates, without retrieving any listed attachment."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re
from pathlib import Path

import httpx

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_advanced_documents import refusal
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_advanced_directory import IDENTITIES, discover, population
from scripts.cn_issuer_directory import catalog, inspect, metadata
from scripts.cn_listing_directory import params, window
from scripts.report_cn_interim_comparisons import naming
from scripts.report_cn_preceding_alternatives import (
    EARLIER, LOCKS, REVIEW, load, norm, pin, require, selected,
)

SAME_DAY = "df7ea32004aa4ade831d1ec514f60ec6abeacba15ecf42b3f9acbe52e3ae83fb"
REPORTS = "7a421ccc984ece6884308148ff43bad8fafce619ac935a5f08003a89450deccf"
RECEIPTS = "a1a01374584f73731e6ce6a73eed52cb01d1b063b7ae25af72e424cf478171f8"
FOLDER = "same-day"
ORIGINS = ("cn-advanced-releases-20261227/notices", "cn-doc-evidence-20261226")
REQUESTS = "4c8be73e82e4f6fea6d501ad68abf4b50e74c507c7841b7b3f923b7664f64ff3"
DATES = "1dda97c0b29bf8928f5fda96453d0f26834bbb4b3dc222be02ae1f7d880abe75"


def targets(base):
    cases = load(base / EARLIER / "unmatched", REVIEW)["records"]
    _, roll = population(base)
    known, _ = discover(base, roll)
    lookup = {(r["code"], r["stamp"]): r for r in cases}
    require(pin(known) == IDENTITIES and len(lookup) == len(cases) == 32
            and pin(sorted([list(k) for k in lookup])) == DATES, "Wrong same-day search")
    plans = []
    for (code, stamp), row in sorted(lookup.items()):
        spec = params(code, known[code], stamp, stamp, 1)
        found = [root for root in ORIGINS if (base / root / "directory" / (pin(spec) + ".json")).is_file()]
        require(len(found) <= 1 and all(stamp < d for d, *_ in row["uses"]), "Conflicting original date")
        plans.append([code, known[code], stamp, row["period"], found[0] if found else None])
    return plans, lookup


def read(base, client=None, *, progress=False):
    plans, lookup = targets(base)
    require(pin(plans) == REQUESTS and sum(not v[-1] for v in plans) == 28, "Unapproved same-day queries")
    found, receipts = [], {}
    for n, (code, org, stamp, period, archive) in enumerate(plans, 1):
        folder = base / archive if archive else base / EARLIER / FOLDER
        if archive == ORIGINS[1]:
            # The first archive hashes the compressed response. Its original receipt predates the raw hash.
            earlier, refs = inspect(catalog(folder), code, stamp, stamp, "")
            rows = [[*r, stamp, "metadata" if metadata(r[:4]) else "dated"] for r in earlier]
            total = len(earlier)
        else:
            rows, refs, total = window(folder, code, org, stamp, stamp, None if archive else client)
        require(not receipts.keys() & refs.keys() and len(rows) == total and
                all(r[0] == code and r[5] == org and r[6] == stamp for r in rows), "Changed issuer or date")
        receipts.update(refs)
        original = lookup[code, stamp]
        found.append([code, period, stamp, original["uses"], original["alternatives"], sorted(rows)])
        if progress and n % 8 == 0:
            print(json.dumps(dict(days=n, pages=len(receipts))), flush=True)
    return found, receipts


def collect(base, fetch=False, progress=False):
    if not fetch:
        return read(base)
    root = base / EARLIER / FOLDER
    root.mkdir(exist_ok=True, parents=True)
    require(not (root / "refused.json").exists(), "Review earlier refusal")
    with _command_lock(root, "directory") as acquired:
        require(acquired, "Parallel directory work")
        hooks = {"response": [lambda response: refusal(root, response)]}
        with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
            return read(base, client, progress=progress)


def classify(row, period, prior):
    if row[7] != "dated":
        return row[7]
    if row[1] in prior:
        require(pin(row[:6]) == prior[row[1]], "Periodic and unrestricted catalogs disagree")
        return "periodic"
    if selected(row, period, True):
        return "report_" + naming(row)
    name = norm(row[2])
    if re.search("\u62db\u80a1|\u9996\u6b21\u516c\u5f00\u53d1\u884c.*\u4e0a\u5e02\u516c\u544a|\u4e0a\u5e02\u516c\u544a\u4e66", name):
        return "offering"
    if re.search("\u5dee\u9519|\u66f4\u6b63|\u8ffd\u6eaf|\u91cd\u8ff0|\u4fee\u8ba2|\u4fee\u6b63|\u8c03\u6574.*\u62a5\u8868|\u8d22\u52a1\u62a5\u8868.*\u8c03\u6574|\u62a5\u544a\u8865\u5145\u62ab\u9732", name):
        return "correction"
    if re.search("\u5ba1\u8ba1\u62a5\u544a|\u5ba1\u9605\u62a5\u544a|\u8d22\u52a1\u62a5\u8868|\u5b63\u5ea6\u62a5\u544a|\u5e74\u5ea6\u62a5\u544a", name):
        return "statement"
    return "other"


def review(rows):
    results = []
    for code, period, stamp, uses, titles, batch in rows:
        prior = {p: digest for p, _, digest in titles}
        require(len(prior) == len(titles) and prior.keys() <= {r[1] for r in batch}, "Missing prior titles")
        description = {v[1]: [classify(v, period, prior), v[4], pin(v)] for v in batch}
        require(len(description) == len(batch), "Repeated primary source")
        results.append(dict(code=code, period=period, stamp=stamp, uses=uses, titles=description))
    return results


def report(base, *, fetch=False, progress=False, save=False):
    found, receipts = collect(base, fetch, progress)
    require([pin(found), pin(receipts)] == [REPORTS, RECEIPTS] and len(receipts) == 35
            and len(found) == 32 and sum(len(v[-1]) for v in found) == 503, "Changed complete issuer-day inventory")
    results = review(found)
    packet = dict(records=results, sources=[REVIEW, REPORTS, RECEIPTS, REQUESTS], **LOCKS)
    key = pin(packet)
    require(key == SAME_DAY, "Changed same-day analysis")
    if save:
        require(persist(base / EARLIER / FOLDER / "review", packet) == key, "Changed issuer-day classification")
    counts, terms, weights = Counter(), Counter(), Counter()
    for r in results:
        tags = [item[0] for item in r["titles"].values()]
        counts.update(tags)
        terms.update(set(tags))
        for tag in set(tags):
            weights[tag] += len(r["uses"])
    return dict(proof=key, documents=counts, dates=terms, references=weights,
                empty=sum(not r["titles"] for r in results), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
