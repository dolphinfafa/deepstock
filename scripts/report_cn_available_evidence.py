"""Check dated components of available development statements. Emit counts only."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
import gzip
from hashlib import sha256
import json
import math
from pathlib import Path

from deepstock.data.cn_panel import Archive
from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.fundamentals import earnings_vintages, local_date
from scripts.capture_cn_panel_inputs import DEFAULT, reference, requests_for
from scripts.report_cn_correction_evidence import (
    INDEX_SHA, amount, candidates, correction_requests, pin, read_checks, values, verify_columns,
)
from scripts.report_cn_correction_layouts import inspect_lines, read_layouts
from scripts.report_cn_filing_checks import ISSUER_SHA, THROUGH, amount_digest
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import verified_manifests
from scripts.report_cn_statement_evidence import (
    GAP_SHA, PAGES_SHA, REVISION_SHA, URL, filings, gap_archive, read_revisions, require, verify_pdf,
)

ALL = {"available": 259238, "incomplete": 6733, "not_yet_available": 71,
       "conflicting_input": 6, "invalid_history": 2}
MATURE = {"available": 247445, "incomplete": 6204, "not_yet_available": 71}
COMPARABLE = {"same", "different"}
UNCLEAR = {"not_earlier", "tie", "precision"}


def components(period):
    if period.endswith("1231"):
        return {"current": period}
    previous = str(int(period[:4]) - 1)
    return {"current": period, "prior_annual": previous + "1231", "prior_period": previous + period[4:]}


def reconcile(available, record):
    """Independently reconstruct the component dates and verify the original observed state."""
    if not available:
        require(record is None, "Unexpected visible publication")
        return "not_yet_available", {}
    latest = max(available)
    require(record is not None and record["period_end"] == local_date(latest)
            and record["announced_at"].date() == local_date(max(d for d, _ in available.values())),
            "Mismatched period or disclosure clock")
    needs = components(latest)
    missing = tuple(role for role, p in needs.items() if p not in available)
    conflict = any(len(available[p][1]) > 1 for p in needs.values() if p in available)
    require(record["conflicting_input"] == conflict and record["missing_inputs"] == missing,
            "Mismatched missing or conflicting component")
    if conflict or missing or any(None in available[p][1] for p in needs.values()):
        require(not math.isfinite(record["value"]), "Incomplete record was valued")
        return ("conflicting_input" if conflict else "incomplete"), {}
    parts = {role: (p, available[p][0], next(iter(available[p][1]))) for role, p in needs.items()}
    total = float(parts["current"][2])
    if "prior_annual" in parts:
        total += float(parts["prior_annual"][2])
        total -= float(parts["prior_period"][2])
    require(math.isfinite(total) and total == record["value"], "Trailing arithmetic changed")
    return "available", parts


def observations(name, rows, cutoffs):
    code = name["ts_code"]
    require(cutoffs and cutoffs == sorted(set(cutoffs)) and cutoffs[-1] <= THROUGH, "Invalid cutoff scope")
    listed = name["list_date"]
    sessions = [d for d in cutoffs if listed <= d < (name["delist_date"] or "99991231")]
    require(all(row["ts_code"] == code for row in rows), "Issuer mismatch")
    try:
        records, _ = earnings_vintages(code, rows, THROUGH)
    except DataQualityError:
        for day in sessions:
            yield day, "invalid_history", {}
        return
    grouped = defaultdict(set)
    for row in rows:
        stamp = row.get("f_ann_date")
        if str(row["report_type"]) == "1" and stamp and stamp <= THROUGH:
            grouped[stamp, row["end_date"]].add(row.get("n_income_attr_p"))
    timeline = sorted(grouped)
    dates = [r["announced_at"].date() for r in records]
    visible, i = {}, 0
    for day in sessions:
        while i < len(timeline) and timeline[i][0] < day:
            stamp, period = timeline[i]
            visible[period] = stamp, grouped[stamp, period]
            i += 1
        pos = bisect_left(dates, local_date(day))
        reason, parts = reconcile(visible, records[pos - 1] if pos else None)
        yield day, reason, parts


def compare(rows, cutoff, stamp, amount):
    require(stamp < cutoff <= THROUGH, "Invalid comparison clock")
    if not rows:
        return "unreviewed", None, False
    prior = [r for r in rows if r["publication"] < cutoff]
    if not prior:
        return "not_earlier", None, False
    date = max(r["publication"] for r in prior)
    last = [r for r in prior if r["publication"] == date]
    warning = any(r["state"] in ("cancelled", "previous") for r in last)
    if len(last) != 1:
        return "tie", None, warning
    if not last[0]["amount_sha256"]:
        return "precision", None, warning
    clock = "earlier" if date < stamp else "later" if date > stamp else "same_day"
    return ("same" if amount_digest(amount) == last[0]["amount_sha256"] else "different"), clock, warning


def correction_matches(root, evidence, first):
    """Only reuse the originally reviewed documents, dates, arithmetic and exact before/after pair."""
    gaps, dated = gap_archive(root)
    require(pin([gaps, dated]) == GAP_SHA, "Changed gap population")
    directory = json.loads((evidence / "other-index.json").read_bytes())
    require(pin(directory) == INDEX_SHA, "Changed public date search")
    requests = correction_requests(first, dated, directory)
    layouts = read_layouts()
    lines, _, equations, checked = inspect_lines(requests, candidates(evidence, directory), layouts, read_checks())
    reviewed = checked | layouts.keys()
    require(reviewed <= equations.keys() <= lines.keys()
            and (len(lines), len(equations), len(reviewed)) == (293, 262, 44), "Changed comparisons")
    result = {}
    for key, period in lines:
        code, day = key.split("/")
        old, new = requests[key][period]
        pair = key, period
        level = "reviewed" if pair in reviewed else "equation" if pair in equations else "same_line"
        result[code, period, day, old, new] = level
    return result


def disagreement_key(code, period, day, rows, stamp, amount):
    """Match the complete pair. A different latest public copy cannot inherit the first copy's match."""
    date = max(r["publication"] for r in rows if r["publication"] < day)
    candidates = [r for r in rows if r["publication"] == date]
    require(len(candidates) == 1 and candidates[0]["amount_sha256"] and stamp < day, "Ambiguous comparison")
    return code, period, stamp, candidates[0]["amount_sha256"], amount_digest(amount)


