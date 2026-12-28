"""Review the original risk mask and issuer-directory coverage on all development listing days."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
import json
from pathlib import Path

from scripts.capture_cn_status_history import HOME
from scripts.cn_public_reports import resolve
from scripts.report_cn_daily_conflicts import REGISTER
from scripts.report_cn_issue_directory import (
    DIRECTORY, FILES, FIRST, INTERVALS, ISSUES, LISTING, ORDER, PAGES, POPULATION, RELISTED,
    check_entry, matches, norm, query, register, reuse, selection, windows,
)
from scripts.report_cn_monthly_listing_events import GUARDS, load, persist, pin, require
from scripts.report_cn_status_evidence import (
    DEFAULT, ISSUER_SHA, calendar_slots, exchange_symbol, pinned_sessions, reference, requests_for,
    status_history, verified_manifests,
)


ROOT = "cn-monthly-prior-names-20261228"
PROOF = "d60a925d695f56b326d4771ad3e7af32b8ede02d8e54ca90fee097f3ef1125f0"
SOURCES = [ISSUER_SHA, REGISTER, FIRST, INTERVALS, PAGES, FILES, DIRECTORY, POPULATION]
CANCELLED = "\u5df2\u53d6\u6d88"


def inspect_history(code, d, records, baseline):
    symbol = exchange_symbol(code, d)
    initial = [r for r in records if (r["start_date"] or "") <= d <= (r["end_date"] or "99999999")]
    require(len(initial) == 1 and initial[0]["start_date"] == d and initial[0]["name"]
            and initial[0]["ann_date"] and initial[0]["ann_date"] <= d, "Missing sole initial designation")
    first = initial[0]
    warnings, known = status_history(code, [d], records)
    require(symbol == code and bool(known[0]) == bool(warnings[0]) == (baseline is None)
            and (first["ann_date"] < d) == bool(known[0]), "Different listing-day treatment")
    if baseline is None:
        require(symbol[:6] in RELISTED, "Unexpected issuer with earlier warning")
    else:
        require(baseline["code"] == baseline["symbol"] == symbol and baseline["first"] == baseline["last"] == d
                and baseline["primary"] == "unknown" and baseline["listings"] == baseline["length"] == 1
                and baseline["other"] == "normal" and symbol[:6] not in RELISTED, "Changed prior or secondary mask")
    return dict(symbol=symbol, day=d, original="warning" if known[0] else "unknown", name=pin(norm(first["name"])),
                stated=first["ann_date"], history=pin(records), comparison=pin(baseline) if baseline else None)


def history(base, listings):
    data = load(base / HOME.name / "review", REGISTER)
    unknown = {(r["symbol"], r["first"]): r for r in data["spans"] if "unknown" in r["issues"] and r["listings"]}
    require(len(unknown) == 1424 and sum("unknown" in r["issues"] for r in data["spans"]) == 1496,
            "Changed original risk questions")
    source = base / DEFAULT.name
    arch, days, master, _ = pinned_sessions(source)
    _, _, refs = reference(arch, "development")
    versions, checks = verified_manifests(source, "development", ["issuers"], days, master, refs)
    require(checks["issuers"]["versions_sha256"] == ISSUER_SHA, "Changed issuer manifest")
    active = {r["ts_code"]: r["list_date"] for r in master if days[0] <= r["list_date"] <= days[-1]}
    slots, result = calendar_slots(days), {}
    for req in requests_for("issuers", "development", days, master):
        if req.api != "namechange" or req.params["ts_code"] not in active:
            continue
        sym = req.params["ts_code"]
        day = active.pop(sym)
        entry = listings[sym[:6]]
        rows, version = arch.read(req)
        require(version == versions[req.key] and entry["day"] == day and entry["symbol"] == sym
                and entry["slot"] == slots.get(days.index(day), "other"), "Different listing or version")
        info = inspect_history(sym, day, rows, unknown.pop((sym, day), None))
        result[sym[:6]] = dict(**info, slot=entry["slot"], listing=pin(entry), version=version)
    require(len(result) == len(listings) == 1426 and not active and not unknown, "Incomplete listing coverage")
    return result


def dates(first, last):
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    require(date(2010, 1, 1) <= start <= end <= date(2020, 12, 31) and (end-start).days <= 15,
            "Invalid listing directory interval")
    return {(start + timedelta(days=k)).isoformat() for k in range((end-start).days+1)}


def retained(root, names, primary, prior, proofs):
    intervals = {(a, b) for k, a, b, _ in primary["counts"] if k == LISTING}
    intervals.update((a, b) for _, a, b, _ in prior["counts"])
    seen, days, pages = {}, set(), {}
    for a, b in sorted(intervals):
        days.update(dates(a, b))
        for row in query(root, LISTING, a, b, pages):
            c, url = row[:2]
            if c in names and matches(row, c, names[c]["day"]):
                require(seen.setdefault((c, url), row) == row, "Inconsistent overlapping source")
    require(all(proofs[k] == v for k, v in pages.items()), "Unexpected prior page")
    links = defaultdict(list)
    for (c, _), item in sorted(seen.items()):
        links[c].append(item)
    return days, links, pages


def document(row, code, day, roots, originals):
    published = check_entry(row[:4], code)
    path, title = row[1:3]
    require(row[0] == code and matches(row, code, day) and LISTING in norm(title), "Not a listing title")
    located = resolve(path, roots)
    require(path not in originals or located and originals[path] == row, "Missing original issuer receipt")
    return dict(path=path, code=code, day=published, prior=published < day, cancelled=CANCELLED in norm(title),
                title=pin(row), opening_class=None, receipt=located[1] if located else None)


def inspect(base):
    root = base / ISSUES / "listings"
    packet = load(root.parent / "evidence", FIRST)
    listings = {r["symbol"][:6]: r for r in packet["records"]}
    controls = history(base, listings)
    older, main, prior, _, _, chosen, proofs = selection(base)
    require(pin(proofs) == DIRECTORY and pin(chosen) == FILES and pin(list(chosen)) == ORDER
            and older == register(root)[0] and all(r == listings[c] for c, r in older.items()),
            "Different issuer files")
    seen, links, pages = retained(root, controls, main, prior, proofs)
    roots = [root, *reuse(base)]
    records = []
    for code, info in sorted(controls.items()):
        day = info["day"]
        a, b = windows([day])[0]
        missing = sorted(dates(a, b) - seen)
        values = [document(r, code, day, roots, chosen) for r in links[code]]
        if code in older:
            require(not missing and {v["path"] for v in values} == {v[1] for v in main["issuers"].get(code, [])},
                    "Changed original listing titles")
        records.append(dict(**info, earlier=code in older, titles=values, missing=missing))
    return dict(inputs=SOURCES, host="server", pages=pages, days=sorted(seen), records=records, **GUARDS)


def profile(rows):
    titles = [v for r in rows for v in r["titles"]]
    return dict(total=len(rows), unknown=sum(r["original"] == "unknown" for r in rows),
                covered=sum(not r["missing"] for r in rows), titles=len(titles),
                found=sum(bool(r["titles"]) for r in rows), files=sum(bool(t["receipt"]) for t in titles),
                prior=sum(any(t["prior"] and not t["cancelled"] for t in r["titles"]) for r in rows),
                dates=len({d for r in rows for d in r["missing"]}))


def counts(doc):
    return dict(earlier=profile([r for r in doc["records"] if r["earlier"]]),
                additional=profile([r for r in doc["records"] if not r["earlier"]]),
                slots=Counter(r["slot"] for r in doc["records"] if r["original"] == "unknown"),
                pages=len(doc["pages"]), days=len(doc["days"]))


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed name history or issuer directory")
    if save:
        require(persist(base / ROOT / "listing-names", doc) == PROOF, "Unverified listing names")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
