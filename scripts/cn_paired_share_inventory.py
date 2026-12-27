"""Inventory the 28 conflicting turnover pairs and full dated announcement windows, with no new calls."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, timedelta
import json
from pathlib import Path

from deepstock.data.cn_panel import Archive, Request
from scripts.cn_band_announcements import DIRECTORIES, historical
from scripts.cn_issuer_directory import API, digest, inspect as directory
from scripts.report_cn_dated_repairs import load, persist, pin, require
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_panel_admission import DEFAULT, reference, verified_manifests
from scripts.report_cn_turnover_controls import AREA, REGISTER as RECORDS
from scripts.report_cn_turnover_suspensions import SAFETY


PAIR = "1b28caf9c306de7287d32e2a2730de06ce256188b7217ed7ec1bb03e3520425f"
ORG = "1fbdf677439ddd082721111e38ebd1e520f47a56f9d71109874ab9acfa50539a"
FILES = "16e4a79178593038d89033f7c30455fcd625a1c11bfb31f7d16f8096c92c7426"
ROOT = "cn-paired-shares-20261228"
KNOWN = (*DIRECTORIES, "cn-advanced-identity-20261227", "cn-advanced-preceding-20261227",
         "cn-advanced-releases-20261227", "cn-allocation-notices-20261227", "cn-band-announcements-20261227",
         "cn-comparative-identity-20261227", "cn-comparative-periods-20261227", "cn-earlier-reports-20261227",
         "cn-listing-dates-20261227", "cn-missing-chronology-20261227", "cn-other-directory-20261228",
         "cn-preceding-identity-20261227", "cn-turnover-evidence-20261227")
LOOKUP = {"601838": "20190425", "603269": "20200831", "603421": "20200826", "603813": "20200826",
          "603815": "20200828", "603838": "20200820"}
INVENTORY = "af278b267aa66f82ec67cea329506472cdf5f2092a817489e94e664c41459e36"


PUBLIC = "f447b8251f68dc2545d5419091b692c738c5b4c5af38ad9ca91792185bff3600"


def queries(packet):
    require(pin(packet) == INVENTORY, "Different paired source population")
    return dict(host="server", source=INVENTORY, existing=packet["known"], days=packet["needed"],
                lookups=LOOKUP, **SAFETY)


def selection(rows):
    pairs = []
    seen = set()
    for case, peer in zip(rows[::2], rows[1::2], strict=True):
        require(case["group"] == "case" and peer["group"] == "peer" and case["day"] == peer["day"]
                and case["code"][-3:] == peer["code"][-3:] and case["code"] != peer["code"]
                and case["label"] == peer["label"], "Wrong original pair")
        for item in (case, peer):
            k = item["day"], item["code"]
            require(k not in seen, "Repeated individual source")
            seen.add(k)
        if not case["within_rate"]:
            pairs.append([case, peer])
    return pairs


def interval(day, dated):
    end = date.fromisoformat(day)
    dates = [r["f_ann_date"] for r in dated if r["report_type"] == "1" and r["f_ann_date"]
             and r["end_date"] < r["f_ann_date"] < day]
    require(dates, "No strictly earlier statement")
    last = max(dates)
    begin = min(end - timedelta(days=120), date.fromisoformat(last))
    require(date(2010, 1, 1) <= begin < end <= date(2020, 12, 31), "Outside development window")
    return begin.strftime("%Y%m%d"), last


def issued(source, pairs):
    bank = Archive(source)
    days, names, refs = reference(bank, "development")
    versions, seals = verified_manifests(source, "development", ["issuers"], days, names, refs)
    require(seals["issuers"]["versions_sha256"] == ISSUER_SHA, "Unbound issuer dates")
    targets = {}
    for pair in pairs:
        for r in pair:
            code = r["code"]
            c = code[:6]
            req = Request("income", dict(ts_code=code, start_date="20100101", end_date="20201231"))
            selected, version = bank.read(req)
            require(version == versions[req.key] and r["day"] in days and c not in targets, "Different issuer receipt")
            begin, last = interval(r["day"], selected)
            targets[c] = dict(begin=begin, end=r["day"], last=last, source=version, side=r["group"])
    return targets


def spans(first, last, history):
    """Subtract the union of existing complete, unrestricted issuer queries by calendar day."""
    start = date.fromisoformat(first)
    end = date.fromisoformat(last)
    require(start <= end, "Reversed study interval")
    missing = []
    for lo, hi in sorted(history):
        a, b = date.fromisoformat(lo), date.fromisoformat(hi)
        require(a <= b, "Reversed retained interval")
        if a > end or b < start:
            continue
        if a > start:
            missing.append((start, a - timedelta(days=1)))
        start = b + timedelta(days=1)
    if start <= end:
        missing.append((start, end))
    return [[a.strftime("%Y%m%d"), b.strftime("%Y%m%d")] for a, b in missing]


def retained(base, targets, ids):
    prior = defaultdict(list)
    receipts = {}
    papers = {}
    for name in sorted(KNOWN):
        groups = {}
        for file in sorted((base / name / "directory").glob("*.json")):
            doc = json.loads(file.read_bytes())
            args = doc["params"]
            code, _, org = args.get("stock", "").partition(",")
            if doc["url"] != API or code not in targets or args["category"] or args["searchkey"]:
                continue
            path = file.with_name(file.name + ".gz")
            require(doc["http"] == 200 and pin(args) == file.stem and digest(path) == doc["sha256"],
                    "Changed earlier all-category directory")
            group = groups.setdefault((code, args["seDate"], ""), {})
            page = int(args["pageNum"])
            require(page not in group, "Competing pages for the same issuer")
            group[page] = args, org, path, doc["sha256"]
        for c, dates, category in sorted(groups):
            if c not in targets or category:
                continue
            first, last = dates.replace("-", "").split("~")
            window = targets[c]
            if last < window["begin"] or first > window["end"]:
                continue
            all_rows, hashes = directory(groups, c, first, last, "")
            require(c in ids and all(v[1] == ids[c] for v in groups[c, dates, category].values()),
                    "New or conflicting organization")
            for k, value in hashes.items():
                require(receipts.setdefault(k, value) == value, "Changed public receipt")
            prior[c].append([first, last, name, sorted(hashes)])
            for r in all_rows:
                if window["begin"] <= r[1][10:20].replace("-", "") <= window["end"]:
                    require(r[5] == ids[c] and papers.setdefault(r[1], r) == r, "Unmatched previous notice")
    return dict(prior), receipts, papers


def inspect(base):
    data = load(base / AREA / "pairs", RECORDS)
    pairs = selection(data["records"])
    require(len(pairs) == 28 and pin(pairs) == PAIR, "Different paired population")
    targets = issued(base / DEFAULT.name, pairs)
    ids, receipts = historical(base, set(targets), directories=sorted(KNOWN))
    require(pin(receipts) == FILES and pin({k: sorted(v) for k, v in ids.items()}) == ORG
            and set(targets) - ids.keys() == LOOKUP.keys() and all(len(v) == 1 for v in ids.values())
            and all(targets[k]["last"] == d for k, d in LOOKUP.items()), "Changed issuer evidence")
    orgs = {k: next(iter(v)) for k, v in ids.items()}
    prior, pages, papers = retained(base, targets, orgs)
    needed = []
    for c, entry in sorted(targets.items()):
        intervals = [v[:2] for v in prior.get(c, [])]
        remaining = spans(entry["begin"], entry["end"], intervals)
        needed.extend([c, a, b] for a, b in remaining)
    return dict(sources=[RECORDS, PAIR, ISSUER_SHA, ORG, FILES], records=targets, known=orgs,
                previous=prior, pages=pages, papers=papers, needed=needed, **SAFETY)


def report(base=DEFAULT.parent, *, save=False):
    packet = inspect(base)
    request = queries(packet)
    require(pin(request) == PUBLIC, "Different dated searches")
    if save:
        persist(base / ROOT / "inventory", packet)
        persist(base / ROOT / "queries", request)
    return dict(proof=INVENTORY, public=PUBLIC, known=len(packet["known"]), missing=len(LOOKUP), pages=len(packet["pages"]),
                dated=len(packet["papers"]), queries=len(packet["needed"]),
                issuers=len({t[0] for t in packet["needed"]}), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
