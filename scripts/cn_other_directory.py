"""Complete the fixed 64 public periodic directory spans. Keep new receipts away from the monthly panel."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import shutil

import httpx

from deepstock.data.store import digest
from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.cn_comparative_directory import verify
from scripts.cn_issuer_directory import inspect as inspect_directory, metadata
from scripts.cn_listing_directory import params as unfiltered
from scripts.cn_prior_directory import API, CATEGORIES, fetch_page, window
from scripts.cn_public_reports import resolve
from scripts.report_cn_other_sources import (
    DEFAULT, DIGEST, FOLDER, HISTORY, ORIGINALS, REQUEST, SAFETY, SECURITY, check_entry, coverage,
    history_rows, load, persist, pin,
    populations, receipts, require, scope, titles,
)

ROOT = "cn-other-directory-20261228"
INVENTORY = "b4be0ba097bd2e26d85410a955993337a353947f60464cd778e2d4ee022d9855"
SPANS = "362b596f567773460a8996d182694a5ac24bcb6e8969d00fadbf2ba3dfffa340"
BUDGET = 240


def gaps(rows):
    issues = defaultdict(list)
    for row in rows:
        for t in row["terms"].values():
            issues[row["code"][:6]].extend(t["gaps"])
    return [[c, min(a for a, _ in parts), max(b for _, b in parts)]
            for c, parts in sorted(issues.items()) if parts]


def cohort(base):
    inventory = load(base / FOLDER / "inventory", INVENTORY)
    history = load(base / FOLDER / "history", HISTORY)["records"]
    source = inventory["sources_by_path"]
    windows, usage = populations(history)
    earlier = inventory["records"]
    ids = defaultdict(set)
    for line, origins in source.values():
        ids[line[0]].add(line[5])
    require(inventory["sources"][:2] == [HISTORY, REQUEST] and set(ids) == windows.keys()
            and len(usage) == 1326 and len(earlier) == len(history) == 2027
            and all(len(s) == 1 for s in ids.values()), "Changed publisher coverage")
    organizations = {c: next(iter(s)) for c, s in ids.items()}
    spans = gaps(earlier)
    require(len(spans) == 64 and pin(spans) == SPANS, "Changed missing intervals")
    return inventory, history, windows, organizations, spans


def limit(root, request):
    """Count attempts across resumes, including failures. Never repeat a rejected request."""
    require(request.method == "POST" and str(request.url) == API and not (root / "refused.json").exists(),
            "Unapproved or rejected public directory")
    ledger = root / "attempts"
    ledger.mkdir(exist_ok=True)
    files = list(ledger.glob("*.json"))
    require(len(files) < BUDGET and shutil.disk_usage(root).free > 12 * 2**30 + 2**24,
            "Directory budget or reserve exhausted")
    with (ledger / f"{len(files):03d}.json").open("x", encoding="ascii") as f:
        json.dump(dict(start=datetime.now(timezone.utc).isoformat(), query=pin(request.content.decode())), f)


def legal(base):
    root = base / ROOT
    versions = {}
    for file in sorted((root / "directory").glob("*.json")):
        link = file.with_name(file.name + ".gz")
        item = json.loads(file.read_bytes())
        params_hash = pin(item["params"])
        require(item["url"] == API and item["http"] == 200 and params_hash == file.stem
                and digest(link) == item["sha256"], "Changed directory version")
        versions[params_hash] = item["sha256"]
    require(len(list((root / "directory").glob("*.json.gz"))) == len(versions) <= BUDGET,
            "Orphaned directory response")
    return versions


def notice_window(root, c, org, stamp, client):
    """Read a single original publication day in every category for an unresolved periodic date."""
    pages = {}
    total = None
    for page in range(1, 101):
        args = unfiltered(c, org, stamp, stamp, page)
        path, version = fetch_page(root, args, client)
        raw = json.loads(gzip.decompress(path.read_bytes()))
        if total is None:
            total = raw["totalAnnouncement"]
        require(type(total) is int and 0 <= total <= 3000 and raw["totalAnnouncement"] == total
                and len(raw.get("announcements") or []) == min(30, total - 30 * (page - 1)),
                "Changed notice count")
        pages[page] = (args, org, path, version)
        if page * 30 >= total:
            break
    return inspect_directory({(c, args["seDate"], ""): pages}, c, stamp, stamp, "")


def add(rows, windows, c, org, start, end, records, origin):
    for row in rows:
        require(row[0] == c and row[5] == org, "Different issuer in completed directory")
        if metadata(row[:4]):
            continue
        day = check_entry(row[:4], c)
        require(start <= day <= end and type(row[4]) is int and row[4] > 0, "Invalid public announcement")
        if not any(p < day < cut for p, cut in windows[c].items()):
            continue
        existing, origins = records.setdefault(row[1], [row, []])
        require(existing == row and origin not in origins, "Conflicting public directory identity")
        origins.append(origin)


def requests_needed(rows, prior):
    wanted = {(r["code"][:6], t["publication"]) for r in rows for t in r["terms"].values() if not t["exact"]}
    done = set()
    for record in prior.values():
        name, c, org, start, end, category, keyword = record["key"]
        if c and not category and not keyword and record["status"] == "complete":
            done.update((code, d) for code, d in wanted if c == code and start <= d <= end)
    return sorted(wanted), sorted(wanted - done)


def rebuild(history, periods, entries, spans, held):
    versions, other, roles = titles(periods, entries)
    rows = history_rows(history, versions, other, held, spans)
    require(not gaps(rows), "Incomplete periodic date coverage")
    return rows, roles


def additions(base, client=None, *, progress=False, periodic_only=False):
    original, history, windows, orgs, spans = cohort(base)
    root = base / ROOT
    records = original["sources_by_path"]
    previous = original["queries"]
    seen = scope(previous)
    existing = receipts(base, records)
    pages, counts = {}, []
    for i, (c, a, b) in enumerate(spans, 1):
        entries, hashes = window(root, c, orgs[c], a, b, CATEGORIES, client)
        require(not pages.keys() & hashes.keys(), "Repeated periodic response")
        pages.update(hashes)
        add(entries, windows, c, orgs[c], a, b, records, pin(hashes))
        for p in windows[c]:
            seen[c, p[4:]].append((a, b))
        counts.append([c, a, b, len(entries), pin(hashes)])
        if progress and (i % 8 == 0 or i == len(spans)):
            print("periodic", i, len(pages), len(records), flush=True)
    rows, roles = rebuild(history, windows, records, seen, existing)
    requested, extra = requests_needed(rows, previous)
    periodic = dict(pages=dict(pages), counts=counts, papers=pin(records), entries=len(records),
                    requested=[list(r) for r in requested], needed=[list(r) for r in extra])
    require(pin(periodic) == "9484a39e4cd40a0cefffb5af6d5f30ad9df9f740ce9417363564a7efadaa61f8",
            "Changed completed periodic scope")
    if periodic_only:
        return periodic
    other = []
    for i, (c, d) in enumerate(extra, 1):
        items, hashes = notice_window(root, c, orgs[c], d, client)
        require(not pages.keys() & hashes.keys(), "Repeated issuer day")
        pages.update(hashes)
        add(items, windows, c, orgs[c], d, d, records, pin(hashes))
        other.append([c, d, len(items), pin(hashes)])
        if progress:
            print("notices", i, len(pages), len(records), flush=True)
    rows, roles = rebuild(history, windows, records, seen, existing)
    require(pages == legal(base), "Unassigned or missing public receipt")
    return periodic, pages, other, records, rows, roles, existing


def collect(base, *, fetch=False, progress=False, periodic_only=False):
    if not fetch:
        return additions(base, progress=progress, periodic_only=periodic_only)
    root = base / ROOT
    root.mkdir(exist_ok=True, parents=True)
    require(not (root / "refused.json").exists(), "Previous denial")
    with _command_lock(root, "directory") as acquired:
        require(acquired, "Concurrent directory update")
        legal(base)
        hooks = {"request": [lambda request: limit(root, request)], "response": [lambda r: verify(root, r)]}
        with httpx.Client(follow_redirects=False, event_hooks=hooks) as client:
            return additions(base, client, progress=progress, periodic_only=periodic_only)



def rehash(base, host, manifest):
    """Return only public file identifiers and verification data on their original collecting hosts."""
    seen = {}
    for name in ORIGINALS[host]:
        target = base / name
        require((target / "pdf").is_dir(), "Missing capture path")
        held = {f.name.lower() for f in (target / "pdf").iterdir() if f.suffix.lower() == ".pdf"}
        for path in manifest["files"]:
            require(SECURITY.fullmatch(path), "Disallowed disclosure path")
            if path.split("/")[-1].lower() not in held:
                continue
            found = resolve(path, [target])
            if found:
                file, sha = found
                value = [sha, file.stat().st_size]
                require(DIGEST.fullmatch(sha) and value[1] > 0 and seen.setdefault(path, value) == value,
                        "Inconsistent document receipt")
    return dict(host=host, request=pin(manifest), copies=seen, **SAFETY)

NEW_FILES = "ee05406933af82e4a28d539a288ac4480534408cb7ad18fb498d160414861b86"
EXISTING = {
    "server": "f4b0393aeaee7be09f49c936fed11ad8f446210275b7e7686fbfd10cdd768e50",
    "quantitative": "90fc0219a5e2419bc751482c21962cfc9194392a18ec5b56233367c21c1cabf2",
}
PAGE_SET = "dbff835c2f079ec9cb4b5d9c1d72ec2fc428e2eca6a9a3b9193be693fe3d141c"
COMPLETE = "bbfdfe2461857292b7eaa6b70db4a02034931ef811c2e8dc8348ae6812caca75"
# Public attachments on the nine remaining issuer days. None substitutes for a regular report.
LEADS = {
    "58765553": ("000800", "20101210", "accounting_error"),
    "58765554": ("000800", "20101210", "accounting_estimate"),
    "1201491130": ("000995", "20150826", "half_year_summary"),
    "1205131089": ("002175", "20180707", "quarter_adjustments"),
    "1204792299": ("002200", "20180426", "prior_error"),
    "60824100": ("002669", "20120413", "listing"),
    "63464581": ("002715", "20140108", "withdrawn_prospectus"),
    "63465610": ("002715", "20140108", "updated_prospectus"),
    "1204616249": ("600677", "20180412", "corrected_nine_months"),
    "1204616250": ("600677", "20180412", "corrected_half_year_notes"),
    "1204616251": ("600677", "20180412", "corrected_first_quarter"),
    "1204616253": ("600677", "20180412", "prior_error_audit"),
    "1204616254": ("600677", "20180412", "prior_error"),
}


def verify_attempts(root, pages):
    attempts = sorted((root / "attempts").glob("*.json"))
    require(len(pages) <= len(attempts) <= BUDGET and not (root / "refused.json").exists(),
            "Unverified public attempts")
    stamps = []
    sent = Counter()
    for i, f in enumerate(attempts):
        record = json.loads(f.read_bytes())
        stamp = datetime.fromisoformat(record["start"])
        require(f.name == f"{i:03d}.json" and stamp.tzinfo and
                (not stamps or (stamp - stamps[-1]).total_seconds() >= 1.25), "Changed attempt order or pacing")
        stamps.append(stamp)
        sent[record["query"]] += 1
    for key in pages:
        data = json.loads((root / "directory" / (key + ".json")).read_bytes())
        encoded = httpx.Request("POST", API, data=data["params"]).content.decode()
        require(sent[pin(encoded)] > 0, "Response lacks original request")
        sent[pin(encoded)] -= 1
    return dict(attempts=len(stamps), unmatched=sum(sent.values()), times=pin([x.isoformat() for x in stamps]))


def dispatch(base, records, *, save=False):
    earlier = load(base / FOLDER / "inventory", INVENTORY)["sources_by_path"]
    request = dict(files=sorted(records.keys() - earlier.keys()), **SAFETY)
    require(pin(request) == NEW_FILES and len(request["files"]) == 461, "Changed new public paths")
    if save:
        persist(base / ROOT / "request", request)
    return request


def verify_holdings(base, host, *, save=False):
    request = load(base / ROOT / "request", NEW_FILES)
    proof = rehash(base, host, request)
    require(pin(proof) == EXISTING[host], "Different prior holdings")
    if save:
        persist(base / ROOT / "receipts", proof)
    return dict(proof=pin(proof), host=host, files=len(proof["copies"]), **SAFETY)


def selection(records, roles, rows):
    wanted = {(r["code"][:6], t["publication"]) for r in rows for t in r["terms"].values() if not t["exact"]}
    reports, leads = {}, {}
    for path, work in sorted(roles.items()):
        row, origins = records[path]
        c = row[0]
        d = check_entry(row[:4], c)
        periods = [p for p, role in work if role == "report"]
        code = SECURITY.fullmatch(path)[2]
        if periods:
            require(len(periods) == 1 and code not in LEADS and periods[0] < d, "Ambiguous full report")
            reports[path] = [c, periods[0], d, row[4]]
        elif code in LEADS:
            owner, date_key, category = LEADS[code]
            require((c, d) == (owner, date_key) and (c, d) in wanted, "Unrelated special disclosure")
            leads[path] = [c, category, d, row[4]]
    require(len(reports) == 1532 and len(leads) == len(LEADS) and
            {SECURITY.fullmatch(k)[2] for k in leads} == LEADS.keys(), "Unexpected historical document set")
    return reports, leads


def unresolved(rows, roles, records):
    needs = defaultdict(list)
    for row in rows:
        for term in row["terms"].values():
            if len(term["exact"]) != 1:
                key = (row["code"], term["period"], term["publication"])
                needs[key].append((term, row))
    result = []
    for (code, period, stamp), items in sorted(needs.items()):
        ref = items[0][0]
        require(all(t["same_day"] == ref["same_day"] and t["exact"] == ref["exact"] for t, _ in items),
                "Unstable same-day record")
        seen = sorted({p for entry, _ in items for p in entry["series"]})
        require(all(p in records and [period, "report"] in roles.get(p, []) for p in seen)
                and set(ref["exact"]) <= set(seen), "Unmatched fiscal title")
        matches = [[k, records[k][0][2]] for k in ref["exact"]]
        lead = [p for p, kind in ref["same_day"] if SECURITY.fullmatch(p)[2] in LEADS]
        result.append(dict(issuer=code, period=period, publication=stamp,
                           uses=[[r["cutoff"], t["missing"], r["normal"], t["status"]] for t, r in items],
                           exact=matches, versions=seen, same_day=ref["same_day"], leads=lead))
    return result


def report(base=DEFAULT, task="reconcile", *, fetch=False, progress=False, save=False):
    require(not fetch or task == "request", "Online access is restricted to the directory step")
    if task in ORIGINALS:
        return verify_holdings(base, task, save=save)
    require(task in ("request", "reconcile"), "Invalid inventory mode")
    periodic, pages, other, records, rows, roles, held = collect(base, fetch=fetch, progress=progress)
    require(pin(pages) == PAGE_SET and pin(records) == COMPLETE and len(pages) == 69, "Changed public receipts")
    checked = verify_attempts(base / ROOT, pages)
    request = dispatch(base, records, save=save)
    if task == "request":
        return dict(proof=pin(request), paths=len(request["files"]), pages=len(pages), **checked, **SAFETY)
    for host, proof in EXISTING.items():
        packet = load(base / ROOT / "receipts", proof)
        require(packet["host"] == host and packet["request"] == NEW_FILES and packet["copies"] == {},
                "Extra retained files require review")
    reports, leads = selection(records, roles, rows)
    review = unresolved(rows, roles, records)
    absent = {p: r for p, r in sorted({**reports, **leads}.items()) if p not in held}
    docs = {p: r[0] for p, r in records.items()}
    counts = coverage(rows, docs, held)
    for group, test in (("missing", False), ("ties", True)):
        cases = [x for x in review if bool(x["exact"]) == test]
        keys = {(x["issuer"], use[0]) for x in cases for use in x["uses"]}
        counts[group] = dict(distinct=len(cases), uses=sum(len(x["uses"]) for x in cases),
                             months=len(keys), issuers=len({k[0] for k in keys}),
                             normal=sum(r["normal"] for r in rows if (r["code"], r["cutoff"]) in keys))
    require(counts["whole"]["all"]["span"] == len(rows) == 2027 and
            counts["missing"]["months"] + counts["ties"]["months"] + counts["whole"]["all"]["exact"] == len(rows),
            "Unreconciled month statuses")
    counts.update(leads=len(leads), new=len(absent), units=sum(x[3] for x in absent.values()),
                  largest=max(x[3] for x in absent.values()), manifest=pin(absent))
    result = dict(sources=[INVENTORY, HISTORY, SPANS, NEW_FILES, EXISTING], periodic=periodic, notices=other,
                  pages=pages, entries=records, roles=roles, rows=rows, held=held, receipts=checked, reports=reports,
                  leads=leads, unresolved=review, missing=absent, summary=counts, **SAFETY)
    if save:
        persist(base / ROOT / "confirmed", result)
    return dict(proof=pin(result), **counts, **checked, **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("task", choices=["request", *ORIGINALS, "reconcile"])
    cli.add_argument("--base", type=Path, default=DEFAULT)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