class Audit:
    def __init__(self, register, matches):
        self.matches = matches
        self.hits = defaultdict(list)
        self.register = register
        self.months = Counter()
        self.issuers = defaultdict(set)
        self.roles = defaultdict(Counter)
        self.clock = defaultdict(Counter)
        self.periods = defaultdict(set)
        self.occurrences = Counter()

    def include(self, code, day, parts):
        results = set()
        warnings = False
        for role, (period, stamp, amount) in parts.items():
            key = code, period
            state, timing, warning = compare(self.register.get(key), day, stamp, amount)
            self.roles[role][state] += 1
            self.occurrences[state] += 1
            self.periods[state].add(key)
            if timing:
                self.clock[state][timing] += 1
                self.clock[state]["warned" if warning else "without_warning"] += 1
                if state == "different":
                    self.issuers["different_" + timing].add(code)
                    pair = disagreement_key(code, period, day, self.register[key], stamp, amount)
                    level = self.matches.get(pair, "unresolved")
                    self.hits[level].append((pair, day))
            results.add(state)
            warnings |= warning
        require(results, "No available components")
        tests = {
            "available": True,
            "any_key": bool(results - {"unreviewed"}),
            "full_key_coverage": "unreviewed" not in results,
            "any_comparable": bool(results & COMPARABLE),
            "all_comparable": results <= COMPARABLE,
            "any_unclear": bool(results & UNCLEAR),
            "any_warning": warnings,
            "any_difference": "different" in results,
            "difference_with_warning": "different" in results and warnings,
            "any_match": "same" in results,
            "complete_agreement": results == {"same"},
            "complete_agreement_without_warning": results == {"same"} and not warnings,
        }
        for test, valid in tests.items():
            self.months[test] += int(valid)
            if valid:
                self.issuers[test].add(code)

    def counts(self):
        require(self.occurrences.total() == sum(r.total() for r in self.roles.values())
                and self.occurrences["same"] + self.occurrences["different"] ==
                sum(c["earlier"] + c["same_day"] + c["later"] for c in self.clock.values()),
                "Unreconciled component totals")
        follow_up = {level: {"occurrences": len(cases),
                             "months": len({(key[0], d) for key, d in cases}),
                             "issuers": len({key[0] for key, d in cases}),
                             "periods": len({key[:2] for key, d in cases}),
                             "pairs": len({key for key, d in cases})}
                     for level, cases in self.hits.items()}
        require(sum(r["occurrences"] for r in follow_up.values()) == self.occurrences["different"],
                "Differences lost during the date check")
        return {"follow_up": follow_up, "months": dict(self.months),
                "issuers": {k: len(v) for k, v in self.issuers.items()},
                "component_uses": dict(self.occurrences), "by_role": dict(self.roles),
                "periods": {k: len(v) for k, v in self.periods.items()}, "clock": dict(self.clock)}


