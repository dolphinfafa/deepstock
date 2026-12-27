"""Verify the 240 incomplete development histories by publication day, lifetime and original references."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import gzip
from hashlib import sha256
import json

from deepstock.data.store import digest
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.capture_cn_advanced_documents import SERVER, observation
from scripts.capture_cn_advanced_identity import COVERS
from scripts.capture_cn_preceding_covers import NAMES
from scripts.cn_advanced_directory import (
    API, DIRECTORIES, EVIDENCE, FOLDER, historical_identifiers,
)
from scripts.cn_monthly_exception_sources import calendar
from scripts.cn_monthly_exceptions import read
from scripts.cn_preceding_directory import EARLIER
from scripts.cn_public_reports import resolve
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_component_catalog import fits
from scripts.report_cn_dated_repairs import pin, require
from scripts.report_cn_filing_checks import RELISTINGS
from scripts.report_cn_interim_comparisons import ANNUALS, check_entry, full_report, norm
from scripts.report_cn_release_dates import ADDITIONS, LATE

MISSING = "cn-missing-chronology-20261227"
DIRECTORY = (*DIRECTORIES, FOLDER, FOLDER + "/organizations", EARLIER, COVERS, NAMES)
HISTORY = "8591c89e629d76888419476882dd39bf5ec7b0fdbd35ccc27b06f17b1ea2ea4f"
ORGS = "1f6e7181ff3ca3ed9ec4fae446043adb3cc569dfb1eda870592d875813adc4dc"
RECEIPTS = "a17e495bd47465ea8dc7c8a469997caec4302159e79ec77d4dad3f1ce811b929"
POSTINGS = "b0789fb4e1707e65f9a3f4ec1f4e75d1fe9213a448f36a7cbabae9bcbfae1207"
DOCUMENTS = "d8171eaabd53a637a164bad64e1d029f2e879d4138628575823022fb1d14bd90"
LEDGER = "2db279adf6e8a1ec7cde00aae68cb84ab82cabbc5953bc5bf763c68b9d22ca93"
COMPONENTS = "58be37ff9fcb1b840330c45db1c973bb819b52f969544cfe85998c0a28ab0e3d"


def verify_reference(row, version, docs):
    code, cut = row["code"], row["cutoff"]
    owner, cells, amounts, alert = version
    require(day(cut) <= "20201130" and owner == code and amounts["joined"] is None and alert is None
            and row["history"] in calendar.GAPS and row["exchange_code"] == exchange_symbol(code, cut)
            and bool(row["documentary_sum"]) == bool(docs), "Different unresolved earnings")
    if row["history"] == "absent":
        require(code in RELISTINGS and cut < RELISTINGS[code][1] and not any(cells.values()) and docs,
                "Wrong historical exchange lifetime")
    else:
        gaps = [k for k, _, d, *_ in cells["joined"] if d is None]
        require(len(gaps) == 1 and row["history"] != "absent", "Unexpected missing role")
    if not docs:
        require(row["status"] in ("same_day", "later")
                and [(k, p) for k, p, d, *_ in cells["joined"] if not d] == [("annual", "20191231")],
                "Wrong missing annual")
        return
    require("current" in docs and roles(docs["current"]["period"]) == {k: v["period"] for k, v in docs.items()}
            and DIGEST.fullmatch(row["documentary_sum"]), "Wrong documentary calculation")
    for k, v in docs.items():
        d = v["published"]
        require(day(v["period"]) < day(d) < cut and v["code"] == exchange_symbol(code, d)
                and DIGEST.fullmatch(v["token"]) and v["citations"] and v["citations"][0]["issued"] == d
                and all(d <= p["issued"] < cut for p in v["citations"]) and not v["anchors"],
                "Unverified original publication")
        if v["source"] in ("former_comparative", "prior_comparison"):
            require(k == "interim" and v["period"] == "20100930" and d == docs["current"]["published"],
                    "Comparative cannot be backdated")
    if cells["joined"]:
        for name, period, d, key, *_ in cells["joined"]:
            doc = docs[name]
            require(doc["period"] == period and (not d or (d, key) == (doc["published"], doc["token"])),
                    "Changed known component")


def population(base):
    fixed, stream, repairs = read(base)
    keys = {(r[0], r[1]): (r[2], r[5], r[6]) for r in fixed["records"] if r[2] in calendar.GAPS}
    cases, late, terms, codes = [], {}, {}, set()
    for row in repairs["records"]:
        if row["history"] not in calendar.GAPS:
            continue
        code, cut, pointer = row["code"], row["cutoff"], row["evidence"]
        reference = repairs["references"][pointer]
        state, docs = reference
        data = stream["versions"][state]
        require(pin(data) == state and pin(reference) == pointer
                and keys.pop((code, cut), None) == (row["history"], state, pointer), "Different archive references")
        verify_reference(row, data, docs)
        codes.add(code[:6])
        for k, v in docs.items():
            codes.add(v["code"][:6])
            key = (code[:6], v["period"], v["published"], v["token"])
            terms.setdefault(key, []).append([cut, k, code])
        if not docs:
            late.setdefault(code, []).append(cut)
        cases.append((row, data, docs))
    require(not keys and len(cases) == 240 and len(late) == 91 and sum(map(len, late.values())) == 143
            and len(terms) == 49 and sum(map(len, terms.values())) == 287
            and pin([[*k, v] for k, v in sorted(terms.items())]) == COMPONENTS,
            "Different documented months or missing terms")
    history, orgs, excluded = historical_identifiers(base, codes, DIRECTORY)
    require(not excluded and len(orgs) == len(codes) == 97 and len(set(orgs.values())) == 96
            and orgs["001872"] == orgs["000022"] and pin(history) == HISTORY and pin(orgs) == ORGS,
            "Changed organizational identities")
    return cases, late, terms, orgs


def annual_page(file, header, legacy, org):
    args = header["params"]
    c = args["stock"].split(",")[0]
    first, last = args["seDate"].split("~")
    expected = dict(stock=c + "," + org, category=ANNUALS, column="szse", isHLtitle="false",
                    pageNum="1", pageSize="30", plate="", seDate=args["seDate"], searchkey="", secid="",
                    sortName="", sortType="", tabName="fulltext", trade="")
    received = header["captured" if legacy else "received_at"]
    require(args == expected and header["url"] == API and header["http"] == 200
            and datetime.fromisoformat(received).tzinfo and "2010-01-01" <= first <= "2020-01-01"
            and last == "2020-12-31", "Incorrect annual search")
    path = file.with_name(file.name + ".gz")
    data = gzip.decompress(path.read_bytes())
    sha = sha256(data).hexdigest() if legacy else digest(path)
    require(sha == header["sha256"] and (legacy or pin(args) == file.stem), "Changed annual archive")
    body = json.loads(data)
    count, rows = body["totalAnnouncement"], body["announcements"]
    require(type(count) is int and len(rows) == len({v["adjunctUrl"] for v in rows}) == count <= 30,
            "Incomplete annual search")
    results = {}
    for r in rows:
        entry = [c, r["adjunctUrl"], r["announcementTitle"], r["announcementTime"]]
        require(c == r["secCode"] and org == str(r["orgId"]), "Different historical issuer on annual title")
        if entry[1].startswith("finalpage/2020"):
            check_entry(entry, c)
            results[entry[1]] = entry
    return results, [count, len(rows), sha]


def original_dates(base, late, orgs):
    symbols = {k[:6] for k in late}
    initial = base / EVIDENCE.name / "raw"
    titles, checks = {}, {}
    for folder in (initial, base / ADDITIONS.name / "directory", base / LATE / "directory"):
        legacy = folder == initial
        for f in sorted(folder.glob("*/*.json" if legacy else "*.json")):
            header = json.loads(f.read_bytes())
            if header.get("http") != 200 or header.get("url") != API:
                continue
            args = header["params"]
            code = args["stock"].split(",")[0]
            if (code not in symbols or args["category"] != ANNUALS or args["seDate"][:10] > "2020-01-01"
                    or not args["seDate"].endswith("2020-12-31")):
                continue
            require(code not in titles, "Duplicate source search")
            results, receipt = annual_page(f, header, legacy, orgs[code])
            titles[code] = results
            checks[(f.parent.parent.name if legacy else folder.parent.name, code, args["seDate"])] = {1: receipt}
    require(titles.keys() == symbols and pin(titles) == POSTINGS and sum(map(len, titles.values())) == 213
            and pin([[list(k), sorted(v.items())] for k, v in sorted(checks.items())]) == RECEIPTS,
            "Changed public chronology")
    return titles


def separate(entries):
    full, summaries, other = {}, {}, {}
    for path, entry in entries.items():
        title = norm(entry[2])
        if fits(entry, "20191231"):
            full[path] = entry
        elif "\u6458\u8981" in title and full_report(title.replace("\u6458\u8981", ""), "20191231"):
            summaries[path] = entry
        else:
            other[path] = entry
    require(full and summaries and min(full)[10:20] == min(summaries)[10:20],
            "Unknown date or different initial annual and summary")
    return full, summaries, other


def inventory(base):
    cases, late, _, orgs = population(base)
    postings = original_dates(base, late, orgs)
    sheets, ledger, rows = {}, {}, {}
    counts = Counter()
    for code, batch in postings.items():
        full, summaries, unused = separate(batch)
        sheets[code] = (full, summaries, unused)
        counts.update(full=len(full), summaries=len(summaries), ignored=len(unused))
        require(not rows.keys() & full.keys(), "Non-unique annual report")
        rows.update(full)
    require(counts == {"full": 112, "summaries": 96, "ignored": 5} and pin(rows) == DOCUMENTS,
            "Different original selection")
    for p in sorted(rows):
        result = resolve(p, [base / folder for folder in SERVER])
        require(result, "Original report absent")
        ledger[p] = observation(*result)
    require(pin(ledger) == LEDGER and sum(v[-1] for v in ledger.values()) == 784525340, "Original receipt changed")
    return cases, late, sheets, rows, ledger
