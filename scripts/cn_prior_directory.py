"""Recover historical organization keys and complete periodic directory intervals for the fixed C1 review."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
import gzip
from hashlib import sha256
import json
import re
import shutil
import time

from deepstock.data.store import digest, write_json
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from scripts.capture_cn_statement_versions import EXTRA
from scripts.cn_issuer_directory import inspect
from scripts.report_cn_component_catalog import CATEGORIES
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_first_listings import ISSUES
from scripts.report_cn_interim_comparisons import API, PERIODS, check_entry
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_vintage_bridge import EVIDENCE

ALERTS = "901b6ccfdf9db6edc690638e9390fccaa37b4d1d17cacc0e543bf17e3ae8198c"
QUEUE = "7d889910fc09ebb79127e2fe2bb2762c5b5b7fdbadf088677320326dc4d0a963"
FOLDER = "cn-prior-sources-20261227"


def queue(base):
    path = base / EXTRA.name / "review" / (QUEUE + ".json.gz")
    rows = json.loads(gzip.decompress(path.read_bytes()))
    require(pin(rows) == QUEUE and len(rows) == 1636 and len({tuple(r[:6]) for r in rows}) == 450,
            "Different fiscal comparison sample")
    return rows


def intervals(rows):
    queries = defaultdict(set)
    spans = {}
    for code, prior, original, _, comparison, _, cut, role, current, stamp, _ in rows:
        require(role == "interim" and prior[4:] in PERIODS and int(prior) + 10000 == int(current)
                and "20100101" <= prior < original <= comparison < cut <= "20201231"
                and current < stamp < cut, "Inconsistent fiscal or release dates")
        require(all(exchange_symbol(code, d) == code for d in (original, comparison, stamp, cut)),
                "Historical name needs separate review")
        symbol = code[:6]
        first = (date.fromisoformat(prior) + timedelta(days=1)).strftime("%Y%m%d")
        lo, hi = spans.get(symbol, (first, cut))
        spans[symbol] = (min(lo, first), max(hi, cut))
        for d in (original, comparison, stamp):
            queries[symbol].add((d, PERIODS[prior[4:]]))
    return spans, queries


def seeds(base, subjects):
    """Validate the dated record in each existing public receipt used only for organization lookup."""
    known = defaultdict(set)
    sources = {}
    old = base / EVIDENCE.name / "raw"
    for root in (old, base / ISSUES / "listings" / "directory", base / "cn-halt-evidence-20261226" / "directory"):
        for meta in sorted(root.glob("*/*.json" if root == old else "*.json")):
            header = json.loads(meta.read_bytes())
            path = meta.with_name(meta.name + ".gz")
            args = header["params"]
            raw = gzip.decompress(path.read_bytes())
            if root == old and header["http"] != 200:
                continue
            data = json.loads(raw)
            if root == old:
                saved = root.parent / "list" / (meta.parent.name + ".gz")
                require(data == json.loads(gzip.decompress(saved.read_bytes())), "Changed earlier public listing")
            rows = [r for r in data.get("announcements") or [] if r["secCode"] in subjects]
            if not rows:
                continue
            version = sha256(raw).hexdigest() if root == old else digest(path)
            require(header["url"] == API and header["http"] == 200 and header["sha256"] == version
                    and (root == old or pin(args) == meta.stem), "Unverified organization source")
            lo, hi = (s.replace("-", "") for s in args["seDate"].split("~"))
            for r in rows:
                code, org = r["secCode"], str(r["orgId"])
                day = check_entry([code, r["adjunctUrl"], r["announcementTitle"], r["announcementTime"]], code)
                require("20100101" <= lo <= day <= hi <= "20201231" and r["orgId"]
                        and (not args["stock"] or args["stock"] == code + "," + org), "Different issuer or day")
                known[code].add(org)
            sources[meta.relative_to(base).as_posix()] = [pin(args), version]
    require(all(len(v) == 1 for v in known.values()), "Competing historical organizations")
    return {k: next(iter(v)) for k, v in known.items()}, pin(sources)


def next_day(unresolved, queries, used):
    counts = Counter(key for code in unresolved for key in queries[code] if key not in used)
    if counts:
        return min(counts, key=lambda k: (-counts[k], k[0][-2:], k))


def params(code, org, first, last, category, page):
    require(category in (CATEGORIES, *PERIODS.values()) and "20100101" <= first <= last <= "20201231"
            and 1 <= page <= 60, "Invalid public page")
    require((category == CATEGORIES and re.fullmatch("[0-9]{6}", code) and re.fullmatch("[0-9A-Za-z]+", org))
            or (not code and not org and first == last and category in PERIODS.values()), "Unscoped search")
    dates = date.fromisoformat(first).isoformat() + "~" + date.fromisoformat(last).isoformat()
    return dict(category=category, column="szse", isHLtitle="false", pageNum=str(page), pageSize="30",
                plate="", seDate=dates, searchkey="", secid="", sortName="", sortType="",
                stock=code + "," + org if code else "", tabName="fulltext", trade="")


def fetch_page(root, args, client):
    path = root / "directory" / (pin(args) + ".json.gz")
    meta = path.with_suffix("")
    if not meta.is_file():
        require(client is not None and not path.exists(), "Missing or partial historical directory")
        path.parent.mkdir(parents=True, exist_ok=True)
        require(shutil.disk_usage(root).free > 12 * 2**30 + 2**23, "Low disk reserve")
        time.sleep(1.25)
        response = client.post(API, data=args, timeout=60, follow_redirects=False)
        require(str(response.url) == API and response.status_code == 200 and len(response.content) <= 2**22,
                "Issuer directory unavailable")
        body = response.json()
        require(isinstance(body, dict) and type(body.get("totalAnnouncement")) is int, "Bad directory response")
        with path.open("xb") as stream:
            stream.write(gzip.compress(response.content, mtime=0))
        write_json(meta, dict(url=API, http=200, params=args, sha256=digest(path),
                              received_at=datetime.now(timezone.utc).isoformat()))
    header = json.loads(meta.read_bytes())
    require(header["url"] == API and header["http"] == 200 and header["params"] == args
            and header["sha256"] == digest(path) and datetime.fromisoformat(header["received_at"]).tzinfo,
            "Public receipt changed")
    return path, header["sha256"]


def window(root, code, org, first, last, category, client=None):
    pages = {}
    total = None
    for i in range(1, 61):
        args = params(code, org, first, last, category, i)
        path, version = fetch_page(root, args, client)
        body = json.loads(gzip.decompress(path.read_bytes()))
        if total is None:
            total = body["totalAnnouncement"]
        require(type(total) is int and 0 <= total <= 1800 and body["totalAnnouncement"] == total
                and len(body.get("announcements") or []) == min(30, total - 30 * (i - 1)),
                "Directory total or batch changed")
        pages[i] = args, org, path, version
        if total <= 30 * i:
            break
    return inspect({(code, args["seDate"], category): pages}, code, first, last, category)


SEEDS = "02cc0fdbe1e818729435f589acceae3ec0e92049fe44ae0758ad33547c826b00"


def discover(base, root, subjects, choices, client=None, *, progress=False):
    known, version = seeds(base, subjects)
    require(len(known) == 190 and version == SEEDS, "Different initial public organization keys")
    proofs, days = {}, set()
    unresolved = subjects.keys() - known.keys()
    while (key := next_day(unresolved, choices, days)) is not None:
        day, category = key
        rows, hashes = window(root, "", "", day, day, category, client)
        days.add(key)
        proofs.update(hashes)
        for code, *_, org in rows:
            if code in subjects:
                require(known.setdefault(code, str(org)) == str(org), "Different historical organization key")
        unresolved = subjects.keys() - known.keys()
        if progress:
            print(json.dumps(dict(days=len(days), unresolved=len(unresolved), pages=len(proofs))), flush=True)
    return known, proofs


def directories(base, client=None, *, progress=False):
    root = base / FOLDER
    spans, choices = intervals(queue(base))
    require(len(spans) == 225, "Different code population")
    known, existing = discover(base, root / "organizations", spans, choices, client, progress=progress)
    papers, proofs = {}, {}
    for i, (code, org) in enumerate(sorted(known.items()), start=1):
        rows, hashes = window(root, code, org, *spans[code], CATEGORIES, client)
        require(all(r[0] == code and str(r[5]) == org for r in rows), "Wrong issuer on a dated report")
        papers[code] = rows
        proofs.update(hashes)
        if progress and (i == 1 or i % 20 == 0 or i == len(known)):
            print(json.dumps(dict(processed=i, pages=len(proofs), entries=sum(map(len, papers.values())))), flush=True)
    summary = dict(subjects=len(spans), organizations=len(known), unmatched=sorted(spans.keys() - known.keys()),
                   identities=pin(known), earlier=SEEDS, additional_queries=len(existing), additional=pin(existing),
                   intervals=pin(spans), directory_queries=len(proofs), pages=pin(proofs), records=pin(papers),
                   reports=sum(map(len, papers.values())), strategy_input_approved=False, holdout_locked=True)
    return papers, summary
