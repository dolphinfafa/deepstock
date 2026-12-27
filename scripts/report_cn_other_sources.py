"""Check archived C1 public directories and receipts on both collecting hosts, with no new requests."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import gzip
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.cn_issuer_directory import metadata
from scripts.cn_public_reports import resolve
from scripts.report_cn_advanced_periods import CAUTION, relative, selected
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_interim_comparisons import ANNUALS, API, CATEGORIES, PERIODS, SECURITY, check_entry, naming, norm
from scripts.report_cn_other_additions import DIGEST, FOLDER, SAFETY, pin, require
from scripts.report_cn_vintage_bridge import EVIDENCE

DEFAULT = Path("artifacts/research")
HISTORY = "6104896b0739dcb3f638f2b01bdc153bef4234a40fe040da572181ebfa23724e"
REQUEST = "17818a9691182838fb11d23a4bf7fb2e9084365e4b71e8c824dcd0bbb464666b"
SEARCHES = [
    "cn-advanced-identity-20261227",
    "cn-advanced-preceding-20261227",
    "cn-advanced-preceding-20261227/same-day",
    "cn-advanced-releases-20261227",
    "cn-advanced-releases-20261227/notices",
    "cn-advanced-releases-20261227/organizations",
    "cn-allocation-notices-20261227",
    "cn-band-announcements-20261227",
    "cn-comparative-identity-20261227",
    "cn-comparative-periods-20261227",
    "cn-comparative-periods-20261227/day-index",
    "cn-comparative-periods-20261227/organizations",
    "cn-comparative-periods-20261227/unfiltered",
    "cn-component-evidence-20261226",
    "cn-contemporary-identity-20261227",
    "cn-doc-evidence-20261226",
    "cn-earlier-reports-20261227",
    "cn-halt-evidence-20261226",
    "cn-halt-special-20261226",
    "cn-issue-evidence-20261226/listings",
    "cn-issue-evidence-20261226/listings/additional",
    "cn-late-evidence-20261226",
    "cn-listing-dates-20261227",
    "cn-missing-chronology-20261227",
    "cn-missing-chronology-20261227/ipo",
    "cn-preceding-identity-20261227",
    "cn-prior-sources-20261227",
    "cn-prior-sources-20261227/additional",
    "cn-prior-sources-20261227/annual-days",
    "cn-prior-sources-20261227/organizations",
    "cn-prior-sources-20261227/previous",
    "cn-session-evidence-20261226/trade-notices",
    "cn-turnover-evidence-20261227",
    "cn-turnover-evidence-20261227/older",
]
ORIGINALS = {
    "server": [
        "cn-allocation-notices-20261227",
        "cn-component-evidence-20261226",
        "cn-contemporary-identity-20261227",
        "cn-doc-evidence-20261226",
        "cn-earlier-reports-20261227",
        "cn-former-reports-20261226",
        "cn-halt-evidence-20261226",
        "cn-halt-special-20261226",
        "cn-issue-evidence-20261226/listings",
        "cn-issuer-evidence-20261225",
        "cn-late-evidence-20261226",
        "cn-missing-chronology-20261227/ipo",
        "cn-missing-original-20261227",
        "cn-session-evidence-20261226/name-windows",
        "cn-turnover-evidence-20261227",
        "cn-turnover-evidence-20261227/older",
    ],
    "quantitative": [
        "cn-advanced-identity-20261227",
        "cn-advanced-preceding-20261227",
        "cn-advanced-reports-20261227",
        "cn-band-announcements-20261227",
        "cn-comparative-cover-20261227",
        "cn-comparative-identity-20261227",
        "cn-comparative-periods-20261227",
        "cn-comparative-periods-20261227/dated-leads",
        "cn-comparative-periods-20261227/large",
        "cn-comparative-periods-20261227/title-supplement",
        "cn-listing-dates-20261227",
        "cn-preceding-identity-20261227",
        "cn-prior-annual-20261227",
        "cn-prior-covers-20261227",
        "cn-prior-documents-20261227",
    ],
}
SOURCES = {
    "annual": "f6f2c77427aa253de412c696db7850e55b7c6c6c93428ad58c61c7fbf43dfe5d",
    "interim": "5697b75fa0804ba60ab7e361424e0b317ce20d74ed35e83412efcfe78fed7b3f",
    "other": "59586c7b5fb14ed9634d82660ef58c08184400906166a785d084074c7939fe34",
    "notice": "5fd84f9aa66290746b420f71c85abc425409cb8a10ab131fa41a9594d04b3b5d",
}


def evidence(base, host, *, progress=False):
    """Rehash every copy in the original locations. Later research folders are outside this census."""
    names = ORIGINALS[host]
    paths = load(base / FOLDER / "request", REQUEST)["files"]
    require(len(paths) == 5162 and paths == sorted(set(paths)) and all(SECURITY.fullmatch(f) for f in paths),
            "Wrong archived public path set")
    pdfs = {}
    for name in names:
        origin = base / name
        require((origin / "pdf").is_dir(), "Missing capture location")
        held = {p.name.lower() for p in (origin / "pdf").iterdir() if p.suffix.lower() == ".pdf"}
        for path in paths:
            if path.split("/")[-1].lower() not in held:
                continue
            match = resolve(path, [origin])
            if not match:
                continue
            source, sha = match
            require(DIGEST.fullmatch(sha), "Invalid retained digest")
            record = pdfs.setdefault(path, [sha, source.stat().st_size, []])
            require(record[:2] == [sha, source.stat().st_size], "Inconsistent retained copies")
            record[2].append(name)
        if progress:
            print(name, len(pdfs), flush=True)
    return dict(request=REQUEST, host=host, copies=pdfs, archives=names, **SAFETY)


def recheck(base, host, *, save=False, progress=False):
    packet = evidence(base, host, progress=progress)
    if save:
        persist(base / FOLDER / "receipts", packet)
    return dict(proof=pin(packet), host=host, files=len(packet["copies"]),
                copies=sum(len(v[2]) for v in packet["copies"].values()), **SAFETY)


FISCAL = {**PERIODS, "1231": ANNUALS}
SUMMARY = re.compile("\u6458\u8981|\u6b63\u6587")
ANNOTATION = re.compile("\u8d22\u52a1\u62a5\u544a|\u8d22\u52a1\u62a5\u8868|\u5ba1\u8ba1\u62a5\u544a")
LISTING = re.compile("\u62db\u80a1|\u4e0a\u5e02\u516c\u544a\u4e66")
FOREIGN = re.compile("\u82f1\u6587|\u82f1\u8bed|\u9999\u6e2f|H\u80a1|\u82f1\u8bd1")
DETAIL = re.compile("\u66f4\u6b63|\u8c03\u6574|\u4fee\u8ba2|\u53d6\u6d88|\u4fee\u6b63|\u5dee\u9519|\u66f4\u65b0|\u8865\u5145|\u91cd\u8ff0")


def populations(history):
    windows = defaultdict(dict)
    uses = defaultdict(list)
    for record in history:
        for role, t in record["terms"].items():
            c, p, d = (t[k] for k in ("issuer", "period", "publication"))
            require(record["code"][:6] == c and t["role"] == role and p < d < record["cutoff"]
                    and p[4:] in FISCAL, "Unresolved original publisher")
            windows[c][p] = max(windows[c].get(p, ""), record["cutoff"])
            uses[c, p, d].append([record["cutoff"], role, t["missing"], t["amount"]])
    require(all(len({v[3] for v in values}) == 1 for values in uses.values()), "Different amount for a dated term")
    return windows, uses


def retain(papers, windows, row, origin):
    c = row["secCode"]
    if c not in windows:
        return
    line = [c, row["adjunctUrl"], row["announcementTitle"], row["announcementTime"]]
    stamp = line[1][10:20].replace("-", "")
    if not any(p < stamp < cut for p, cut in windows[c].items()) or metadata(line):
        return
    check_entry(line, c, expected=stamp)
    size, org = row["adjunctSize"], row["orgId"]
    require(type(size) is int and size > 0 and isinstance(org, str) and org, "Invalid public metadata")
    value = [*line, size, org]
    prior, origins = papers.setdefault(line[1], [value, []])
    require(value == prior, "Conflicting public report metadata")
    if origin not in origins:
        origins.append(origin)


def retained_pages(base, windows):
    batches = defaultdict(dict)
    for name in SEARCHES:
        for meta in sorted((base / name / "directory").glob("*.json")):
            item = json.loads(meta.read_bytes())
            args = item["params"]
            code, _, org = args["stock"].partition(",")
            if code and code not in windows:
                continue
            left, right = args["seDate"].replace("-", "").split("~")
            if not "20100101" <= left <= right <= "20201231":
                continue
            scopes = [windows[code]] if code else windows.values()
            if not any(p < right and left < cut for scope in scopes for p, cut in scope.items()):
                continue
            body = meta.with_name(meta.name + ".gz")
            page = int(args["pageNum"])
            key = (name, code, org, left, right, args["category"], args["searchkey"])
            require(item["url"] == API and item["http"] == 200 and pin(args) == meta.stem
                    and digest(body) == item["sha256"] and page not in batches[key]
                    and bool(code) == bool(org) and args["pageSize"] == "30"
                    and args["column"] == "szse" and args["tabName"] == "fulltext",
                    "Wrong archived directory page")
            batches[key][page] = (body, meta.stem, item["sha256"])
    return batches


def unpack(key, pages):
    """Separate a truncated day and changing search totals from completed queries."""
    name, code, org, left, right, category, search = key
    records, totals, receipts = [], [], []
    for page, (path, query, sha) in sorted(pages.items()):
        data = json.loads(gzip.decompress(path.read_bytes()))
        rows = data.get("announcements") or []
        total = data["totalAnnouncement"]
        require(page == len(receipts) + 1 and type(total) is int and total >= 0 and len(rows) <= 30,
                "Inconsistent directory pagination")
        totals.append(total)
        receipts.append([query, sha])
        for r in rows:
            if code:
                require(code == r["secCode"] and org == str(r["orgId"]), "Conflicting directory organization")
            records.append(r)
    count = len(records)
    status = "complete"
    if len(set(totals)) > 1:
        status = "changing"
    elif totals != [count] * len(totals):
        status = "partial"
    if status == "complete" and code:
        require(len({r["adjunctUrl"] for r in records}) == count, "Overlapping issuer page")
    return records, dict(key=list(key), receipts=receipts, totals=totals, count=count, status=status)


def directories(base, windows):
    papers, queries = {}, {}
    for key, pages in sorted(retained_pages(base, windows).items()):
        rows, record = unpack(key, pages)
        origin = pin(key)
        queries[origin] = record
        if record["status"] == "complete":
            for r in rows:
                retain(papers, windows, r, origin)
    for source, sha in SOURCES.items():
        file = base / EVIDENCE.name / (source + "-index.json")
        require(digest(file) == sha, "Changed fixed evidence index")
        for group in json.loads(file.read_bytes()).values():
            for r in group:
                retain(papers, windows, r, source)
    require(set(p[0][0] for p in papers.values()) == set(windows), "Missing company")
    organizations = defaultdict(set)
    for line, refs in papers.values():
        organizations[line[0]].add(line[5])
    require(all(len(orgs) == 1 for orgs in organizations.values()), "Different legal publisher")
    return papers, queries

CATALOG = "61d566cc4afdc75aa7012bfa852b805f3747c89e81e409410284806c23082d2b"
PAPERS = "2e4cda5b764fd45a2a658e6df6219782220948933d3b5469a5244c992c2742b4"
RECEIPTS = {
    "server": "cd71505631e9ab6285c890a7b18c8261bf13b55110163aedf4cadeb2dbfdf835",
    "quantitative": "1cdfa0adc56666e8961a29c6f6327a19ef2cb099a913538f00840394d23db0ad",
}


def inspect(base, *, save=False, progress=False):
    history = load(base / FOLDER / "history", HISTORY)["records"]
    windows, uses = populations(history)
    require(len(windows) == 195 and len(uses) == 1326, "Different original filing set")
    papers, queries = directories(base, windows)
    payload = dict(files=sorted(papers), **SAFETY)
    require(pin(papers) == PAPERS and pin(queries) == CATALOG and pin(payload) == REQUEST,
            "Changed directory inventory")
    if save:
        persist(base / FOLDER / "request", payload)
    return history, windows, uses, papers, queries


def receipts(base, papers):
    found = {}
    for host, proof in RECEIPTS.items():
        packet = load(base / FOLDER / "receipts", proof)
        require(packet["host"] == host and packet["archives"] == ORIGINALS[host]
                and packet["request"] == REQUEST and packet["copies"].keys() <= papers.keys(),
                "Different retained receipt set")
        for path, (sha, size, stores) in packet["copies"].items():
            item = found.setdefault(path, [sha, size, []])
            require(item[:2] == [sha, size] and DIGEST.fullmatch(sha) and size > 0 and stores
                    and set(stores) <= set(ORIGINALS[host]), "Conflicting original receipt")
            item[-1].append(host)
    return found


def classify(row, period):
    title = norm(row[2])
    if selected(row, period, True):
        label = naming(row)
        if label == "unmarked" and CAUTION.search(title):
            label = "qualified"
        return "report", label
    if re.search(period[:4] + "\u5e74?" + CATEGORIES[period[4:]] + ".{0,4}\u62a5\u544a", title):
        if FOREIGN.search(title):
            return "translation", None
        if SUMMARY.search(title):
            return "excerpt", None
        if ANNOTATION.search(title):
            return "statements", None
        return "related", None
    if LISTING.search(title):
        return "listing", None
    if DETAIL.search(title):
        return "notice", None
    return "other", None


def titles(windows, papers):
    versions, other, roles = defaultdict(list), defaultdict(list), defaultdict(list)
    for path, (row, origins) in sorted(papers.items()):
        code = row[0]
        d = check_entry(row[:4], code)
        for p, last in windows[code].items():
            if p < d < last:
                kind, status = classify(row, p)
                roles[path].append([p, kind])
                if kind == "report":
                    versions[code, p].append([d, path, status, row[4]])
                else:
                    other[code, p].append([d, path, kind])
        require(roles[path] and sum(kind == "report" for _, kind in roles[path]) <= 1, "Ambiguous title")
    return versions, other, roles


def scope(queries):
    """Only complete issuer- and category-specific spans can contribute continuous search coverage."""
    spans = defaultdict(list)
    for k, q in queries.items():
        name, c, org, left, right, category, search = q["key"]
        if not c or search or q["status"] != "complete":
            continue
        for suffix, token in FISCAL.items():
            if not category or token in category:
                spans[c, suffix].append((left, right))
    return spans


def uncovered(spans, period, cut):
    first = date.fromisoformat(period) + timedelta(days=1)
    end = date.fromisoformat(cut)
    result = []
    for a, b in sorted(spans):
        lo, hi = date.fromisoformat(a), date.fromisoformat(b)
        if first >= end:
            break
        if lo > first:
            result.append([first.strftime("%Y%m%d"), (min(lo, end) - timedelta(days=1)).strftime("%Y%m%d")])
        first = max(first, hi + timedelta(days=1))
    if first < end:
        result.append([first.strftime("%Y%m%d"), (end - timedelta(days=1)).strftime("%Y%m%d")])
    return result


def history_rows(history, versions, other, found, spans):
    rows = []
    for record in history:
        cut = record["cutoff"]
        terms = {}
        for role, part in record["terms"].items():
            c, p, d = (part[k] for k in ("issuer", "period", "publication"))
            status, series = relative(sorted(versions[c, p]), d, cut)
            full = [x[1] for x in series]
            exact = [x[1] for x in series if x[0] == d]
            originals = [r["path"] for r in part["copies"]]
            require(all(r["path"] in full and r["path"] in found and found[r["path"]][0] == r["source"]
                        for r in part["copies"]), "Unaccounted retained reading")
            support = [[path, kind] for day, path, kind in other[c, p] if day == d]
            gaps = uncovered(spans[c, p[4:]], p, cut)
            terms[role] = dict(period=p, publication=d, missing=part["missing"], status=status, exact=exact,
                               same_day=support, series=full, unread=[f for f in full if f not in originals],
                               held_exact=sum(path in found for path in exact),
                               held_all=bool(full) and all(f in found for f in full), gaps=gaps)
        rows.append(dict(code=record["code"], cutoff=cut, normal=record["normal"], category=record["category"],
                         sign_review=record["sign_review"], terms=terms))
    return rows

def coverage(rows, papers, found):
    terms = [t for r in rows for t in r["terms"].values()]
    counts = {}
    for name, flag in (("added", True), ("existing", False)):
        seq = [t for t in terms if t["missing"] == flag]
        keys = {(r["code"], t["period"], t["publication"]): t for r in rows
                for t in r["terms"].values() if t["missing"] == flag}
        counts[name] = dict(uses=len(seq), unique=len(keys), history=Counter(t["status"] for t in seq),
                            days=Counter(str(len(t["exact"])) for t in keys.values()),
                            without_span=sum(bool(t["gaps"]) for t in seq),
                            missing_files=sum(len(t["exact"]) != t["held_exact"] for t in seq))
    documents = {}
    for label, keys in (("series", {p for t in terms for p in t["series"]}),
                        ("same_day", {p for t in terms for p in t["exact"]}),
                        ("added", {p for t in terms if t["missing"] for p in t["exact"]}),
                        ("not_in_original_readings", {p for t in terms for p in t["unread"]})):
        absent = keys - found.keys()
        documents[label] = dict(files=len(keys), retained=len(keys)-len(absent),
                                server=sum("server" in found[p][-1] for p in keys & found.keys()),
                                missing=len(absent), directory_units=sum(papers[p][4] for p in absent))
    whole = {}
    for name in ("all", "same_amount", "comparative", "other", "normal"):
        selected_rows = [r for r in rows if name == "all" or r["category"] == name or (name == "normal" and r["normal"])]
        summary = Counter()
        for row in selected_rows:
            parts = row["terms"].values()
            in_range = not any(p["gaps"] for p in parts)
            unique = all(len(p["exact"]) == 1 for p in parts)
            retained = unique and all(p["held_exact"] == 1 for p in parts)
            entire = retained and all(p["held_all"] for p in parts)
            summary.update(dict(uses=1, span=int(in_range), exact=int(unique), held=int(retained),
                                history=int(entire), history_span=int(entire and in_range),
                                sole=int(all(p["status"] == "sole" for p in parts))))
        whole[name] = summary
    return dict(groups=counts, documents=documents, whole=whole)


def audit(base, *, save=False, progress=False):
    history, windows, uses, entries, queries = inspect(base, save=save)
    found = receipts(base, entries)
    if progress:
        print("receipts", len(found), flush=True)
    versions, other, roles = titles(windows, entries)
    rows = history_rows(history, versions, other, found, scope(queries))
    papers = {path: p for path, (p, origins) in entries.items()}
    summary = coverage(rows, papers, found)
    summary["titles"] = Counter(label for seq in versions.values() for _, _, label, _ in seq)
    summary.update(pages=sum(len(q["receipts"]) for q in queries.values()), held=len(found),
                   queries=Counter(q["status"] for q in queries.values()))
    require(sum(summary["titles"].values()) == summary["documents"]["series"]["files"] == 1351,
            "Unallocated dated reports")
    result = dict(sources=[HISTORY, REQUEST, CATALOG, PAPERS, RECEIPTS, SOURCES],
                  records=rows, sources_by_path=entries, queries=queries, roles=roles,
                  originals=found, summary=summary, **SAFETY)
    if save:
        persist(base / FOLDER / "inventory", result)
    return dict(proof=pin(result), **summary, **SAFETY)


def report(base, task, *, save=False, progress=False):
    if task == "request":
        history, windows, uses, entries, queries = inspect(base, save=save)
        return dict(proof=REQUEST, papers=len(entries), queries=len(queries), **SAFETY)
    if task == "reconcile":
        return audit(base, save=save, progress=progress)
    return recheck(base, task, save=save, progress=progress)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task", choices=["request", *ORIGINALS, "reconcile"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
