"""Bind the remaining dated interim comparisons to verified development disclosure intervals."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import shutil
import unicodedata

import httpx

from deepstock.data.store import digest
from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.capture_cn_advanced_documents import refusal
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.capture_cn_preceding_covers import NAMES
from scripts.cn_advanced_directory import (
    API, CATEGORIES, DIRECTORIES, DOCUMENTS, FOLDER, PRIOR, add, coverage, historical_identifiers, legal_options,
    identify, ordinal, params, read_page, reuse, search, window,
)
from scripts.cn_preceding_directory import EARLIER
from scripts.cn_prior_directory import fetch_page, params as periodic_params
from scripts.report_cn_interim_comparisons import check_entry
from scripts.cn_prior_sample import ALERTS, EXTRA, PRIOR as SAMPLE, QUEUE, open_register
from scripts.cn_release_stream import DIGEST, day
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_comparative_replay import CONTROL
from scripts.report_cn_dated_repairs import AREA, load, pin, require
from scripts.report_cn_prior_sources import active

ROOT = "cn-comparative-periods-20261227"
TREES = (EARLIER, FOLDER, DOCUMENTS, PRIOR, PRIOR + "/previous")
SEARCH = (*DIRECTORIES, FOLDER, FOLDER + "/organizations", EARLIER, COVERS, NAMES)
EXCLUSIONS = {("000751", "finalpage/2014-06-26/cninfo1200007989.js"), ("600522", "finalpage/2009-10-24/57196342.PDF")}
SCOPE = "992bbbab3e5d06b0e016a88ccd1ece31627aa9522351c8a57458f8e01092736c"
SEED_FILES = "3c3560ac41a6ff9c7adf506662901a50c70ca52441abd089d942bbad1a631667"
INITIAL = "3fe1b75916242ab8447e09ff0f6c7d88c4ecd994700f86d510b250cc02cafec3"
OPTIONS = "e5fa3a2d290c1f76892255323f41c68902fed8bf71ad9d137fc540f9d3283944"
GAPS = "a2da0ce952b25483cfb75f156021eb731f8923643839e6e7e00d700e0b1be183"
RETAINED = "24d648c1725ce43181ba91da2a8c8522fe1f0f0bc12c097ef61af3bbe8e859f4"
RANGES = "2e4ea74763321724550536f5ad7f02f04a6ed405687da38703dda5c7365fc1aa"
PAGES = "7c98370a7dad59b5aff24b59cfc0821bf6b7b365c777849104e53536b679d3d7"
MAX_PAGES = 4000


def dated_components(record, diagnostic):
    code, prior, then, old, date, changed, cut, role, current, stamp, _ = record["item"]
    annual_day, annual, *_ = active(record["intervening"][-1])
    current_day, original, *_ = active(record["current"][-1])
    require(current_day == stamp and role == "interim" and int(prior) + 10000 == int(current)
            and then <= date and old != changed and diagnostic["state"] == record["attributes"]["state"] == "different"
            and (diagnostic["issuer"], diagnostic["cutoff"], diagnostic["pair"]) ==
            (code, cut, pin(record["item"][:6])), "Different dated comparison")
    rows = []
    for name, period, published, token in (("interim", prior, then, old), ("current", current, stamp, original),
                                           ("annual", prior[:4] + "1231", annual_day, annual),
                                           ("comparison", current, date, changed)):
        require("20100101" <= day(period) < day(published) < day(cut) <= "20201130" and DIGEST.fullmatch(token)
                and exchange_symbol(code, published) in (code, "000022.SZ")
                and exchange_symbol(code, cut) in (code, "000022.SZ"), "Unverified interim date")
        rows.append(((code[:6], period, published, token), [cut, name, code]))
    return rows


def population(base):
    source = open_register(base / EXTRA.name / "review", SAMPLE)
    controls = load(base / AREA / "comparative-control", CONTROL)
    require(source["original"] == ALERTS and source["queue_sha256"] == QUEUE, "Different original sample")
    roll, rows = defaultdict(list), []
    for r, case in zip(source["records"], controls["records"], strict=True):
        if r["attributes"]["state"] == "different":
            for key, usage in dated_components(r, case):
                roll[key].append(usage)
            rows.append(r)
    require(len(rows) == len({(r["item"][0], r["item"][6]) for r in rows}) == 17432
            and len({tuple(r["item"][:6]) for r in rows}) == 4831 and len(roll) == 16396
            and len({k[:2] for k in roll}) == 11543 and pin([[*k, v] for k, v in sorted(roll.items())]) == SCOPE,
            "Different comparative cohort or components")
    return rows, dict(roll)


def historical_coverage(roll):
    wanted = coverage(roll)
    for old, (new, start) in CODE_CHANGES.items():
        if new[:6] not in wanted:
            continue
        require(old[:6] not in wanted, "Historical key also present as a permanent identifier")
        before = {d for d in wanted[new[:6]] if d < ordinal(start)}
        if before:
            wanted[old[:6]] = before
            wanted[new[:6]].difference_update(before)
            if not wanted[new[:6]]:
                del wanted[new[:6]]
    return wanted


def plan(base):
    rows, roll = population(base)
    wanted = historical_coverage(roll)
    sources, known, excluded = historical_identifiers(base, set(wanted), SEARCH)
    require(len(wanted) == 1261 and len(sources) == 3100 and pin(sources) == SEED_FILES
            and len(known) == 1199 and known['001872'] == known['000022']
            and len(set(known.values())) == 1198 and pin(known) == INITIAL
            and sorted(excluded) == sorted(EXCLUSIONS), "Different registration history")
    options = legal_options(base / DEFAULT.name, roll, wanted.keys() - known.keys())
    require(options.keys() == wanted.keys() - known.keys() and pin(options) == OPTIONS
            and len({(k, d, n) for k, v in options.items() for d, _, n in v}) == 155, "Different name history")
    gaps, papers, spans, receipts = reuse(base, wanted, known, trees=TREES)
    require(sum(map(len, wanted.values())) == 1269097 and len(gaps) == 1677 and len({v[0] for v in gaps}) == 1213
            and sum(ordinal(b) - ordinal(a) + 1 for _, a, b in gaps) == 1094308
            and len(spans) == 505 and sum(map(len, papers.values())) == 3609 and len(receipts) == 552
            and [pin(v) for v in (gaps, papers, spans, receipts)] == [GAPS, RETAINED, RANGES, PAGES],
            "Different retained disclosure coverage")
    return rows, roll, known, options, wanted, gaps, papers


REJECTED = (
    "d5d9cbf18715802a8995f6585dcf88040230c2f31cc9bd6914917f41ad86f595",
    "d59c646d9e91dc9aef307dbe32d01a496ba542f7e15d0f14661e820e7b000bcb",
)


def unique_directory(rows, count, code, name, stamp):
    require(type(count) is int and 0 < count == len(rows) <= 30
            and len({(r["secCode"], r["adjunctUrl"]) for r in rows}) == count
            and all(r["secCode"] == code and r["secName"] == name for r in rows),
            "Incomplete single-page issuer check")
    org = identify(rows, code, name, stamp)
    require(org, "No independent dated identifier")
    return org


def restricted(root, code, name, stamp, receipts, client):
    """Reject the changing broad results as a source. Require an independent complete periodic query."""
    require((code, stamp) == ("603693", "20200428"), "Different issuer or date")
    previous = []
    for page, sha in enumerate(REJECTED, 1):
        args = dict(params(code, "lookup", stamp, stamp, page), searchkey=name, stock="")
        data, receipt = read_page(root, args, None)
        receipts[pin(args)] = receipt
        batch = data["announcements"]
        require((data["totalAnnouncement"], len(batch)) == [(40, 30), (43, 13)][page - 1]
                and digest(root / "directory" / (pin(args) + ".json.gz")) == sha,
                "Changed excluded search pages")
        previous.extend(batch)
    require(len({r["adjunctUrl"] for r in previous}) == 40, "Different excluded directory")
    args = dict(params(code, "lookup", stamp, stamp, 1), searchkey=name, stock="", category=CATEGORIES)
    data, receipt = read_page(root, args, client)
    receipts[pin(args)] = receipt
    org = unique_directory(data["announcements"], data["totalAnnouncement"], code, name, stamp)
    require(all(r["secCode"] == code and r["secName"] == name and str(r["orgId"]) == org for r in previous)
            and identify(previous, code, name, stamp) == org, "Issuer conflict on excluded pages")
    return org


ALIAS = "002040"
DAYS = ("20111024", "20120327", "20121023")
INITIAL_CODES = "fed45e149c8cb41c6a3ce907716979c267d71e3f9944b0cd1c62d2679dd4a66f"
INITIAL_LOOKUP = "ae3b6418446dc0335681e03e54bc80645811692632f7b117fc76f1920ac77c07"


def normalize(value):
    return "".join(unicodedata.normalize("NFKC", value).split())


def dated_name(base, roll):
    extra = {k: [[v[0][0], "current", v[0][2]]] for k, v in roll.items() if k[0] == ALIAS}
    options = legal_options(base / DEFAULT.name, extra, {ALIAS})
    names = {n for d, _, n in options[ALIAS]}
    require({d for d, _, _ in options[ALIAS]} == set(DAYS) and len(names) == 1, "Changed historical name")
    return names.pop()


def verify_absent(base, root, roll, known, receipts, client=None):
    require(pin(known) == INITIAL_CODES and pin(receipts) == INITIAL_LOOKUP and ALIAS not in known,
            "Different first-pass metadata")
    name = dated_name(base, roll)
    records = {}
    for stamp in DAYS:
        args = dict(params(ALIAS, "lookup", stamp, stamp, 1), searchkey=ALIAS, stock="", category=CATEGORIES)
        data, receipt = read_page(root, args, client)
        receipts[pin(args)] = receipt
        rows = data["announcements"] or []
        require(type(data["totalAnnouncement"]) is int and len(rows) == data["totalAnnouncement"] <= 30
                and len({(r["secCode"], r["adjunctUrl"]) for r in rows}) == len(rows),
                "Incomplete code search")
        group = [dict(r, secName=normalize(r["secName"])) for r in rows if r["secCode"] == ALIAS]
        if group:
            records[stamp] = unique_directory(group, len(group), ALIAS, normalize(name), stamp)
    require(len(set(records.values())) <= 1, "Inconsistent dated identifiers")
    if len(records) >= 2:
        key = next(iter(records.values()))
        require(key not in known.values(), "Non-unique supplementary organization")
        known[ALIAS] = key
    return sorted(records)


def resolve(root, known, options, client=None, *, progress=False):
    confirmed, receipts = dict(known), {}
    for code, group in sorted(options.items()):
        for stamp, name in sorted({(d, n) for d, _, n in group}):
            procedure = restricted if (code, stamp) == ("603693", "20200428") else search
            org = procedure(root / "organizations", code, name, stamp, receipts, client)
            if org:
                require(code not in confirmed and org not in confirmed.values(), "Ambiguous issuer lookup")
                confirmed[code] = org
                break
        if progress and (len(confirmed) % 10 == 0 or code == max(options)):
            print(json.dumps(dict(known=len(confirmed), pages=len(receipts))), flush=True)
    return confirmed, receipts


def request_budget(root):
    folders = [root / "directory", root / "organizations" / "directory"]
    count = sum(1 for folder in folders for _ in folder.glob("*.json.gz"))
    require(count <= MAX_PAGES, "Unexpected retained page count")

    def limit(request):
        nonlocal count
        require(count < MAX_PAGES and request.method == "POST" and str(request.url) == API,
                "Outside the registered public directory budget")
        require(shutil.disk_usage(root).free > 12 * 2**30 + 2**23, "Insufficient free space")
        count += 1

    return limit


def verify(root, response):
    refusal(root, response)
    require(shutil.disk_usage(root).free > 12 * 2**30 + 2**23, "Insufficient free space")


SEARCHES = "29f6ee54b799c08e0125b57b2a1f163e360078cfb04b29e071200a05096ac9d6"


PAD_REQUEST = "cb95ed94e49f977465406492df25960f624fb32fd8a6b143c1c3e5b496e3b2b8"
PAD_RECEIPT = "0a90844c1e11c816ad40ca77128981a652f088e203837d28f95f44dafcf99f3f"
PADDED = {
    "62083343": "d0a87c3d2858e365b5a9f00f0f123d1f184f7f691f9216054f3cbba5cac725d8",
    "62083344": "f3d214dba69fe4bfc72cef50942bc19db6d0b4c3c3f01e0f0b7fe5372ff20756",
}


def entry_path(row):
    key, raw = str(row["announcementId"]), row["adjunctUrl"]
    if key in PADDED:
        require(pin(row) == PADDED[key] and raw == f"finalpage/2013-01-30/{key}.PDF "
                and row["adjunctType"] == "PDF ", "Unexpected padded path")
        return raw[:-1]
    return raw


def retained_page(root, code, org, first, last):
    """Recheck the two already retained space-padded rows. Never fetch a substitute."""
    args = periodic_params(code, org, first, last, CATEGORIES, 1)
    require(pin(args) == PAD_REQUEST, "Different original request")
    path, version = fetch_page(root, args, None)
    require(version == PAD_RECEIPT, "Changed original directory")
    body = json.loads(gzip.decompress(path.read_bytes()))
    rows = []
    for r in body["announcements"]:
        line = [r["secCode"], entry_path(r), r["announcementTitle"], r["announcementTime"]]
        require(str(r["orgId"]) == org and first <= check_entry(line, code) <= last
                and str(r["announcementId"]) == line[1].split("/")[-1].split(".")[0],
                "Unknown issuer, identifier or date on original page")
        rows.append([*line, int(r["adjunctSize"]), r["orgId"]])
    require(len(set(x[1] for x in rows)) == len(rows) == body["totalAnnouncement"] == 13
            and set(PADDED) <= {str(r["announcementId"]) for r in body["announcements"]},
            "Different single-page inventory")
    return rows, {PAD_REQUEST: version}


TRANS_DAY = "20180228"
TRANS_REQUEST = "6a1a683da6ecbb40a088aa2e1f85ecde2259e43cf63037fed95135e8b133a9f6"
TRANS_RECEIPT = "beedc85f86e355e6c596a7d627c7e60b85c53cd038e8efe56063be23fc4d611f"
TRANS_PATHS = {"1203402789", "1203808425", "1203808426", "1204085520", "1204386765", "1204386768"}


def transition(root, org):
    args = periodic_params("601360", org, "20170401", "20190329", CATEGORIES, 1)
    require(pin(args) == TRANS_REQUEST, "Different dated organization query")
    path, receipt = fetch_page(root, args, None)
    require(receipt == TRANS_RECEIPT, "Different organizational disclosure")
    body = json.loads(gzip.decompress(path.read_bytes()))
    rows, previous = [], set()
    for r in body["announcements"]:
        code = r["secCode"]
        line = [code, r["adjunctUrl"], r["announcementTitle"], r["announcementTime"]]
        stamp = check_entry(line, code)
        require("20170401" <= stamp <= "20190329" and str(r["orgId"]) == org
                and str(r["announcementId"]) == line[1].split("/")[-1].split(".")[0]
                and code == ("601313" if stamp < TRANS_DAY else "601360"), "Unverified code history")
        if code == "601313":
            previous.add(str(r["announcementId"]))
        rows.append([*line, int(r["adjunctSize"]), r["orgId"]])
    require(previous == TRANS_PATHS and len(set(x[1] for x in rows)) == len(rows) == body["totalAnnouncement"] == 10,
            "Different disclosures across the reorganization")
    return rows, {TRANS_REQUEST: receipt}


def retrieve(root, known, wanted, gaps, papers, client=None, *, progress=False):
    receipts = {}
    for i, (code, first, last) in enumerate(gaps, 1):
        if (code, first, last) == ("600562", "20120701", "20140731"):
            batch, hashes = retained_page(root, code, known[code], first, last)
        elif (code, first, last) == ("601360", "20170401", "20190329"):
            batch, hashes = transition(root, known[code])
            require("601313" not in wanted and "601313" not in papers, "Separate predecessor inventory")
            papers["601313"] = {}
            add([v for v in batch if v[0] == "601313"], "601313", known[code], wanted[code], papers["601313"])
            batch = [v for v in batch if v[0] == code]
        else:
            batch, hashes = window(root, code, known[code], first, last, CATEGORIES, client)
        require(not receipts.keys() & hashes.keys(), "Repeated search range")
        receipts.update(hashes)
        add(batch, code, known[code], wanted[code], papers[code])
        if progress and (i == 1 or i % 50 == 0 or i == len(gaps)):
            print(json.dumps(dict(segments=i, pages=len(receipts))), flush=True)
    return receipts


ADDITIONS = "f634e03b81eaab2f584f249006fe1eff0c2931520d5395ac283236974401e6da"
TITLES = "8822d8bbe6fd38408e6037c804f615905e47b32b6098e7d8953f177f350f40c1"


def inventory(base, client=None, *, progress=False):
    root = base / ROOT
    rows, roll, seeds, options, wanted, gaps, papers = plan(base)
    require(not (root / "refused.json").exists() and not (root / "organizations" / "refused.json").exists(),
            "Review refused public directory request")
    known, names = resolve(root, seeds, options, client, progress=progress)
    dates = verify_absent(base, root / "organizations", roll, known, names, client)
    require(not dates and known.keys() == wanted.keys() - {ALIAS} and pin(known) == INITIAL_CODES
            and pin(names) == SEARCHES and len(known) == 1260 and len(set(known.values())) == 1259
            and [r for r in gaps if r[0] == ALIAS] == [(ALIAS, "20111001", "20130228")] and not papers[ALIAS],
            "Changed organization mapping or unresolved date")
    selected = [r for r in gaps if r[0] in known]
    receipts = retrieve(root, known, wanted, selected, papers, client, progress=progress)
    require(len(receipts) + len(names) <= MAX_PAGES, "Unregistered public request")
    require(len(receipts) == 1712 and len(names) == 72 and sum(map(len, papers.values())) == 24803
            and pin(receipts) == ADDITIONS and pin(papers) == TITLES, "Changed complete inventory or postings")
    return rows, roll, known, papers, receipts, names


def inspect(base, client=None, *, progress=False):
    rows, roll, known, papers, receipts, names = inventory(base, client, progress=progress)
    return dict(months=len(rows), terms=len(roll), codes=len(known), organizations=len(set(known.values())),
                pages=len(receipts), lookups=len(names), new=pin(receipts), titles=pin(papers),
                missing=[ALIAS], entries=sum(map(len, papers.values())), **LOCKS)


def report(base, *, fetch=False, progress=False):
    if not fetch:
        return inspect(base, progress=progress)
    root = base / ROOT
    root.mkdir(exist_ok=True, parents=True)
    require(shutil.disk_usage(root).free > 12 * 2**30 + 2**24, "Insufficient free space")
    with _command_lock(root, "directory") as acquired:
        require(acquired, "Concurrent public directory search")
        hooks = {"request": [request_budget(root)], "response": [lambda response: verify(root, response)]}
        with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
            return inspect(base, client, progress=progress)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
