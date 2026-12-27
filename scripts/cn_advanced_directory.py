"""Recover public release intervals for the C1 development cases with an advanced fiscal period."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
import gzip
from hashlib import sha256
import json
import re

from deepstock.data.store import digest
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.capture_cn_panel_inputs import Archive, DEFAULT, reference, requests_for
from scripts.cn_issuer_directory import catalog, inspect
from scripts.cn_listing_directory import API, DIRECTORIES, EVIDENCE, params, publication, read_page, window as all_notices
from scripts.cn_prior_directory import FOLDER as PRIOR, window
from scripts.cn_release_stream import DIGEST, day, roles
from scripts.report_cn_component_catalog import CATEGORIES, DOCUMENTS
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_interim_comparisons import check_entry
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_release_stream import AREA, REGISTER, pin, require

FOLDER = "cn-advanced-releases-20261227"
MONTHS = "dbc9af51a17ff5b7055d1540b9e47708d304387824e713f5ae54dffefc53d673"
ROLES = "fd1b3772daef659315a096a244db78d1fe539b3910c18dd38c1439d78ffd07f6"
SOURCES = "24e89966ab1564c3245754d1f3a6cab8980a138b1e09606d8ee37a08cdaa9a5a"
EXCLUDED = {
    ("002200", "finalpage/2009-10-30/57227716.PDF"),
    ("002144", "finalpage/2009-10-29/57221376.PDF"),
    ("600522", "finalpage/2009-10-24/57196342.PDF"),
    ("600966", "finalpage/2014-06-24/cninfo1200003297.js"),
    ("600966", "finalpage/2014-06-24/cninfo1200003296.js"),
    ("000751", "finalpage/2014-06-26/cninfo1200007989.js"),
}
ADVANCES = {"advanced_period": 2099, "new_period_addition": 351, "new_gap": 37}
NAME_DAYS = "5f5c5e301d460751aa83862ff7e069ee612aa38d61d37deb01aa992d9e9c9d8a"


def group(stream):
    records, roll, seen = [], defaultdict(list), set()
    for code, cut, label, _, version in stream["records"]:
        if label not in ADVANCES:
            continue
        ref = stream["versions"][version]
        require(pin(ref) == version, "Changed fiscal source")
        owner, state, _, _ = ref
        newer, original = state["joined"], state["1"]
        latest = newer[0][1]
        require(owner == code and (code, cut) not in seen and latest > original[0][1] and newer[0][4] == ["5"]
                and {r[0]: r[1] for r in newer} == roles(latest) and newer[0][0] == "current"
                and len(roles(latest)) == len(newer), "Unexpected fiscal advance")
        seen.add((code, cut))
        records.append([code, cut, label, version])
        empty = []
        for role, period, stamp, token, *_ in newer:
            if stamp is None:
                require(token is None, "Value without release")
                empty.append(role)
                continue
            require("20100101" <= day(period) < day(stamp) < day(cut) <= "20201231"
                    and token and DIGEST.fullmatch(token) and exchange_symbol(code, stamp) == code
                    and exchange_symbol(code, cut) == code, "Wrong release date, name or token")
            roll[code[:6], period, stamp, token].append([cut, role, code])
        require(empty == (["annual"] if label == "new_gap" else []), "Changed missing component")
    return records, dict(roll)


def population(base):
    stream = load(base / AREA / "stream", REGISTER)
    records, roll = group(stream)
    require(Counter(r[2] for r in records) == ADVANCES and len(roll) == 2069 and pin(records) == MONTHS
            and pin([[*k, v] for k, v in sorted(roll.items())]) == ROLES, "Changed development scope")
    return records, roll


def historical_identifiers(base, subjects, directories):
    """Read only dated PDF identifiers from previously registered, immutable search trees."""
    legacy = base / EVIDENCE.name / "raw"
    history, known, exclusions = {}, {}, []
    for folder in [base / k / "directory" for k in directories] + [legacy]:
        for meta in sorted(folder.glob("*/*.json" if folder == legacy else "*.json")):
            head = json.loads(meta.read_bytes())
            if head.get("http") != 200 or head.get("url") != API:
                continue
            path = meta.with_name(meta.name + ".gz")
            raw = gzip.decompress(path.read_bytes())
            batch = [r for r in json.loads(raw).get("announcements") or [] if r["secCode"] in subjects]
            if not batch:
                continue
            args = head["params"]
            version = sha256(raw).hexdigest() if folder == legacy else digest(path)
            require(head["sha256"] == version and (folder == legacy or pin(args) == meta.stem),
                    "Changed historical organization archive")
            first, last = (s.replace("-", "") for s in args["seDate"].split("~"))
            for row in batch:
                code, org = row["secCode"], str(row["orgId"])
                line = [code, row["adjunctUrl"], row["announcementTitle"], row["announcementTime"]]
                if (code, line[1]) in EXCLUDED:
                    exclusions.append((code, line[1]))
                    continue
                stamp = check_entry(line, code)
                target = args["stock"]
                if folder == legacy and target == "001872," + org and code == "000022":
                    require(exchange_symbol("001872.SZ", stamp) == code + ".SZ", "Wrong historical alias date")
                    target = code + "," + org
                require("20100101" <= first <= stamp <= last <= "20201231" and row["orgId"]
                        and re.fullmatch("[0-9A-Za-z]+", org) and (not target or target == code + "," + org)
                        and known.setdefault(code, org) == org, "Changed historical identity")
            history[meta.relative_to(base).as_posix()] = [pin(args), version]
    return history, known, exclusions


def seeds(base, subjects):
    history, known, exclusions = historical_identifiers(base, subjects, DIRECTORIES)
    require(pin(history) == SOURCES and sorted(exclusions) == sorted(EXCLUDED) and len(known) == 486,
            "Different baseline for organization lookup")
    return known


def active(rows, stamp):
    eligible = {r["name"] for r in rows if r["start_date"] <= stamp <= (r["end_date"] or "99991231")
                and (not r["ann_date"] or r["ann_date"] < stamp)}
    if len(eligible) == 1 and all(eligible):
        return next(iter(eligible))


def legal_options(root, roll, missing):
    archive = Archive(root)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Changed development issuer archive")
    requested = defaultdict(list)
    for (code, p, d, _), uses in roll.items():
        if code in missing and any(r[1] == "current" for r in uses):
            requested[code].append((d, p))
    selection = defaultdict(list)
    for req in requests_for("issuers", "development", days, names):
        symbol = req.params["ts_code"]
        if req.api != "namechange" or symbol[:6] not in requested:
            continue
        rows, version = archive.read(req)
        require(version == versions[req.key] and all(r["ts_code"] == symbol for r in rows),
                "Unverified historical name")
        for stamp, period in sorted(requested[symbol[:6]]):
            if name := active(rows, stamp):
                selection[symbol[:6]].append((stamp, period, name))
    return dict(selection)


def choices(root, roll, missing):
    selection = legal_options(root, roll, missing)
    require(selection.keys() == missing and pin(selection) == NAME_DAYS, "Different dated name selection")
    return dict(selection)


def search(root, code, name, stamp, lookup, client):
    batch = []
    total = None
    for page in range(1, 11):
        args = dict(params(code, "lookup", stamp, stamp, page), searchkey=name, stock="")
        body, receipt = read_page(root, args, client)
        lookup[pin(args)] = receipt
        rows = body.get("announcements") or []
        if total is None:
            total = body["totalAnnouncement"]
        require(type(total) is int and 0 <= total <= 300 and total == body["totalAnnouncement"]
                and len(rows) == min(30, total - len(batch)), "Incomplete dated search")
        batch.extend(rows)
        if total == len(batch):
            break
    require(total == len({(r["secCode"], r["adjunctUrl"]) for r in batch}), "Repeated dated result")
    return identify(batch, code, name, stamp)


def identify(batch, code, name, stamp):
    match, orgs = set(), set()
    for r in batch:
        if r["secCode"] != code:
            continue
        row = publication(r, "", "", stamp, stamp)
        orgs.add(row[5])
        if r["secName"] == name and row[7] == "dated":
            match.add(row[5])
    require(len(orgs) <= 1 and all(re.fullmatch("[0-9A-Za-z]+", v) for v in orgs), "Competing issuers")
    return next(iter(match), None)


def discover(base, roll, client=None, *, progress=False):
    subjects = {k[0] for k in roll}
    known = seeds(base, subjects)
    options = choices(base / DEFAULT.name, roll, subjects - known.keys())
    lookup, root = {}, base / FOLDER / "organizations"
    for code, group in sorted(options.items()):
        for stamp, _, name in group:
            if org := search(root, code, name, stamp, lookup, client):
                known[code] = org
                break
        if progress:
            print(json.dumps(dict(known=len(known), queries=len(lookup))), flush=True)
    return known, lookup


def ordinal(stamp):
    return date.fromisoformat(day(stamp)).toordinal()


def ranges(days):
    """Collapse sorted days without including any unrequested intervening day."""
    out = []
    for n in sorted(days):
        if not out or n > out[-1][1] + 1:
            out.append([n, n])
        else:
            out[-1][1] = n
    return [tuple(date.fromordinal(n).strftime("%Y%m%d") for n in row) for row in out]


def coverage(roll):
    out = defaultdict(set)
    for (code, p, stamp, _), uses in roll.items():
        last = max(r[0] for r in uses)
        require("20100101" <= p < stamp < last <= "20201231", "Unexpected released interval")
        out[code].update(range(ordinal(p) + 1, ordinal(last) + 1))
    return dict(out)


def add(batch, code, org, wanted, papers):
    for row in batch:
        require(row[0] == code and str(row[5]) == org, "Wrong historical organization")
        if ordinal(row[1][10:20].replace("-", "")) in wanted:
            require(papers.setdefault(row[1], row) == row, "Different versions for a single report path")


def reuse(base, wanted, known, *, trees=(DOCUMENTS, PRIOR)):
    remaining = {c: set(v) for c, v in wanted.items()}
    papers, spans, proofs = {c: {} for c in wanted}, {}, {}
    for tree in trees:
        existing = catalog(base / tree)
        for (code, dates, category), group in sorted(existing.items()):
            if category != CATEGORIES or code not in wanted:
                continue
            first, last = (s.replace("-", "") for s in dates.split("~"))
            interval = range(ordinal(first), ordinal(last) + 1)
            if remaining[code].isdisjoint(interval):
                continue
            batch, saved = inspect(existing, code, first, last, category)
            require(all(v[1] == known[code] for v in group.values()), "Unverified issuer search")
            add(batch, code, known[code], wanted[code], papers[code])
            remaining[code].difference_update(interval)
            spans[code, first, last] = tree
            for key, ver in saved.items():
                require(proofs.setdefault(key, ver) == ver, "Changing public receipt")
    gaps = [(code, a, b) for code, days in sorted(remaining.items()) for a, b in ranges(days)]
    return gaps, papers, sorted([*k, v] for k, v in spans.items()), proofs


IDENTITIES = "dace320aa139d6449b62f804c34a5dcefd9ba736922bf012ec5bfdb573601798"
LOOKUP = "5a2965d0b2dbc27c5606394d65b2edad7fd126db70a03cea35cb6fe0900f0c73"
EARLIER = "80d2ede5dd015866534b1ccbe53a6f4960346ddef9406601d9351c632220373a"
GAPS = "d4b75b7a2290e39938946ebb236a48ce26b6274c5294e2845a96d961f8743320"


def schedule(base, roll):
    known, lookup = discover(base, roll)
    require(pin(known) == IDENTITIES and len(set(known.values())) == len(known) == 504
            and pin(lookup) == LOOKUP and len(lookup) == 19, "Unverified issuer selection")
    wanted = coverage(roll)
    gaps, papers, spans, proofs = reuse(base, wanted, known)
    require(len(proofs) == 257 and pin(proofs) == EARLIER and len(spans) == 200
            and len(gaps) == 418 and pin(gaps) == GAPS
            and sum(map(len, wanted.values())) == 248425, "Different prior coverage")
    return known, wanted, gaps, papers


def inventory(base, roll, client=None, *, progress=False):
    known, wanted, gaps, papers = schedule(base, roll)
    root = base / FOLDER
    require(not any(root.rglob("refused.json")), "Review refused history searches first")
    receipts = {}
    for i, (code, first, last) in enumerate(gaps, 1):
        batch, hashes = window(root, code, known[code], first, last, CATEGORIES, client)
        require(not (receipts.keys() & hashes.keys()), "Repeated historical query")
        receipts.update(hashes)
        add(batch, code, known[code], wanted[code], papers[code])
        if progress and (i <= 2 or i % 20 == 0 or i == len(gaps)):
            print(json.dumps(dict(intervals=i, pages=len(receipts), reports=sum(map(len, papers.values())))),
                  flush=True)
    require(all(papers.values()), "No surviving record for an issuer")
    return papers, receipts


REUSE = ("002450", "20190718")
NOTICES = (("000755", "20171121"), ("002575", "20200623"), ("002629", "20200916"),
           ("002848", "20170116"), ("601901", "20110809"), ("603042", "20180426"))


def supplement(base, roll, client=None):
    requested = {(code, stamp) for (code, _, stamp, _) in roll}
    require(set(NOTICES) | {REUSE} <= requested, "Unexpected additional issuer date")
    known, _ = discover(base, roll)
    require(pin(known) == IDENTITIES, "Different historical keys")
    listings, proofs = {}, {}
    prior = catalog(base / DOCUMENTS)
    code, stamp = REUSE
    previous, pages = inspect(prior, code, stamp, stamp, "")
    require(all(r[0] == code and str(r[5]) == known[code] for r in previous), "Earlier issuer mismatch")
    listings[code] = [r[:5] for r in previous]
    proofs.update(pages)
    for code, stamp in NOTICES:
        batch, pages, total = all_notices(base / FOLDER / "notices", code, known[code], stamp, stamp, client)
        require(len(batch) == total and all(r[6] == stamp and r[7] == "dated" for r in batch),
                "Additional announcement date conflict")
        listings[code] = [r[:5] for r in batch]
        proofs.update(pages)
    return listings, proofs
