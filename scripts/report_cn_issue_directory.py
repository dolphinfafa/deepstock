"""Read complete issuer directory receipts for the fixed development listing and notice checks."""
from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date, timedelta
import gzip
import json
from pathlib import Path

from deepstock.data.store import digest
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.cn_issuer_directory import catalog, inspect
from scripts.cn_public_reports import collect
from scripts.report_cn_name_windows import sources
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_first_listings import ISSUES
from scripts.report_cn_interim_comparisons import API, check_entry, norm, pinned
from scripts.report_cn_statement_evidence import require

FIRST = "2b146c94fe0df2ac719f20f54b0834abcea7876d5756e7edf1462eaff95beea1"
POPULATION = "d58228b9e9c9ee02306ee3fc1b6e8af72bfc8cfaf789ac49a7b6002ec69fa2a6"
INTERVALS = "3d85fcb35d4dec48978f658380dd930ad2560219bfb9bda6202d3f2d8eadfcc0"
LISTING = "\u4e0a\u5e02\u516c\u544a\u4e66"
ADDITIONAL = (
    ("\u6062\u590d\u4e0a\u5e02", "2020-08-03", "2020-08-17", "600610"),
    ("\u6062\u590d\u4e0a\u5e02", "2020-12-01", "2020-12-16", "000995"),
    ("\u9000\u5e02\u6574\u7406", "2019-05-15", "2019-05-28", "600401"),
    ("\u9000\u5e02\u6574\u7406", "2020-10-26", "2020-11-06", "000939"),
)
PRIOR = {"002607": "20110810", "002640": "20111208", "603579": "20170111", "002807": "20160902"}
TITLES = "2793de5999f22e96f19d232cc238d2f3aece1b3f461ce9c0d4210d7aba2f32dc"
FOLLOW_UP = "82112690eb0142f05c7bf374440846b1e5a9b46e63e1681981694823de4fcaee"
PAGES = "aaabd4809a1f645f6fd2900862fcd6d6651303bd6590748d25a69938d8e698ed"


def windows(days):
    """Merge into a union of calendar days and split at gaps or after sixteen dates."""
    required = set()
    for stamp in days:
        d = date.fromisoformat(stamp)
        require(2010 <= d.year <= 2020, "Outside development search")
        for offset in range(13):
            if (day := d - timedelta(days=offset)) >= date(2010, 1, 1):
                required.add(day)
    periods = []
    for d in sorted(required):
        if not periods or (d - periods[-1][0]).days > 15 or (d - periods[-1][1]).days != 1:
            periods.append([d, d])
        else:
            periods[-1][1] = d
    return [(a.isoformat(), b.isoformat()) for a, b in periods]


def register(root):
    evidence = root.parent / "evidence" / (FIRST + ".json.gz")
    original = json.loads(gzip.decompress(evidence.read_bytes()))
    require(pin(original) == FIRST and not original["strategy_input_approved"], "Different listing population")
    targets = [r for r in original["records"] if r["direction"] != "inside"
               or r["state"] != "exact" or r["supplement"] == "wide_pair"]
    companies = {r["symbol"][:6]: r for r in targets}
    intervals = windows(r["day"] for r in targets)
    require(len(companies) == len(targets) == 362 and pin(targets) == POPULATION and pin(intervals) == INTERVALS,
            "Different date, identity or window")
    for symbol, day in PRIOR.items():
        require([r["day"] for r in original["records"] if r["symbol"][:6] == symbol] == [day],
                "Different prelisting issuer")
    return companies, intervals


def params(term, first, last, i, stock=""):
    require("2010-01-01" <= first <= last <= "2020-12-31"
            and (date.fromisoformat(last) - date.fromisoformat(first)).days <= 15
            and 1 <= i <= 32, "Out-of-scope page")
    return dict(category="", column="szse", isHLtitle="false", pageSize="30", plate="", seDate=first + "~" + last,
                searchkey=term, secid="", sortName="", sortType="", stock=stock, tabName="fulltext", trade="", pageNum=str(i))