# Positions refer to the private, sorted document manifest. Page, line and token positions start at one.
RECHECK = "54d9ba55d1a2bc93cbd4816f96e5ec847fc69dc957c8e10dd1924d27c064c988"
MANIFEST = "46258bdaa33a0e0ac5381da0e2b13ed70823802fe2a5673cf1a67fcc56e422f5"
COLUMNS = "faaf8b93053df84f9b891dc7e64aa0d6459df12870520ee81d4cb3fa64743f54"
# Heading page, subject page, line, number of signed money tokens, earlier column, later column.
# A missing earlier column means that the dated report only corroborates the second reading.
READINGS = {
    3: (2, 2, 37, 3, 2, 3), 5: (2, 2, 29, 3, 1, 3), 12: (4, 5, 25, 3, 1, 2),
    21: (8, 8, 13, 5, 2, 3), 35: (3, 4, 16, 3, 1, 3),
    0: (7, 7, 37, 3, None, 1), 11: (5, 5, 36, 3, None, 1), 23: (63, 64, 10, 2, None, 1),
    26: (6, 6, 33, 2, None, 1), 34: (77, 78, 63, 2, None, 1), 49: (6, 7, 51, 2, None, 1),
    54: (5, 6, 19, 2, None, 1), 63: (140, 142, 3, 2, None, 1),
    66: (25, 27, 16, 2, None, 1), 67: (12, 13, 11, 2, None, 1),
}
SCANS = {8: (3, (300, 400, 480)), 30: (6, (240, 300, 320))}


def checked_row(doc, pages, period, old, new):
    head, page, line, size, before, after = READINGS[doc]
    lines = pages[page - 1].splitlines()
    label = "".join("".join(lines[max(0, line - 3):line + 2]).split())
    header = "".join(("".join(pages[head - 1:page - 1]) + "".join(lines[:line - 1])).split())
    year = period[:4]
    if doc == 3:
        require(period.endswith("0630") and str(int(year) + 1) in pages[0]
                and "\u4e0a\u5e74\u540c\u671f" in header, "Mismatched first-half comparative")
    else:
        require(year in header or (doc == 54 and year in pages[0]), "Mismatched period heading")
    require("\u5143" in header and "\u5f52\u5c5e\u4e8e" in label and "\u51c0\u5229\u6da6" in label,
            "Missing unit or parent profit row")
    amounts = list(values(lines[line - 1]))
    require(len(amounts) == size and amount(amounts[after - 1]) == new, "Wrong dated amount or column")
    if before is None:
        require("\u5408\u5e76\u5229\u6da6\u8868" in header, "Unverified consolidated income statement")
        return "later_amount_only"
    require(amount(amounts[before - 1]) == old and old != new and "\u8c03\u6574\u524d" in header
            and "\u8c03\u6574\u540e" in header, "Missing adjustment columns")
    if before == 1:
        verify_columns(lines[line - 1], old, new, after)
        return "adjustment_equation"
    return "comparative_columns"


def scan_check(folder, doc, old, new, pins):
    page, resolutions = SCANS[doc]
    hashes = set()
    for resolution in resolutions:
        f = folder / "ocr" / f"columns-{doc}-{page}-{resolution}.txt.gz"
        content = gzip.decompress(f.read_bytes())
        hashed = sha256(content).hexdigest()
        pins.append((f.name, hashed))
        hashes.add(hashed)
        verify_columns(" ".join(content.decode("ascii").splitlines()), old, new, 3)
    require(len(hashes) == 1, "Inconsistent saved OCR readings")
    return "scan_lead"


