"""Dated public CNINFO inventories for the exact 74 historical listing interruptions. Offline by default."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import time

import httpx

from deepstock.data.store import digest, write_json
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_interim_comparisons import API, SECURITY, check_entry
from scripts.report_cn_listing_gaps import disclosures, merge, supplement
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_vintage_bridge import EVIDENCE

FOLDER = "cn-listing-dates-20261227"
SCOPE = "06fcb51f146552bc545a271bc5aa50be70e4002b1b6abc2f9b16088b8e045831"
DIRECTORIES = (
    "cn-late-evidence-20261226", "cn-doc-evidence-20261226", "cn-exchange-timing-20261226",
    "cn-issue-evidence-20261226/listings", "cn-issue-evidence-20261226/listings/additional",
    "cn-halt-evidence-20261226", "cn-halt-special-20261226", "cn-contemporary-identity-20261227",
    "cn-component-evidence-20261226", "cn-prior-sources-20261227", "cn-prior-sources-20261227/organizations",
    "cn-prior-sources-20261227/previous", "cn-prior-sources-20261227/additional",
    "cn-prior-sources-20261227/annual-days", "cn-session-evidence-20261226/trade-notices")
LOOKUP = {"000787": ("20130104", "61975654.PDF"), "000805": ("20130111", "62007353.PDF"),
          "600705": ("20120823", "61464936.PDF")}
OLD = "ab54ace036e0b45567c42c6ddf23dbca78e511391f7a9a6087f6d0466128ae8a"
ARCHIVED = "c37a0ab379ea0ad1e334be93f90820a0f21a5258bc978e6addadca0a4027bea0"
EXCLUDED = ("000751", "finalpage/2014-06-26/cninfo1200007989.js")
RESERVE = 12 * 2**30 + 16 * 2**20
EVENT = re.compile(r"finalpage/(20(?:0[5-9]|1\d|20)-\d\d-\d\d)/(\d+)\.[pP][dD][fF]")


def intervals():
    rows = sorted(merge(disclosures(), supplement()), key=lambda r: (r["symbol"], r["suspended_from"]))
    keys = [[r[k] for k in ("symbol", "suspended_from", "stop_exclusive", "stop_type")] for r in rows]
    require(pin(keys) == SCOPE and len(keys) == 74 and len({k[0] for k in keys}) == 71, "Wrong listing spells")
    return keys


def schedule(keys):
    """An end-of-study boundary must never create an event on the other side of it."""
    queries = {}
    for i, (symbol, start, stop, kind) in enumerate(keys):
        require("20060403" <= start < stop <= "20210101" and (kind == "coverage_limit") == (stop == "20210101"),
                "Unexpected listing horizon")
        for role, day in (("start", start), ("stop", stop)):
            if role == "stop" and kind == "coverage_limit":
                continue
            issued = date.fromisoformat(day)
            first = (issued - timedelta(days=35)).strftime("%Y%m%d")
            last = min((issued + timedelta(days=7)).strftime("%Y%m%d"), "20201231")
            queries[i, role] = symbol[:6], first, last
        if start < "20100101":
            queries[i, "warm"] = symbol[:6], "20100101", "20100515"
    return queries


def existing(base, codes):
    """Use only dated PDFs with verified receipts. Preserve the known non-PDF entry as an exclusion."""
    retained, found, excluded = {}, defaultdict(set), []
    legacy = base / EVIDENCE.name / "raw"
    for folder in [base / name / "directory" for name in DIRECTORIES] + [legacy]:
        for meta in sorted(folder.glob("*/*.json" if folder == legacy else "*.json")):
            header = json.loads(meta.read_bytes())
            if header.get("http") != 200 or header.get("url") != API:
                continue
            path = meta.with_name(meta.name + ".gz")
            params = header["params"]
            raw = gzip.decompress(path.read_bytes())
            rows = [r for r in json.loads(raw).get("announcements") or [] if r["secCode"] in codes]
            if not rows:
                continue
            version = sha256(raw).hexdigest() if folder == legacy else digest(path)
            require(version == header["sha256"] and (folder == legacy or pin(params) == meta.stem),
                    "Unverified original history")
            lo, hi = (s.replace("-", "") for s in params["seDate"].split("~"))
            for r in rows:
                code, org, doc = r["secCode"], str(r["orgId"]), r["adjunctUrl"]
                if not SECURITY.fullmatch(doc):
                    require((code, doc) == EXCLUDED, "Changed non-report references")
                    excluded.append((code, doc))
                    continue
                day = check_entry([code, doc, r["announcementTitle"], r["announcementTime"]], code)
                require("20100101" <= lo <= day <= hi <= "20201231" and r["orgId"]
                        and (not params["stock"] or params["stock"] == code + "," + org),
                        "Unexpected issuer or publication in organization history")
                found[code].add(org)
            retained[meta.relative_to(base).as_posix()] = [pin(params), version]
    require(excluded == [EXCLUDED] and all(len(v) == 1 for v in found.values()), "Ambiguous historical identifier")
    return {code: next(iter(v)) for code, v in found.items()}, pin(retained)


def params(code, org, first, last, page):
    require(1 <= page <= 100 and "20060227" <= first <= last <= "20201231", "Outside public history")
    require((re.fullmatch(r"[0-9]{6}", code) and re.fullmatch(r"[a-zA-Z0-9]+", org)) or
            (not code and not org and first == last and first in {day for day, _ in LOOKUP.values()}),
            "Unscoped public search")
    dates = date.fromisoformat(first).isoformat() + "~" + date.fromisoformat(last).isoformat()
    return dict(category="", column="szse", isHLtitle="false", pageNum=str(page), pageSize="30",
                plate="", seDate=dates, searchkey="", secid="", sortName="", sortType="",
                stock=code + "," + org if code else "", tabName="fulltext", trade="")


def read_page(root, args, client):
    file = root / "directory" / (pin(args) + ".json.gz")
    meta = file.with_suffix("")
    if not meta.exists():
        require(client is not None and not file.exists() and not (root / "refused.json").exists(),
                "No request for partial, missing or refused archive")
        file.parent.mkdir(exist_ok=True, parents=True)
        require(shutil.disk_usage(root).free >= RESERVE, "Low disk reserve")
        time.sleep(1.25)
        r = client.post(API, data=args, follow_redirects=False, timeout=65.0)
        receipt = dict(url=API, params=args, http=r.status_code, received_at=datetime.now(timezone.utc).isoformat(),
                       response=sha256(r.content).hexdigest())
        if r.status_code != 200 or str(r.url) != API or len(r.content) > 2**22:
            write_json(root / "refused.json", receipt)
            require(False, "Unsuccessful public history request")
        with file.open("xb") as out:
            out.write(gzip.compress(r.content, mtime=0))
        write_json(meta, dict(receipt, sha256=digest(file)))
    header = json.loads(meta.read_bytes())
    require(header["url"] == API and header["http"] == 200 and header["params"] == args
            and header["sha256"] == digest(file) and datetime.fromisoformat(header["received_at"]).tzinfo,
            "Public receipt changed")
    raw = gzip.decompress(file.read_bytes())
    require(sha256(raw).hexdigest() == header["response"] and len(raw) <= 2**22, "Changed response")
    return json.loads(raw), pin(header)


def publication(row, code, org, first, last):
    """Interpret a historical day in China, never from an undated title or today's abbreviation."""
    symbol, path, ms = row["secCode"], row["adjunctUrl"], row["announcementTime"]
    identifier, title = str(row["orgId"]), row["announcementTitle"]
    require(type(ms) is int and row["orgId"] and title and path and symbol and
            (not code or (symbol, identifier) == (code, org)), "Different issuer or missing entry")
    stamp = datetime.fromtimestamp(ms / 1000, timezone(timedelta(hours=8))).date()
    day = stamp.strftime("%Y%m%d")
    require(first <= day <= last, "Announcement outside requested dates")
    hit = EVENT.fullmatch(path)
    state = "metadata" if not hit else "dated" if hit[1] == stamp.isoformat() else "conflict"
    return [symbol, path, title, ms, int(row.get("adjunctSize") or 0), identifier, day, state]


