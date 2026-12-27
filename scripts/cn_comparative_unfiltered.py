"""Deduplicate issuer-day searches for missing comparative reports, including the legacy raw archive."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json

from deepstock.data.store import digest
from scripts.cn_comparative_directory import inventory
from scripts.cn_comparative_gaps import REGISTER, ROOT, directory_symbol, load, pin, require
from scripts.cn_listing_directory import API, EVIDENCE, params, publication


ALL = "9780658655a2185d72893033365fad9b81ad0285b06934c1e08f9deb8c4ef2aa"
FIRST = "481a5fa9a7c133416e8dfbaff1567cecd08ce1ea9471c84d5218889d1481ac32"
REUSED = "e5f0633ad57eff0074f59f762967ba1d6e71d4c0146a8b6a95bf94dfc3ace338"
MISSING = "cda2be18b2ddd32aea995ab5d5e4e7118da734e7f3a5d138dd05f55d669465c4"
PENDING = "07a75ae15d6fff7db768d65dc9d1c0a1861be851273d7e45cabe7c4845e40db4"
TRACE = "45626d9fc63873147f7cc03d016cf7f865a06074d4deadee72b2f8f989ff27aa"
PLAN = "98c26932ec7a176508ade7aac5ff5e5f0e8d0ec96c9368f768f125221e7cab64"
SOURCES = (
    ("000912", "20140825", "cn-prior-sources-20261227/annual-days", None),
    ("002534", "20110107", "cn-issue-evidence-20261226/listings/additional", ("20101229", "20110110")),
    ("002629", "20200916", "cn-advanced-releases-20261227/notices", None),
    ("002715", "20140108", "cn-doc-evidence-20261226", None),
    ("002848", "20170116", "cn-advanced-releases-20261227/notices", None),
    ("600249", "20130817", "cn-prior-sources-20261227/annual-days", None),
    ("600249", "20130817", "cn-allocation-notices-20261227", ("20121027", "20140330")),
    ("600313", "20111018", "cn-listing-dates-20261227", ("20110914", "20111026")),
    ("600321", "20180411", "cn-advanced-preceding-20261227/same-day", None),
    ("600691", "20131228", "cn-prior-sources-20261227/additional", None),
)


def grouped(rows):
    found = defaultdict(list)
    for i, row in enumerate(rows):
        stamp = row["reported"]
        require(row["period"] < stamp < row["cutoff"] <= "20201130", "Wrong dated request")
        found[directory_symbol(row["symbol"], stamp), stamp].append(i)
    return dict(found)


def original(base, wanted, known):
    """Only take exact unfiltered searches matching the dated organization."""
    root = base / EVIDENCE.name / "raw"
    matched = defaultdict(dict)
    for meta in sorted(root.glob("*/*.json")):
        raw = json.loads(meta.read_bytes())
        if raw.get("url") != API or raw.get("http") != 200:
            continue
        args = raw["params"]
        code, _, org = args["stock"].partition(",")
        start, end = args["seDate"].replace("-", "").split("~")
        if (code, start) not in wanted or start != end or args.get("category") or args.get("searchkey"):
            continue
        page = int(args["pageNum"])
        batch = matched[code, start]
        require(known[code] == org and args == params(code, org, start, end, page) and page not in batch,
                "Different legacy organization or query")
        batch[page] = [meta.relative_to(root).as_posix(), pin(raw)]
    index = [[*key, sorted(r.values())] for key, r in sorted(matched.items())]
    require(len(index) == 23 and pin(index) == FIRST, "Different earlier searches")
    return matched


def read(meta, expected, legacy=None):
    header = json.loads(meta.read_bytes())
    path = meta.with_name(meta.name + ".gz")
    raw = gzip.decompress(path.read_bytes())
    sha = sha256(raw).hexdigest()
    require(header["http"] == 200 and header["url"] == API and header["params"] == expected
            and len(raw) <= 2**22, "Changed issuer search or unverified response")
    if legacy:
        require(header["sha256"] == sha and pin(header) == legacy, "Changed legacy issuer bytes")
        stamp = header["captured"]
    else:
        require(header["sha256"] == digest(path) and header.get("response", sha) == sha
                and pin(expected) == meta.stem, "Changed archived issuer bytes")
        stamp = header["received_at"]
    require(datetime.fromisoformat(stamp).utcoffset() is not None, "Missing public receipt time")
    return json.loads(raw), pin(header)


def check_page(data, index, total):
    size = data["totalAnnouncement"]
    rows = data.get("announcements") or []
    require(type(size) is int and 0 <= size <= 3000 and size == total and type(rows) is list
            and 1 <= index <= max(1, (size + 29) // 30)
            and len(rows) == min(30, size - 30 * (index - 1)), "Inconsistent number of records")
    return rows


def series(folder, code, org, day, span=None, legacy=None):
    first, last = span if span else (day, day)
    require(first <= day <= last and not (legacy and span), "Unrelated date range")
    pages, lines = [], []
    total = None
    for page in range(1, 101):
        args = params(code, org, first, last, page)
        if legacy:
            item, receipt = legacy[page]
            path = folder / item
        else:
            path, receipt = folder / (pin(args) + ".json"), None
        data, version = read(path, args, receipt)
        pages.append([pin(args), version])
        if total is None:
            total = data["totalAnnouncement"]
        for r in check_page(data, page, total):
            lines.append(publication(r, code, org, first, last))
        if page * 30 >= total:
            break
    require(len(lines) == total == len({r[1] for r in lines}) and (not legacy or len(legacy) == len(pages)),
            "Missing or repeated announcement")
    return sorted(r for r in lines if r[6] == day), pages


def compare(prior, rows, code, org, day):
    require(all(r[0] == code and r[5] == org and r[6] == day for r in rows), "Different company or date")
    present = {r[1]: r[:6] for r in rows}
    require(len(present) == len(rows) and all(v == present.get(k) for k, v in prior.items()),
            "Missing or conflicting earlier title")
    return {p: pin(r) for p, r in sorted(prior.items())}


def periodic(papers, key):
    code, stamp = key
    zone = timezone(timedelta(hours=8))
    return {p: r for p, r in papers[code].items()
            if datetime.fromtimestamp(r[3] / 1000, zone).strftime("%Y%m%d") == stamp}


def prepare(base):
    issues = load(base / ROOT / "missing", REGISTER)["records"]
    wanted = grouped(issues)
    require(len(wanted) == 121 and pin(sorted(wanted)) == ALL, "Changed missing company-days")
    _, _, known, papers, _, _ = inventory(base)
    require(all(c in known for c, _ in wanted), "No historical publisher")
    queries = original(base, wanted, known)
    held, origins = {}, defaultdict(list)

    def merge(key, name, evidence):
        lines, pages = evidence
        require(key in wanted and held.setdefault(key, lines) == lines, "Different day in retained archives")
        compare(periodic(papers, key), lines, key[0], known[key[0]], key[1])
        origins[key].append([name, pages])

    for (code, stamp), request in sorted(queries.items()):
        path = base / EVIDENCE.name / "raw"
        merge((code, stamp), EVIDENCE.name, series(path, code, known[code], stamp, legacy=request))
    for code, stamp, folder, span in SOURCES:
        merge((code, stamp), folder, series(base / folder / "directory", code, known[code], stamp, span))

    todo = sorted(wanted.keys() - held.keys())
    require(pin(sorted(held)) == REUSED and pin(todo) == MISSING and len(todo) == 91
            and len(held) == 30 and sum(map(len, held.values())) == 331, "Different existing archive")
    pending = [[c, known[c], d] for c, d in todo]
    trace = [[*k, wanted[k], pin(held[k]), origins[k]] for k in sorted(held)]
    plan = [[*k, wanted[k], pin(periodic(papers, k))] for k in sorted(wanted)]
    require([pin(v) for v in (pending, trace, plan)] == [PENDING, TRACE, PLAN],
            "Different issuer requests or historical support")
    return issues, wanted, known, papers, held, pending, trace, plan