def follow_up(evidence, unresolved):
    """Post hoc examination of the unmatched cases. Do not modify the original classifications."""
    cases = Counter(pair for pair, day in unresolved)
    require(pin(sorted([*key, n] for key, n in cases.items())) == RECHECK, "Changed follow-up population")
    folder = evidence / "available"
    directory = json.loads((evidence / "other-index.json").read_bytes())
    manifest = json.loads((folder / "reference-files.json").read_bytes())
    require(pin(directory) == INDEX_SHA and pin(manifest) == MANIFEST, "Unpinned sources")
    reverse = {}
    for key in cases:
        code, period, stamp, old, new = key
        for entry in directory[code + "/" + stamp]:
            path = entry["adjunctUrl"]
            if entry["secCode"] == code[:6] and path[10:20].replace("-", "") == stamp:
                reverse.setdefault(path, set()).add(key)
    locations = defaultdict(set)
    covered, scans, checked = set(), [], set()
    levels = {}
    for i, (path, document, layout) in enumerate(manifest):
        require(len(reverse.get(path, ())) == 1, "Source outside original issuer or announcement date")
        key, = reverse[path]
        _, period, _, old, new = key
        covered.add(key)
        verify_pdf({"source": URL + path, "document_sha256": document}, evidence)
        body = gzip.decompress((evidence / "layout" / (document + ".txt.gz")).read_bytes())
        require(sha256(body).hexdigest() == layout, "Different document layout")
        pages = body.decode("utf-8").split("\f")
        for page in pages:
            for line in page.splitlines():
                hits = {amount(v) for v in values(line)}
                if old in hits:
                    locations[key].add("old")
                if new in hits:
                    locations[key].add("new")
                if old in hits and new in hits:
                    locations[key].add("pair")
        if i in READINGS or i in SCANS:
            require(key not in levels, "Repeated follow-up assessment")
            levels[key] = (checked_row(i, pages, period, old, new) if i in READINGS
                           else scan_check(folder, i, old, new, scans))
            checked.add(i)
    require(checked == READINGS.keys() | SCANS.keys() and pin(scans) == COLUMNS, "Changed reading evidence")
    result = defaultdict(Counter)
    for key, count in cases.items():
        label = levels.get(key, "unmatched" if key in covered else "no_document")
        if label in ("adjustment_equation", "comparative_columns"):
            require("pair" in locations[key], "Different pair")
        if label == "later_amount_only":
            require("new" in locations[key] and "pair" not in locations[key], "Unexpected matched line")
        if label in ("scan_lead", "unmatched", "no_document"):
            require(not locations[key], "Unexpected text evidence")
        result[label].update(periods=1, months=count)
    return {"documents": len(manifest), "records": {k: dict(v) for k, v in result.items()},
            "manifest_sha256": MANIFEST, "scan_columns_sha256": COLUMNS}


def report(root, evidence):
    first = filings(evidence=evidence)
    extra = read_revisions(first, evidence=evidence)
    matches = correction_matches(root, evidence, first)
    audit = Audit({key: [r, *extra.get(key, [])] for key, r in first.items()}, matches)
    archive = Archive(root)
    days, master, refs = reference(archive, "development")
    versions, pins = verified_manifests(root, "development", ["issuers"], days, master, refs)
    require(pins["issuers"]["versions_sha256"] == ISSUER_SHA, "Unexpected development evidence")
    cutoffs = [days[i] for i, label in calendar_slots(days).items() if label == "month_end"]
    names = {m["ts_code"]: m for m in master}
    listed, mature = Counter(), Counter()
    checked = set()
    for req in requests_for("issuers", "development", days, master):
        if req.api != "income":
            continue
        code = req.params["ts_code"]
        rows, version = archive.read(req)
        require(versions[req.key] == version and code not in checked, "Different or repeated issuer history")
        checked.add(code)
        name = names[code]
        start = local_date(name["list_date"])
        for day, reason, parts in observations(name, rows, cutoffs):
            listed[reason] += 1
            if (local_date(day) - start).days >= 365:
                mature[reason] += 1
                if reason == "available":
                    audit.include(code, day, parts)
    result = audit.counts()
    result["supplement"] = follow_up(evidence, audit.hits["unresolved"])
    require(checked == set(names) and len(checked) == 3086 and listed == ALL and mature == MATURE
            and result["months"]["available"] == MATURE["available"], "Original coverage changed")
    result.update(listed=dict(listed), mature=dict(mature), issuer_archive_sha256=ISSUER_SHA,
                  pages_sha256=PAGES_SHA, revisions_sha256=REVISION_SHA, input_changes=0,
                  files_checked=sum(len(v) for v in audit.register.values()), correction_documents=414,
                  holdout_locked=True, returns_evaluated=False, strategy_input_approved=False, trials_run=0)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(report(args.root, args.evidence), sort_keys=True, allow_nan=False))