def query(root, term, first, last, proofs, stock=""):
    records = []
    total = None
    for i in range(1, 33):
        request = params(term, first, last, i, stock)
        key = pin(request)
        path = root / "directory" / (key + ".json.gz")
        info = json.loads(path.with_suffix("").read_bytes())
        require(info["http"] == 200 and info["url"] == API and info["params"] == request
                and info["sha256"] == digest(path) and info["received_at"], "Unverified issuer directory")
        require(proofs.setdefault(key, info["sha256"]) == info["sha256"], "Unstable issuer directory page")
        body = json.loads(gzip.decompress(path.read_bytes()))
        if total is None:
            total = body["totalAnnouncement"]
        require(type(total) is int and total >= 0 and body["totalAnnouncement"] == total, "Different directory totals")
        batch = body.get("announcements") or []
        require(len(batch) == min(30, total - len(records)), "Incomplete directory page")
        for r in batch:
            row = [r[k] for k in ("secCode", "adjunctUrl", "announcementTitle", "announcementTime",
                                  "adjunctSize", "orgId")]
            require(first <= row[1][10:20] <= last and (not stock or stock == row[0] + "," + str(row[5])),
                    "Wrong directory issuer or date")
            records.append(row)
        if len(records) == total:
            break
    require(len({(r[0], r[1]) for r in records}) == len(records) == total, "Incomplete or repeated issuer record")
    return records


def matches(row, code, day):
    released = check_entry(row[:4], code)
    require(row[5] and day and code and row[4] is not None, "Unidentified listing announcement")
    return 0 <= (date.fromisoformat(day) - date.fromisoformat(released)).days <= 12


def directory(root):
    companies, intervals = register(root)
    proofs = {}
    hits, special, counts = defaultdict(list), defaultdict(list), []
    for term, a, b, selected in [*((LISTING, a, b, None) for a, b in intervals), *ADDITIONAL]:
        rows = query(root, term, a, b, proofs)
        counts.append([term, a, b, len(rows)])
        for r in rows:
            symbol = r[0]
            if selected:
                if symbol == selected:
                    check_entry(r[:4], selected)
                    special[symbol].append(r)
            elif symbol in companies and matches(r, symbol, companies[symbol]["day"]):
                hits[symbol].append(r)
    result = dict(issuers=hits, special=special, counts=counts)
    prior, samples = {}, []
    for c, d in sorted(PRIOR.items()):
        first, last = windows([d])[0]
        overlap = [(a, b) for a, b in intervals if a <= first and last <= b]
        a, b = overlap[0] if overlap else (first, last)
        rows = query(root, LISTING, a, b, proofs)
        prior[c] = [r for r in rows if r[0] == c and matches(r, c, d)]
        samples.append([c, a, b, len(rows)])
        if c in companies:
            require(hits.get(c, []) == prior[c], "Prior issuer changed between queries")
    return companies, result, dict(issuers=prior, counts=samples), proofs


def verified(root):
    companies, data, prior, proofs = directory(root)
    require(pin(proofs) == PAGES and pin(data) == TITLES and pin(prior) == FOLLOW_UP,
            "Unreviewed issuer listing directory")
    require(pinned(root / ("titles-" + TITLES + ".json"), TITLES) == data
            and pinned(root / ("prior-" + FOLLOW_UP + ".json"), FOLLOW_UP) == prior,
            "Listing receipts and directory differ")
    return companies, data, prior, proofs


TRADE_GROUP = "a8bedb2bdead79ffb92aad18bcbe9a58b725661f312213e2e8dc5b897702417b"
TRADE_PAGES = "a9f8788ca7eed16cb97989ff820a5a0a51fc3df979e2e2f0088824ff021cc67b"
STATUS = "cn-session-evidence-20261226"
RELISTED = {"601975", "601399"}
WITHDRAWN = {"002611", "002705"}
SUPPLEMENT = "463fc08cc97148e47f2ac9ca1c9b7f2443c6e6c3c875d62ea5650f00f8f5fd7e"
SUPPLEMENT_PAGES = "1aaafde6fa431f5b59c592da3be3cb9f873a32b376eb3471c5cdc73db2e352c3"


def other_notices(base):
    groups = catalog(base / STATUS / "trade-notices")
    rows, certificates = {}, {}
    for c, first, end in [("600656", "20160509", "20160516"), ("600898", "20100120", "20100302")]:
        rows[c], proofs = inspect(groups, c, first, end, "")
        certificates.update(proofs)
    require(pin(rows) == TRADE_GROUP and pin(certificates) == TRADE_PAGES, "Unreviewed trading notice")
    return rows


