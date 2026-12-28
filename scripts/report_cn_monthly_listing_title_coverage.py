"""Reconcile prior and additional issuer listing searches without moving original directory pages."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path

from scripts.cn_public_reports import SECURITY, resolve
from scripts.report_cn_issue_directory import ISSUES, LISTING, RELISTED, check_entry, matches, norm, query, selection
from scripts.report_cn_monthly_listing_directory import (
    DEFAULT, GUARDS, NAMES, PROOF as DIRECTORY, ROOT, SEARCH, missing, persist, pin, read, require, windows,
)
from scripts.report_cn_monthly_listing_names import CANCELLED, load


LOOKUP = "69d6bb32d9c9fceae261bc53cf8d04179219d28ce80173d95baa4472f3a8c1ab"
OTHER = "d537781f6637506a080b4cb2705d32e6c1f341ea6aee4b928c2fa080756636cc"
PUBLIC = "2b4bebafe5368a2215820ad8c16700bc1cf722622d250f9fdb4a7c1224ff1032"
MATCH = "d3fae7857109af8f56836d2101456d1eff8d5c9d720887e0bcbb48268f4d8eef"
PROOF = "92701f54175962e9d460e2083d2a4786d90c4671bc4b7c51a12471e69caa8700"
SOURCES = [NAMES, SEARCH, DIRECTORY]
RELIST = {"601975": ("1205696113", "1205714481"), "601399": ("1207878481", "1207904645")}


def paths(base):
    return sorted({p.parent for pattern in ("cn-*/pdf", "cn-*/*/pdf", "cn-*/*/*/pdf")
                   for p in base.glob(pattern) if p.is_dir() and ROOT not in p.parts})


def reference(row, code, day, folders):
    require(matches(row, code, day) and (LISTING in norm(row[2]) or code in RELISTED
            and Path(row[1]).stem in RELIST[code]), "Different listing notice")
    stamp = check_entry(row[:4], code)
    receipt = resolve(row[1], folders)
    return dict(path=row[1], day=stamp, title=pin(row), size=row[4], cancelled=CANCELLED in norm(row[2]),
                prior=stamp < day, receipt=receipt[1] if receipt else None)


def lookup(base, original=None):
    doc = load(base / ROOT / "listing-names", NAMES) if original is None else original
    require(pin(doc) == NAMES and missing(doc) == windows(), "Unverified public search windows")
    roots = paths(base)
    _, _, _, _, _, chosen, _ = selection(base)
    output = []
    for r in doc["records"]:
        code = r["symbol"][:6]
        titles = []
        for tag in r["titles"]:
            part = tag["path"]
            seen = resolve(part, roots)
            require(tag["code"] == code and (not tag["receipt"] or seen and seen[1] == tag["receipt"]),
                    "Missing earlier listing receipt")
            titles.append(dict(path=part, day=tag["day"], title=tag["title"], cancelled=tag["cancelled"],
                               prior=tag["prior"], receipt=seen[1] if seen else None))
        if code in RELIST:
            controls = [v for p, v in chosen.items() if Path(p).stem in RELIST[code]]
            require(not titles and len(controls) == 2, "Unexpected relisting controls")
            for row in sorted(controls):
                ctrl = reference(row, code, r["day"], roots)
                del ctrl["size"]
                require(ctrl["receipt"], "Missing relisting notice")
                titles.append(ctrl)
        output.append(dict(code=code, day=r["day"], papers=titles))
    require(len({r["code"] for r in output}) == len(output) == 1426, "Wrong public listing set")
    return dict(inputs=[NAMES, SEARCH], records=output, **GUARDS)


MARK = "finalpage/2014-06-25/sme1200005493.js"


def in_range(row, listing):
    require(row[0] == listing["code"] and row[1].startswith("finalpage/"), "Different issuer")
    stamp = date.fromisoformat(row[1][10:20])
    return 0 <= (date.fromisoformat(listing["day"]) - stamp).days <= 12


def metadata_only(row, listing):
    if SECURITY.fullmatch(row[1]):
        return False
    require(row[0] == listing["code"] == "002726" and listing["day"] == "20140626" and row[1] == MARK
            and norm(row[2]) == "\u9996\u6b21\u516c\u5f00\u53d1\u884c\u80a1\u7968\u4e0a\u5e02\u516c\u544a\u4e66"
            and datetime.fromtimestamp(row[3]/1000, timezone(timedelta(hours=8))).date() == date(2014, 6, 25),
            "Unexpected non-document path")
    return True


def reconcile(tag, key, folders):
    require(SECURITY.fullmatch(tag["path"]) and tag["day"] == tag["path"][10:20].replace("-", "")
            and (tag["day"] < key["day"]) == tag["prior"] and tag["day"] <= key["day"]
            and (date.fromisoformat(key["day"])-date.fromisoformat(tag["day"])).days <= 12,
            "Unreviewed listing directory date")
    found = resolve(tag["path"], folders)
    digest = found[1] if found else None
    require(not digest or not tag["receipt"] or tag["receipt"] == digest, "Different copies of a listing notice")
    return dict(**tag, quantitative=digest)


def inventory(base):
    request = load(base / ROOT / "public-lookup", LOOKUP)
    check = read(base)
    names = {r["code"]: r for r in request["records"]}
    require(pin(check) == DIRECTORY and len(names) == len(request["records"]) == 1426
            and request["inputs"] == [NAMES, SEARCH], "Different search or public issuer group")
    new, excluded, seen = defaultdict(list), [], {}
    folders = paths(base)
    for first, last in windows():
        for row in query(base / ROOT / "issuer-search", LISTING, first, last, seen):
            c = row[0]
            if c not in names or not in_range(row, names[c]):
                continue
            if metadata_only(row, names[c]):
                excluded.append(dict(code=c, date=row[1][10:20], source=pin(row)))
                continue
            record = reference(row, c, names[c]["day"], folders)
            new[c].append(dict(path=record["path"], day=record["day"], title=record["title"],
                               cancelled=record["cancelled"], prior=record["prior"],
                               receipt=None, quantitative=record["receipt"]))
    require(len(excluded) == 1 and len(seen) == 271 and sum(map(len, new.values())) == 850,
            "Different supplementary evidence")
    results, identities = [], set()
    for code, item in sorted(names.items()):
        before = [reconcile(v, item, folders) for v in item["papers"]]
        group = before + new.get(code, [])
        for r in group:
            require(r["path"] not in identities, "Repeated public issuer document")
            identities.add(r["path"])
        results.append(dict(code=code, day=item["day"], earlier=len(before), papers=group))
    return dict(host="quantitative", inputs=SOURCES + [LOOKUP], records=results, metadata=excluded, **GUARDS)


def observed(rows):
    all_files = [v for r in rows for v in r["papers"]]
    def available(v):
        return v["quantitative"] or v["receipt"]
    return dict(rows=len(rows), files=len(all_files), prior=sum(t["prior"] for t in all_files),
                cancelled=sum(t["cancelled"] for t in all_files),
                earlier=sum(any(t["prior"] and not t["cancelled"] for t in r["papers"]) for r in rows),
                empty=sum(not r["papers"] for r in rows), held=sum(bool(available(t)) for t in all_files),
                missing=sum(not available(t) and bool(t["prior"]) and not t["cancelled"] for t in all_files))


def public_paths(doc):
    require(pin(doc) == MATCH, "Unverified listing set")
    files = sorted(t["path"] for v in doc["records"] for t in v["papers"])
    require(len(files) == len(set(files)) == 1467 and all(SECURITY.fullmatch(p) for p in files),
            "Different issuer paths")
    return dict(input=MATCH, files=files, **GUARDS)


def server_copies(base, manifest):
    require(pin(manifest) == PUBLIC and manifest["input"] == MATCH, "Different public path list")
    prior = paths(base)
    held = {}
    for path in manifest["files"]:
        found = resolve(path, prior)
        if found:
            held[path] = found[1]
    return dict(input=PUBLIC, copies=held, **GUARDS)


def assign(item, server):
    path = item["path"]
    prior = server.get(path)
    second = item["quantitative"]
    require((not item["receipt"] or item["receipt"] == prior) and (not prior or not second or prior == second)
            and SECURITY.fullmatch(path), "Missing or contradictory issuer evidence")
    eligible = item["prior"] and not item["cancelled"]
    # Hold the original copy on its host. Never select an alternate file by text.
    host = "server" if prior else "quantitative" if second else None
    return dict(path=path, title=item["title"], day=item["day"], prior=item["prior"], cancelled=item["cancelled"],
                host=host, receipt=prior or second, both=bool(prior and second), collect=eligible and not host)


def combine(data, manifest, server):
    require(pin(data) == MATCH and public_paths(data) == manifest and pin(manifest) == PUBLIC
            and pin(server) == OTHER and server["input"] == PUBLIC and server["copies"].keys() <= set(manifest["files"]),
            "Changed cross-check of earlier receipts")
    all_rows = []
    for item in data["records"]:
        papers = [assign(t, server["copies"]) for t in item["papers"]]
        all_rows.append(dict(code=item["code"], day=item["day"], papers=papers))
    queue = [v["path"] for r in all_rows for v in r["papers"] if v["collect"]]
    require(len(queue) == len(set(queue)) == 1043 and len({p.split("/")[-1].lower() for p in queue}) == len(queue),
            "Missing or repeated new evidence")
    return dict(host="quantitative", inputs=[MATCH, PUBLIC, OTHER], metadata=data["metadata"],
                records=all_rows, queue=queue, **GUARDS)


def inspect(base):
    current = inventory(base)
    require(current == load(base / ROOT / "matched", MATCH), "Changed prior directory archive")
    return combine(current, load(base / ROOT / "public-paths", PUBLIC), load(base / ROOT / "earlier-copies", OTHER))


def stats(doc):
    values = [v for r in doc["records"] for v in r["papers"]]
    earlier = [v for v in values if v["prior"] and not v["cancelled"]]
    return dict(total=len(values), early=len(earlier), same=sum(not v["prior"] for v in values),
                cancelled=sum(v["cancelled"] for v in values), both=sum(v["both"] for v in values),
                prior_hosts=Counter(v["host"] or "uncollected" for v in earlier),
                versions=Counter(sum(t["prior"] and not t["cancelled"] for t in r["papers"]) for r in doc["records"]),
                missing=len(doc["queue"]), issuers=sum(any(t["collect"] for t in r["papers"]) for r in doc["records"]))


def report(base=DEFAULT.parent, *, host, save=False):
    if host == "server":
        manifest = load(base / ROOT / "public-paths", PUBLIC)
        request = lookup(base)
        earlier = server_copies(base, manifest)
        require(pin(earlier) == OTHER and pin(request) == LOOKUP, "Wrong earlier issuer lookup")
        if save:
            persist(base / ROOT / "public-lookup", request)
            persist(base / ROOT / "earlier-copies", earlier)
        return dict(proof=OTHER, request=LOOKUP, copies=len(earlier["copies"]), **GUARDS)
    require(host == "quantitative", "Unknown verification host")
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different public listing schedule")
    if save:
        require(persist(base / ROOT / "paper-queue", doc) == PROOF, "Unverified public listing queue")
    return dict(proof=PROOF, counts=stats(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--host", required=True, choices=("quantitative", "server"))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
