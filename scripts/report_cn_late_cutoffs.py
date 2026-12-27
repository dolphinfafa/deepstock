"""Reconcile all annual-report gaps and isolate evidence at the first subsequent development cutoff."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import load_rows, persist, verify_scope
from scripts.capture_cn_panel_inputs import Archive, DEFAULT, reference, requests_for
from scripts.capture_cn_statement_versions import EXTRA, records, request
from scripts.cn_missing_earnings import (
    COMPONENTS, DOCUMENTS, HISTORY, LEDGER, MISSING, ORGS, POSTINGS, RECEIPTS, inventory, pin, require,
)
from scripts.cn_monthly_exception_sources import CUTOFF, REPAIRS
from scripts.cn_release_stream import DIGEST, day, snapshots
from scripts.report_cn_advanced_evidence import LOCKS
from scripts.report_cn_filing_checks import ISSUER_SHA
from scripts.report_cn_interim_comparisons import naming
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests

YEAR = "20191231"
DATES = "8a6c732acf7030991e0d0f4056eb8a6079d6f288855f1fdfd5015861ae180ffe"


def capture(base, wanted):
    archive = Archive(base / DEFAULT.name)
    days, names, refs = reference(archive, "development")
    versions, pins = verified_manifests(base / DEFAULT.name, "development", ["issuers"], days, names, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Different issuer archive")
    codes, manifests = {}, {}
    supplement = Archive(base / EXTRA.name)
    saved = verify_scope(supplement.root, "development")
    for req in requests_for("issuers", "development", days, names):
        code = req.params["ts_code"]
        if req.api != "income" or code not in wanted:
            continue
        rows, version = archive.read(req)
        require(versions[req.key] == version and code not in codes, "Wrong income version")
        groups = {"1": rows}
        manifests[code] = {"1": version}
        for kind in ("5", "4"):
            query = request(code, kind)
            data, proof = records(supplement, query, offline=True)
            require(saved[query.key] == proof, "Changed supplementary history")
            groups[kind] = data
            manifests[code][kind] = proof
        codes[code] = [(typ, p, d, value) for family, rows in groups.items()
                       for _, typ, p, d, value, _ in load_rows(code, family, rows)]
    cuts = sorted(days[i] for i, label in calendar_slots(days).items() if label == "month_end")
    require(codes.keys() == set(wanted) and len(cuts) == 108, "Incomplete income or cutoff calendar")
    return codes, cuts, pin(manifests)


def dates(versions):
    result = {}
    for path, entry in sorted(versions.items()):
        stamp = day(path[10:20].replace("-", ""))
        require(stamp not in result and path == entry[1] and YEAR < stamp <= "20201231",
                "Ambiguous day or wrong report")
        result[stamp] = [path, naming(entry)]
    return result


def first_after(cuts, publication):
    later = [v for v in cuts if day(v) > day(publication)]
    require(later and cuts == sorted(set(cuts)), "Unavailable or unordered subsequent cutoff")
    return later[0]


def review(code, history, calendar, missing, sheets, expected):
    originals, summaries, rest = sheets
    full, abstracts = dates(originals), dates(summaries)
    require(full and abstracts and min(full) == min(abstracts) and len(set(missing)) == len(missing),
            "Different initial publication or repeated observation")
    provider = {}
    for kind, period, published, token in history:
        if period == YEAR and kind in ("1", "5"):
            require(DIGEST.fullmatch(token), "No identified signed annual amount")
            current = provider.setdefault(published, [token, []])
            require(current[0] == token, "Competing annual rows on a single date")
            if kind not in current[1]:
                current[1].append(kind)
                current[1].sort()
    require(provider, "Unknown annual publication")
    original, initial = min(full), min(provider)
    next_public, next_supplier = [first_after(calendar, d) for d in (original, initial)]
    first_next = first_after(calendar, max(missing))
    observations = dict(snapshots(history, calendar))
    gaps = sorted(cut for cut, item in observations.items() if any(
        r[0] == "annual" and r[1] == YEAR and r[2] is None for r in item["joined"]))
    require(sorted(missing) == gaps, "Different missing income months")
    result = []
    for cut in gaps:
        row, previous = expected[code, cut]
        group = observations[cut]
        label = "same_day" if initial == cut else "later"
        require(cut <= min(initial, original) and row["status"] == label and group == previous
                and row["code"] == code and row["cutoff"] == cut, "Non-missing or different historical case")
        result.append(dict(cutoff=cut, history=row["history"], latest=group["joined"][0][1],
                           known=pin(previous), annual_absent=True))
    available = observations[next_public]["joined"]
    selected = [r for r in available if r[1] == YEAR]
    require(len(selected) <= 1 and all(not r[2] or r[2] < next_public for r in available),
            "Non-historical or repeated later term")
    if selected:
        role, _, stamp, token, kinds, *_ = selected[0]
        require(role == "annual" and stamp == max(d for d in provider if d < next_public)
                and provider[stamp] == [token, kinds], "Changed first subsequent annual term")
    visible = sorted(d for d in full if d < next_public)
    require(visible and all(d >= max(missing) for d in visible), "Borrowed annual")
    # This entire comparison is a later audit, unavailable to the earlier input view.
    later = dict(directory=original, reported=initial, next_public=next_public, next_provider=next_supplier,
                 following=first_next, visible=visible, selected=selected, current=available[0][1],
                 full=full, summaries=abstracts, excluded=sorted(rest), provider=provider)
    return result, later


def describe(data):
    after = data["later_audit"]
    previous = data["records"]
    day_gaps = []
    clocks, version, fields, reports, source = (Counter() for _ in range(5))
    for code, item in after.items():
        original, provider = item["directory"], item["reported"]
        source["+".join(item["provider"][provider][1])] += 1
        fields[item["next_public"]] += 1
        clocks["same" if original == provider else "directory_later" if original > provider else "vendor_later"] += 1
        version["several_reports"] += len(item["full"]) > 1
        version["several_before_check"] += len(item["visible"]) > 1
        version["several_filing_days"] += len(item["provider"]) > 1
        version["several_amounts"] += len({r[0] for r in item["provider"].values()}) > 1
        version["selected"] += bool(item["selected"])
        version["first_after_gap"] += item["following"] == item["next_public"]
        version["same_month"] += item["next_provider"] == item["next_public"]
        reports.update(v[1] for v in item["full"].values())
    for row in previous:
        item = after[row["issuer"]]
        day_gaps.append((date.fromisoformat(item["directory"]) - date.fromisoformat(row["cutoff"])).days)
    return dict(issuers=len(after), months=len(previous), gaps=Counter(r["history"] for r in previous),
                months_per_issuer=Counter(str(n) for n in Counter(r["issuer"] for r in previous).values()),
                period=Counter(r["latest"] for r in previous), clocks=clocks, first=source, reports=reports,
                versions=version, next_public=fields, elapsed=dict(same_day=day_gaps.count(0),
                positive=sum(d > 0 for d in day_gaps), longest=max(day_gaps), median=sorted(day_gaps)[len(day_gaps)//2]))


def reconcile(base):
    cases, late, available, _, _ = inventory(base)
    sources, cuts, manifests = capture(base, late)
    expected = {(r["code"], r["cutoff"]): (r, state[1]) for r, state, docs in cases if not docs}
    rows, checks = [], {}
    for code, terms in sorted(sources.items()):
        past, future = review(code, terms, cuts, late[code], available[code[:6]], expected)
        rows.extend(dict(v, issuer=code) for v in past)
        checks[code] = future
    require(len(rows) == len(expected) == 143 and len(checks) == 91
            and {(r["issuer"], r["cutoff"]) for r in rows} == expected.keys(), "Changed unresolved monthly keys")
    return dict(records=rows, later_audit=checks, previous=pin(rows), receipts=manifests, calendar=pin(cuts),
                inputs=[CUTOFF, REPAIRS, HISTORY, ORGS, COMPONENTS, POSTINGS, RECEIPTS, DOCUMENTS, LEDGER], **LOCKS)


def report(base, *, save=False):
    data = reconcile(base)
    key = pin(data)
    require(key == DATES, "Different annual timeline")
    if save:
        require(persist(base / MISSING / "dates", data) == key, "Different late annual evidence")
    return dict(proof=key, dated=data["previous"], **describe(data), **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
