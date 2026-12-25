"""Compare published statements to C1 development gaps. No observations are replaced or admitted."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import re

from deepstock.data.cn_panel import Archive, MAINLAND
from deepstock.data.store import DataQualityError, ROOT, digest
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from deepstock.research.portfolio.fundamentals import earnings_vintages, local_date
from deepstock.research.provenance import text_sha256
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.report_cn_filing_checks import ISSUER_SHA, THROUGH, amount_digest, comparison_key, filing_index
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests

TABLE = ROOT / "docs/research/cn-statement-pages-20261225.csv"
REVISIONS = TABLE.with_name("cn-statement-revisions-20261225.csv")
REVISION_SHA = "9f347e6812c5db99d9de173fdcd8cf6629606b3014f274f35a0933379ca03888"
PAGES_SHA = "c450db11b4ee3cd22b8c72b3670dbf87c03d3391334599a249bf95340c988b98"
GAP_SHA = "2a45a2a5b88374a3a94d12fb4f6a40c7f7a3eb08c79e38da3c16687f21d59b0a"
UNRESOLVED = {"one_fen_conflict", "rounded_thousands", "rounded_millions", "whole_yuan"}
MEASURED = {"paired_tables", "consolidated_column", "split_rows", "summary_rounded", "vertical_label",
            "retained_earnings", "statement_note", "rendered", "nine_months"}
URL = "https://static.cninfo.com.cn/"


def require(ok, reason):
    if not ok:
        raise DataQualityError(reason)


def issuer_gaps(name, history, cutoffs):
    """Use exactly the original filing clock. Return missing components and dates only."""
    code, start = name["ts_code"], name["list_date"]
    stop = name["delist_date"] or "99991231"
    events, _ = earnings_vintages(code, history, THROUGH)
    published = [e["announced_at"].date() for e in events]
    gaps = {}
    for day in cutoffs:
        if not start <= day < stop or (local_date(day) - local_date(start)).days < 365:
            continue
        pos = bisect_left(published, local_date(day)) - 1
        if pos < 0:
            continue
        item = events[pos]
        if item["conflicting_input"] or math.isfinite(item["value"]):
            continue
        key = item["period_end"].strftime("%Y%m%d")
        prior = str(int(key[:4]) - 1)
        need = set(item["missing_inputs"])
        require(need and need <= {"prior_annual", "prior_period"}, "Unexpected missing component")
        parts = []
        if "prior_annual" in need:
            parts.append(prior + "1231")
        if "prior_period" in need:
            parts.append(prior + key[4:])
        gaps[day] = tuple(parts)
    return gaps


def evidence_versions(rows, periods):
    """Preserve multiple dated versions. No row-order or update-flag tie breaker."""
    values = defaultdict(lambda: defaultdict(set))
    for r in rows:
        day, period = r.get("f_ann_date"), r["end_date"]
        if str(r["report_type"]) != "1" or not day or day > THROUGH or period not in periods:
            continue
        local_date(day)
        values[period][day].add(amount_digest(r["n_income_attr_p"]))
    return {p: {d: sorted(v, key=str) for d, v in sorted(values[p].items())} for p in periods}


def gap_archive(root):
    archive = Archive(root)
    days, master, references = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, master, references)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Different issuer archive")
    cutoffs = [days[i] for i, label in calendar_slots(days).items() if label == "month_end"]
    names = {m["ts_code"]: m for m in master}
    missing, dated, rejected = {}, {}, 0
    for req in requests_for("issuers", "development", days, master):
        if req.api != "income":
            continue
        code = req.params["ts_code"]
        rows, version = archive.read(req)
        require(version == versions[req.key], "Unpinned filing history")
        try:
            gaps = issuer_gaps(names[code], rows, cutoffs)
        except DataQualityError:
            # Only the three already rejected nonstandard histories can be skipped.
            try:
                earnings_vintages(code, rows, THROUGH)
            except DataQualityError:
                rejected += 1
                continue
            raise
        if gaps:
            missing[code] = gaps
            dated[code] = evidence_versions(rows, {p for parts in gaps.values() for p in parts})
    lengths = Counter(len(v) for gaps in missing.values() for v in gaps.values())
    annual = {(s, p) for s, periods in dated.items() for p in periods if p.endswith("1231")}
    require(len(missing) == 432 and rejected == 3 and lengths == {1: 6180, 2: 24}
            and len(annual) == 695 and sum(map(len, dated.values())) == 741, "Different gap population")
    return missing, dated

def key_for(row, *, revision=False):
    day, ticker, end = row["publication"], row["symbol"], row["period"]
    code = comparison_key(ticker, day)
    basis = row["basis"]
    require(MAINLAND.fullmatch(ticker) and exchange_symbol(code, day) == ticker, "Wrong historical identifier")
    require(day <= THROUGH and local_date(end) < local_date(day)
            and end[4:] in ("0331", "0630", "0930", "1231"), "Invalid period or publication")
    states = {"unmarked", "cancelled", "updated" if revision else "previous"}
    methods = MEASURED | UNRESOLVED
    if revision:
        methods |= {"adjusted_column", "single_statement"}
    require(row["state"] in states and basis in methods, "Undocumented assessment")
    require((basis not in UNRESOLVED and re.fullmatch("[0-9a-f]{64}", row["amount_sha256"]))
            or (basis in UNRESOLVED and row["amount_sha256"] == ""), "Inconsistent amount precision")
    for field in ("first_page", "second_page"):
        require(re.fullmatch("[1-9][0-9]*", row[field]), "Invalid page")
    require(int(row["first_page"]) < int(row["second_page"]), "Use two separate pages")
    require(re.fullmatch(re.escape(URL) + "finalpage/" + local_date(day).isoformat() +
                         r"/[0-9]+\.[Pp][Dd][Ff]", row["source"])
            and re.fullmatch("[0-9a-f]{64}", row["document_sha256"]), "Invalid public document")
    return code, end


def verify_pdf(row, folder):
    """Hash existing private PDFs on their capture host. Never download or replace a document."""
    name = row["source"].rsplit("/", 1)[-1].lower()
    file = folder / "pdf" / name
    metadata = json.loads(file.with_suffix(".json").read_bytes())
    require(metadata["status"] == 200 and metadata["verified"] is True
            and row["source"] == URL + metadata["path"]
            and row["document_sha256"] == metadata["sha256"] == digest(file)
            and file.stat().st_size == metadata["nbytes"], "PDF or receipt mismatch")


def filings(path=TABLE, evidence=None):
    require(text_sha256(path) == PAGES_SHA, "Unreviewed statement pages")
    indexed = {}
    with path.open(encoding="ascii", newline="") as source:
        for row in csv.DictReader(source):
            key = key_for(row)
            require(key not in indexed, "Duplicate period")
            indexed[key] = row
            if evidence is not None:
                verify_pdf(row, evidence)
    require(len({r["document_sha256"] for r in indexed.values()}) == len(indexed) == 739
            and sum(p.endswith("1231") for _, p in indexed) == 695, "Different report population")
    for former in filing_index():
        if former["category"] != "annual_sample":
            continue
        key = comparison_key(former["symbol"], former["publication"]), former["period"]
        require(key in indexed and all(indexed[key][k] == former[k] for k in
                ("amount_sha256", "publication", "document_sha256", "source")), "Prior sample mismatch")
    return indexed


def read_revisions(originals, path=REVISIONS, evidence=None):
    """Keep every additional filing. A publication date supplies no precise intraday sequence."""
    require(text_sha256(path) == REVISION_SHA, "Unreviewed additional pages")
    grouped = defaultdict(list)
    sources = {r["source"] for r in originals.values()}
    with path.open(encoding="ascii", newline="") as source:
        for row in csv.DictReader(source):
            key = key_for(row, revision=True)
            require(key in originals and row["publication"] >= originals[key]["publication"],
                    "Additional document precedes or lacks its first copy")
            require(row["source"] not in sources, "Duplicate publication")
            sources.add(row["source"])
            grouped[key].append(row)
            if evidence is not None:
                verify_pdf(row, evidence)
    require(len(grouped) == 185 and sum(map(len, grouped.values())) == 210, "Different revision set")
    return grouped


def amount_change(before, after):
    if not before.get("amount_sha256") or not after.get("amount_sha256"):
        return "unresolved"
    return "same" if before["amount_sha256"] == after["amount_sha256"] else "changed"


def latest_comparison(first, extra, cutoff):
    """Document comparison only. Do not treat a cancellation label as known at publication."""
    if not first:
        return "missing"
    if first["publication"] >= cutoff:
        return "first_not_earlier"
    candidates = [r for r in extra if r["publication"] < cutoff]
    if not candidates:
        return "first_only"
    day = max(r["publication"] for r in candidates)
    latest = [r for r in [first, *candidates] if r["publication"] == day]
    if len(latest) != 1:
        return "same_day_unordered"
    return amount_change(first, latest[0])


def later_disagreement(first, extra, cutoff):
    """Count risk only. Never return a later amount, direction or a substitute value."""
    if not first or first["publication"] >= cutoff:
        return False
    seen = [first] + [r for r in extra if r["publication"] < cutoff]
    stamp = max(r["publication"] for r in seen)
    last = [r for r in seen if r["publication"] == stamp]
    return len(last) == 1 and any(r["publication"] >= cutoff and amount_change(last[0], r) == "changed"
                                  for r in extra)


def revision_audit(first, grouped, missing, dated):
    rows = Counter()
    match = Counter()
    for key, docs in grouped.items():
        code, period = key
        for d in docs:
            rows[amount_change(first[key], d)] += 1
            values = dated[code][period].get(d["publication"], [])
            if not values:
                match["no_same_day_row"] += 1
            elif len(values) != 1 or not values[0] or not d["amount_sha256"]:
                match["unresolved"] += 1
            else:
                match["equal" if values[0] == d["amount_sha256"] else "different"] += 1
    dates = Counter()
    any_change = Counter()
    displaced, changed = set(), set()
    publication = Counter()
    for code, observations in missing.items():
        for cutoff, periods in observations.items():
            labels = []
            for period in periods:
                key = code, period
                base, updates = first.get(key), grouped.get(key, [])
                label = latest_comparison(base, updates, cutoff)
                dates[label] += 1
                if label == "first_not_earlier":
                    publication["on_cutoff" if base["publication"] == cutoff else "after_cutoff"] += 1
                if label == "changed":
                    changed.add(code)
                if later_disagreement(base, updates, cutoff):
                    displaced.add((code, cutoff))
                labels.append(label)
            any_change["changed" if "changed" in labels else "other"] += 1
    return {"documents": sum(rows.values()), "periods": len(grouped), "vs_first": dict(rows),
            "vs_same_day_archive": dict(match), "components_by_cutoff": dict(dates),
            "joint_change": dict(any_change), "changed_issuers": len(changed),
            "first_not_earlier": dict(publication), "different_later_months": len(displaced),
            "different_later_issuers": len({code for code, _ in displaced})}


def comparison(published, versions):
    """Compare to the earliest available provider day, never choose among conflicts."""
    if not published:
        return "no_document", "not_tested"
    if not versions:
        return "absent", "not_tested"
    first = min(versions)
    day = published["publication"]
    timing = "same" if day == first else "document_earlier" if day < first else "document_later"
    values = versions[first]
    if not published["amount_sha256"]:
        return timing, "unresolved_document"
    if len(values) != 1 or not values[0]:
        return timing, "unresolved_archive"
    return timing, "equal" if published["amount_sha256"] == values[0] else "different"


def cutoff_class(components, cutoff):
    """A strict retrospective count. No change to provider times or strategy eligibility."""
    if not all(components):
        return "no_document"
    if any(r["publication"] >= cutoff for r in components):
        return "not_earlier"
    if any(not r["amount_sha256"] for r in components):
        return "insufficient_precision_or_conflict"
    if any(r["state"] != "unmarked" for r in components):
        return "earlier_with_version_warning"
    return "earlier_unmarked"


def reconcile(indexed, missing, dated):
    keys = {(code, p) for code, periods in dated.items() for p in periods}
    require(indexed.keys() <= keys, "Unexpected document")
    times, pairs, slots = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for code, period in keys:
        group = "annual" if period.endswith("1231") else "interim"
        row = indexed.get((code, period))
        timing, amounts = comparison(row, dated[code][period])
        times[group][timing] += 1
        pairs[group][timing + "_" + amounts] += 1
    for code, observations in missing.items():
        for day, periods in observations.items():
            components = []
            for p in periods:
                require(not dated[code][p] or min(dated[code][p]) >= day, "Already visible component")
                field = "annual" if p.endswith("1231") else "interim"
                row = indexed.get((code, p))
                slots[field][cutoff_class([row], day)] += 1
                components.append(row)
            slots["joint"][cutoff_class(components, day)] += 1
    return {"timing": dict(times), "pair_checks": dict(pairs), "cutoff_checks": dict(slots)}


def report(root, evidence=None, table=TABLE, revisions=REVISIONS):
    missing, dated = gap_archive(root)
    data = json.dumps([missing, dated], sort_keys=True, separators=(",", ":")) + "\n"
    require(sha256(data.encode()).hexdigest() == GAP_SHA, "Changed gap keys or dated versions")
    indexed = filings(table, evidence)
    grouped = read_revisions(indexed, revisions, evidence)
    result = reconcile(indexed, missing, dated)
    result["additional"] = revision_audit(indexed, grouped, missing, dated)
    return dict(result, statements=len(indexed), comparable=sum(bool(r["amount_sha256"]) for r in indexed.values()),
                states=dict(Counter(r["state"] for r in indexed.values())), issuer_archive_sha256=ISSUER_SHA,
                pages_sha256=PAGES_SHA, revisions_sha256=REVISION_SHA, gap_sha256=GAP_SHA,
                files_checked=len(indexed) + result["additional"]["documents"] if evidence else 0,
                input_changes=0, strategy_input_approved=False, holdout_locked=True, returns_evaluated=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--evidence", type=Path, help="Also hash the retained CNINFO documents and receipts")
    args = parser.parse_args()
    print(json.dumps(report(args.root, args.evidence), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