def follow_up(root, companies, data):
    original = data["issuers"]
    require(set(companies) - set(original) == RELISTED and
            {c for c, group in original.items() if all("\u5df2\u53d6\u6d88" in r[2] for r in group)} == WITHDRAWN,
            "Unexpected population without extant listing titles")
    supplement, proofs = {}, {}
    for c in sorted(RELISTED | WITHDRAWN):
        end = date.fromisoformat(companies[c]["day"])
        first = (end - timedelta(days=12)).isoformat()
        term = "\u91cd\u65b0\u4e0a\u5e02" if c in RELISTED else ""
        org = "" if term else c + "," + str(original[c][0][5])
        rows = query(root, term, first, end.isoformat(), proofs, org)
        supplement[c] = [r for r in rows if r[0] == c and matches(r, c, companies[c]["day"])]
    return supplement, proofs


def supplementary(root, companies, data):
    supplement, proofs = follow_up(root, companies, data)
    require(pin(supplement) == SUPPLEMENT and pin(proofs) == SUPPLEMENT_PAGES, "Changed secondary directory")
    return supplement, proofs


FOLLOW_DOCS = {"1205714481", "1205696113", "1207904645", "1207878481", "59839044", "59883795",
               "63471090", "63501371", "63506129"}
ORDER = "6135a9fdf411036a64e131675fe8db10ca397c2ae224f78840c2a684df05e645"
FILES = "b74cbb7578ab0ea9fc07d45bcda24269830a21aaaf8eb9fe1e17be2115c281f0"
DIRECTORY = "324f9e63597ec3b16382cf83b4ad84b9cd22e3d153d93d34c5230b2de91553b9"
RECEIPTS = "f624d25c1cba834ca257a4a83630d36a138d7326d505d7a93e9b5fd7062cd25b"


def select(data, prior, follow, other):
    """Keep the main, companion and cancelled issues. Collapse only identical paths."""
    chosen = {}
    for batch in (data["issuers"], prior["issuers"]):
        for code, rows in batch.items():
            for r in rows:
                require("\u4e0a\u5e02\u516c\u544a\u4e66" in norm(r[2]) and code == r[0] and chosen.setdefault(r[1], r) == r,
                        "Changed share listing title")
    for batch, keys in [
        (data["special"], {"1208182631", "1208149410", "1208911778", "1208902001", "1208871266", "1208871265",
                           "1206306632", "1206282893", "1208691071", "1208638220"}),
        (other, {"1202317888", "1202316080", "57633046", "57561077"}),
        (follow, FOLLOW_DOCS),
    ]:
        rows = [r for records in batch.values() for r in records if Path(r[1]).stem in keys]
        require(len(rows) == len(keys) and {Path(r[1]).stem for r in rows} == keys, "Missing issuer notice")
        for r in rows:
            require(check_entry(r[:4], r[0]) and chosen.setdefault(r[1], r) == r, "Changed issuer notice")
    return dict(sorted(chosen.items()))


def reuse(base):
    return [*sources(base), base / STATUS / "name-windows"]


def selection(base):
    root = base / ISSUES / "listings"
    companies, main, prior, page_hashes = verified(root)
    more, pages = supplementary(root, companies, main)
    special = other_notices(base)
    chosen = select(main, prior, more, special)
    return companies, main, prior, more, special, chosen, {**page_hashes, **pages}


def report(base, *, fetch=False):
    companies, main, prior, more, other, picked, pages = selection(base)
    require(pin(list(picked)) == ORDER and pin(picked) == FILES and pin(pages) == DIRECTORY,
            "Unreviewed notices")
    inventory = collect(list(picked), base / ISSUES / "listings", reuse(base), "listing", fetch=fetch)
    require(inventory == RECEIPTS, "Changed issuer document receipts")
    return dict(population=len(companies), primary=len(main["issuers"]), intervals=len(main["counts"]),
                directory=sum(r[-1] for r in main["counts"]), pages=len(pages),
                papers=sum(map(len, main["issuers"].values())), companion=len(prior["issuers"]),
                supplemental=len(more), trade_issuers=len(other), documents=len(picked), inventory=inventory,
                order=ORDER, directory_sha256=pin(pages), holdout_locked=True,
                strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(args.base, fetch=args.fetch), sort_keys=True))
