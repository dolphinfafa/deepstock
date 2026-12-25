"""Screen original C1 correction lines without inferring values for missing historical inputs."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import unicodedata

from scripts.report_cn_correction_evidence import (
    INDEX_SHA, amount, candidates, correction_requests, pin, read_checks, values, verify_columns,
)
from scripts.report_cn_statement_evidence import (
    DEFAULT, GAP_SHA, TABLE, URL, filings, gap_archive, require, text_sha256,
)


REVIEW = TABLE.with_name("cn-correction-layouts-20261225.csv")
REVIEW_SHA = "284cc645f33c9315c1235091318ac1b909dd226952d365b3d1e291e6e2ebc599"
LAYOUTS = {(0, 1): "before_after_delta", (0, 2): "before_delta_after", (1, 0): "after_before_delta"}
SUBJECT = re.compile("\u5f52\u5c5e[\u4e8e]?(?:\u6bcd\u516c\u53f8(?:\u6240\u6709\u8005|\u80a1\u4e1c)|\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c)\u7684?\u51c0\u5229\u6da6")
BEFORE_AFTER = re.compile("(?:\u8c03\u6574|\u66f4\u6b63|\u53d8\u66f4|\u8ffd\u6eaf|\u4fee\u6b63|\u91cd\u8ff0)(\u524d|\u540e)")
DELTA = re.compile("(?:(?:\u8ffd\u6eaf)?\u8c03\u6574|\u66f4\u6b63|\u91cd\u8ff0|\u53d8\u66f4)(?:\u6570|\u91d1\u989d|\u989d)|\u5f71\u54cd(?:\u6570|\u91d1\u989d)?|\u5dee\u989d|\u5dee\u5f02")
YEAR = re.compile(r"(?<!\d)(20[01]\d|2020)(?!\d)")
PHASE = {"1231": re.compile("\u5e74\u5ea6|\u5e741[-\u81f3]12\u6708|\u5e7412\u670831\u65e5"),
         "0331": re.compile("\u5e74(?:\u7b2c\u4e00\u5b63\u5ea6|1[-\u81f3]3\u6708|3\u670831\u65e5)"),
         "0630": re.compile("\u5e74(?:\u534a\u5e74\u5ea6|\u4e0a\u534a\u5e74|1[-\u81f3]6\u6708|6\u670830\u65e5)"),
         "0930": re.compile("\u5e74(?:\u524d\u4e09\u5b63\u5ea6|1[-\u81f3]9\u6708|9\u670830\u65e5)")}
UNIT = re.compile(r"(?:\u5355\u4f4d[:(]?(?:\u4eba\u6c11\u5e01)?\u5143|\(\u5143\))")


def arithmetic(tokens, hashes, old, new):
    """Classify token positions only. The report subject and column headers are separate evidence."""
    if len(tokens) != 3:
        return "two_values" if len(tokens) == 2 else "more_than_three"
    if len(set(hashes)) != 3:
        return "repeated_value"
    a, b = hashes.index(old), hashes.index(new)
    layout = LAYOUTS.get((a, b))
    if not layout:
        return "other_order"
    return layout if tokens[a] + tokens[3 - a - b] == tokens[b] else "not_additive"


def header_match(text):
    phases = list(BEFORE_AFTER.finditer(text))
    changes = list(DELTA.finditer(text))
    if len(phases) != 2 or len(changes) != 1 or {v[1] for v in phases} != {"\u524d", "\u540e"}:
        return None
    order = {m[1]: m.start() for m in phases}
    delta = changes[0].start()
    if order["\u524d"] < delta < order["\u540e"]:
        return "before_delta_after"
    if order["\u524d"] < order["\u540e"] < delta:
        return "before_after_delta"
    if order["\u540e"] < order["\u524d"] < delta:
        return "after_before_delta"
    return None


def anchors(lines, at, period, layout):
    """Strict same-page screen. Never borrow a subject from a different row or page."""
    compact = ["".join(unicodedata.normalize("NFKC", row).split()) for row in lines[max(0, at - 40):at + 1]]
    row = compact[-1]
    previous = list(zip(range(at, at - len(compact) + 1, -1), reversed(compact[:-1]), strict=True))
    if layout not in LAYOUTS.values():
        return None
    if not SUBJECT.search(row) or any(t in row for t in ("\u7efc\u5408\u6536\u76ca", "\u6bcf\u80a1", "\u6263\u9664", "\u6263\u975e", "\u5c11\u6570\u80a1\u4e1c", "%")):
        return None
    if len(re.findall(r"\.\d\d(?!\d)", unicodedata.normalize("NFKC", lines[at]))) != 3:
        return None
    h, header = next(((i, s) for i, s in previous if BEFORE_AFTER.search(s)), (0, ""))
    if header_match(header) != layout:
        return None
    y, heading = next(((i, s) for i, s in previous if YEAR.search(s)), (0, ""))
    if period.endswith("1231") and re.search("\u5b63\u5ea6|\u534a\u5e74|\u4e2d\u671f|\u5e741[-\u81f3][369]\u6708", heading):
        return None
    if set(YEAR.findall(heading)) != {period[:4]} or not PHASE[period[4:]].search(heading):
        return None
    u, units = next(((i, s) for i, s in [(at + 1, row), *previous] if "\u5355\u4f4d" in s or "(\u5143)" in s), (0, ""))
    if not UNIT.search(units) or "\u4e07\u5143" in units or "\u5343\u5143" in units:
        return None
    return h, y, u


def disclosure_clocks(keys, missing, original):
    """Compare the earliest matched date for a missing component with a month-end, without repricing."""
    dates = defaultdict(set)
    for (key, period) in keys:
        code, day = key.split("/")
        dates[code, period].add(day)
    counts, initial = Counter(), Counter()
    issuers = set()
    for code, observations in missing.items():
        for cutoff, periods in observations.items():
            available = [d for p in periods for d in dates.get((code, p), ())]
            if not available:
                continue
            earliest = min(available)
            group = "before" if earliest < cutoff else "same_day" if earliest == cutoff else "later"
            counts[group] += 1
            issuers.add(code)
            prior = [original[code, p] for p in periods if (code, p) in dates]
            if any(r["publication"] >= cutoff for r in prior):
                initial["not_all_earlier"] += 1
            elif any(r["state"] != "unmarked" for r in prior):
                initial["earlier_with_warning"] += 1
            else:
                initial["earlier_unmarked"] += 1
    return {"issuer_months": sum(counts.values()), "issuers": len(issuers),
            "earliest_date": dict(counts), "matched_first_copies": dict(initial)}


def read_layouts(path=REVIEW):
    require(text_sha256(path) == REVIEW_SHA, "Changed correction layouts")
    with path.open(encoding="ascii", newline="") as stream:
        rows = list(csv.DictReader(stream))
    entries = {}
    for row in rows:
        day = row["publication"]
        key = (row["symbol"] + "/" + day, row["period"])
        fields = ("page", "line", "header_line", "period_line", "unit_line")
        p, n, h, y, u = (int(row[k]) for k in fields)
        require(key not in entries and min(p, n, h, y, u) > 0 and max(h, y) < n and u <= n
                and row["layout"] in LAYOUTS.values() and row["source"].startswith(URL + "finalpage/")
                and row["source"][len(URL) + 10:len(URL) + 20].replace("-", "") == day,
                "Invalid review location")
        entries[key] = (row["source"], row["layout"], p, n, h, y, u)
    return entries


def inspect_lines(requested, documents, review, prior):
    previous = {(r["symbol"] + "/" + r["publication"], r["period"]): r for r in prior}
    verified, locations = set(), {}
    equations, rows = defaultdict(set), Counter()
    line_totals = Counter()
    for _, key, url, pages in documents:
        for pg, page in enumerate(pages, 1):
            lines = page.splitlines()
            for n, line in enumerate(lines, 1):
                tokens = list(values(line))
                if len(tokens) < 2:
                    continue
                hashes = list(map(amount, tokens))
                for period, (old, new) in requested[key].items():
                    if not old or not new or old == new or old not in hashes or new not in hashes:
                        continue
                    pair = key, period
                    label = arithmetic(tokens, hashes, old, new)
                    rows[pair] += 1
                    line_totals[label] += 1
                    if label in LAYOUTS.values():
                        equations[pair].add(label)
                    checked = previous.get(pair)
                    if checked and (url, pg, n) == (checked["source"], int(checked["page"]), int(checked["line"])):
                        verify_columns(line, old, new, int(checked["after_column"]))
                        verified.add(pair)
                    context = anchors(lines, n - 1, period, label)
                    if context is not None:
                        require(pair not in locations, "Ambiguous layout evidence")
                        locations[pair] = (url, label, pg, n, *context)
    require(locations == review and verified == previous.keys(), "Different correction evidence")
    require(all(len(orders) == 1 for orders in equations.values()), "Conflicting equation order")
    return rows, line_totals, equations, verified


def report(root, evidence):
    missing, dated = gap_archive(root)
    require(pin([missing, dated]) == GAP_SHA, "Different issuer gaps")
    directory = json.loads((evidence / "other-index.json").read_bytes())
    require(pin(directory) == INDEX_SHA, "Different announcement index")
    first = filings(TABLE, evidence)
    requests = correction_requests(first, dated, directory)
    layouts = read_layouts()
    rows, lines, equations, prior = inspect_lines(requests, candidates(evidence, directory), layouts, read_checks())
    require(len(rows) == 293 and len(prior) == 13 and len(layouts) == 33, "Different review populations")
    combined = prior | layouts.keys()
    require(combined <= equations.keys(), "Unreconciled column review")
    return {"pairs": len(rows), "repeated_pairs": sum(n > 1 for n in rows.values()),
            "line_counts": dict(lines), "equations": len(equations),
            "by_layout": dict(Counter(next(iter(v)) for v in equations.values())),
            "layout_checks": len(layouts), "prior_checks": len(prior), "combined_checks": len(combined),
            "prior_overlap": len(prior & layouts.keys()),
            "same_line_clocks": disclosure_clocks(rows, missing, first),
            "arithmetic_clocks": disclosure_clocks(equations, missing, first),
            "reviewed_clocks": disclosure_clocks(combined, missing, first),
            "input_changes": 0, "returns_evaluated": False, "holdout_locked": True, "strategy_input_approved": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(report(args.root, args.evidence), sort_keys=True, allow_nan=False))