def window(root, code, org, first, last, client):
    results, receipts = [], {}
    total = None
    for page in range(1, 101):
        args = params(code, org, first, last, page)
        body, receipt = read_page(root, args, client)
        batch = body.get("announcements") or []
        if total is None:
            total = body.get("totalAnnouncement")
        require(type(total) is int and 0 <= total <= 3000 and body["totalAnnouncement"] == total
                and len(batch) == min(30, total - 30 * (page - 1)), "Changed public listing size")
        receipts[pin(args)] = receipt
        for row in batch:
            if code or row["secCode"] in LOOKUP:
                results.append(publication(row, code, org, first, last))
        if page * 30 >= total:
            break
    require(len(results) == len({(v[0], v[1]) for v in results}) and (not code or len(results) == total),
            "Incomplete or repeated issuer records")
    return results, receipts, total


def inventory(base, client=None, *, progress=False, keys_only=False):
    root = base / FOLDER
    keys = intervals()
    todo = schedule(keys)
    codes = {key[0][:6] for key in keys}
    orgs, version = existing(base, codes)
    require(version == ARCHIVED and pin(orgs) == OLD and codes - orgs.keys() == LOOKUP.keys()
            and len(set(todo.values())) == len(todo) == 165, "Changed historical scope")
    lookup, counts = {}, {}
    for code, (day, name) in sorted(LOOKUP.items()):
        rows, receipts, total = window(root, "", "", day, day, client)
        lookup.update(receipts)
        counts[code] = total
        path = "finalpage/" + date.fromisoformat(day).isoformat() + "/" + name
        matches = {r[5] for r in rows if r[0] == code and r[1] == path and r[7] == "dated"}
        require(len(matches) == 1 and {r[5] for r in rows if r[0] == code} == matches, "Unproved issuer key")
        orgs[code] = next(iter(matches))
        if progress:
            print(json.dumps(dict(extra=len(counts), pages=len(lookup), available=len(orgs))), flush=True)
    require(len(orgs) == 71, "Unverified historical organizations")
    files, proofs = {}, {}
    if not keys_only:
        for i, ((number, role), (code, first, last)) in enumerate(sorted(todo.items()), start=1):
            rows, receipts, _ = window(root, code, orgs[code], first, last, client)
            require(not proofs.keys() & receipts.keys(), "Duplicate historical interval")
            proofs.update(receipts)
            files[str(number) + "/" + role] = rows
            if progress and (i == 1 or i % 10 == 0 or i == len(todo)):
                print(json.dumps(dict(windows=i, pages=len(proofs), records=sum(map(len, files.values())))), flush=True)
    summary = dict(scope=SCOPE, subjects=len(orgs), identities=pin(orgs), existing=version, lookup=pin(lookup),
                   lookup_pages=len(lookup), by_code=counts, queries=len(files), directory_pages=len(proofs),
                   versions=pin(proofs), records=pin(files), empty=sum(not r for r in files.values()),
                   states=Counter(r[7] for batch in files.values() for r in batch), strategy_input_approved=False,
                   returns_examined=False, holdout_locked=True)
    return files, summary


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--keys-only", action="store_true")
    args = cli.parse_args()
    with httpx.Client(follow_redirects=False) as http:
        _, report = inventory(args.base, http if args.fetch else None, progress=args.progress, keys_only=args.keys_only)
    print(json.dumps(report, sort_keys=True))
