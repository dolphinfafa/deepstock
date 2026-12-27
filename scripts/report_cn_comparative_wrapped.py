"""Confirm the order of explicit adjustment columns on the original PDF page independently of text line wrapping."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re

from deepstock.data.store import digest
from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT, INVENTORY, ROOT, ledger, locations
from scripts.cn_comparative_adjustments import EXPLICIT, READERS
from scripts.cn_comparative_flow import axes, coordinate
from scripts.cn_prior_sample import open_register
from scripts.cn_prior_text import VERSIONS
from scripts.cn_public_reports import resolve
from scripts.cn_release_stream import DIGEST
from scripts.report_cn_advanced_evidence import LOCKS, pin, require
from scripts.report_cn_advanced_quarter_grid import amount, interval, value
from scripts.report_cn_correction_evidence import MONEY
from scripts.report_cn_prior_readings import expanded


OWNER = "\u5f52\u5c5e\u4e8e\u4e0a\u5e02\u516c\u53f8\u80a1\u4e1c\u7684\u51c0\u5229\u6da6"
UNITS = {"\u5355\u4f4d:\u5143\u5e01\u79cd:\u4eba\u6c11\u5e01", "\u5355\u4f4d:\u4eba\u6c11\u5e01\u5143", "\u5355\u4f4d:\u5143,\u5e01\u79cd:\u4eba\u6c11\u5e01"}
ORDERS = {"\u8c03\u6574\u524d\u8c03\u6574\u540e": "explicit_before_first", "\u8c03\u6574\u540e\u8c03\u6574\u524d": "explicit_after_first"}
BLOCK = re.compile("\u73b0\u91d1\u6d41\u91cf\u8868|\u5229\u6da6\u8868|\u8d44\u4ea7\u8d1f\u503a\u8868|\u4e3b\u8981\u8d22\u52a1\u6570\u636e.{0,5}\u6307\u6807|\u6bcf\u80a1\u6536\u76ca|\u5355\u4f4d[:(]")


def targets(packet):
    for path, row in sorted(expanded(packet).items()):
        if row["period"].endswith("1231"):
            continue
        grouped = defaultdict(list)
        for engine in READERS:
            for page, line, label, *tokens in row[engine]["cells"]:
                if label in EXPLICIT:
                    grouped[page].append([engine, line, label, tokens])
        if grouped:
            yield path, row, dict(grouped), packet["secondary"].get(path, {}).get("outcome") == "expanded"


def located(base, scope, packet, cache, *, refresh=False):
    stores = locations(base, scope)
    require(packet["versions"] == VERSIONS, "Unknown native versions")
    for path, row, pages, legacy in targets(packet):
        file, sha = resolve(path, stores)
        require(sha == row["source"] == packet["ledger"][path][0] == digest(file), "Changed original")
        for page, candidates in sorted(pages.items()):
            require(1 <= page <= row["pages"], "Missing target page")
            points = coordinate(file, sha, page, cache, refresh=refresh, legacy=legacy)
            yield path, row, page, candidates, points


def column_bounds(parts):
    """Use the x positions of two printed adjustment captions, independently of all candidate values."""
    anchors = []
    index = 0
    for x, text in parts:
        if index in (0, 3) and text.startswith("\u8c03"):
            anchors.append(x)
        index += len(text)
    if len(anchors) != 2 or index != 6:
        return None
    left, right = anchors
    width = right - left
    if not 65 < width < 155 or left < 2 * width:
        return None
    return [0, left - width * 1.5 + 8, left - width * .5 + 14, left + width * .5 + 14,
            right + width * .5 + 14, 1400]


def title(lines, i, bounds, period):
    if i < 4:
        return False
    text = [interval(lines, j, 0, 1400) for j in range(i)]
    starts = [j for j, s in enumerate(text) if s in UNITS]
    if not starts:
        return False
    last = starts[-1]
    if last >= i - 1 or any(BLOCK.search(s) for s in text[last + 1:]):
        return False
    start = max(i - 4, last + 1)
    current = "".join(interval(lines, j, bounds[1], bounds[2]) for j in range(start, i))
    earlier = "".join(interval(lines, j, bounds[2], bounds[-2]) for j in range(start, i))
    months = {"0331": "3", "0630": "6", "0930": "9"}
    if period[4:] not in months:
        return False
    duration = "(1-" + months[period[4:]] + "\u6708)"
    return current == "\u5e74\u521d\u81f3\u62a5\u544a\u671f\u672b" + duration and earlier == "\u4e0a\u5e74\u521d\u81f3\u4e0a\u5e74\u62a5\u544a\u671f\u672b" + duration


def money_cells(lines, i, bounds):
    row = [interval(lines, i, x, y) for x, y in zip(bounds[:-1], bounds[1:], strict=True)]
    if (not all(MONEY.fullmatch(v) for v in row[1:4]) or row[0].endswith(("-", "+"))
            or not re.fullmatch(r"(?:\u4e0d\u9002\u7528|-?[0-9]+(?:\.[0-9]+)?%?)", row[4])):
        return None
    return row[0], [amount(value(v)) for v in row[1:4]]


def positioned(points, period):
    lines = axes(points)
    labels = [interval(lines, j, 0, 1400) for j in range(len(lines))]
    seen = []
    for i, heading in enumerate(labels):
        if heading not in ORDERS or i + 4 >= len(lines):
            continue
        bounds = column_bounds(lines[i][1])
        if not bounds or not title(lines, i, bounds, period):
            continue
        revenue = money_cells(lines, i + 1, bounds)
        if not revenue or revenue[0] != "\u8425\u4e1a\u6536\u5165":
            continue
        # Require a single split caption flanking the amount baseline. No other earnings role can intervene.
        row = money_cells(lines, i + 3, bounds)
        if not row or row[0] or labels[i + 2] + labels[i + 4] != OWNER:
            continue
        current, first, second = row[1]
        before, after = (first, second) if heading == "\u8c03\u6574\u524d\u8c03\u6574\u540e" else (second, first)
        seen.append(dict(heading=i, value=i + 3, label=ORDERS[heading], data=[current, after, before],
                         top=pin(labels[i - 4:i + 1]), revenue=pin(revenue), equal=before == after))
    return seen


def assess(row, claims, points):
    hits = [positioned(points[k], row["period"]) for k in READERS]
    given = sorted({c[0] for c in claims})
    result = "unresolved"
    equal = None
    if any(len(group) > 1 for group in hits):
        result = "ambiguous"
    elif all(hits):
        a, b = [group[0] for group in hits]
        if not all(a[key] == b[key] for key in ("label", "data", "revenue")):
            result = "disagree"
        elif not all((label, tokens) == (a["label"], a["data"]) for _, _, label, tokens in claims):
            result = "mismatch"
        elif not row["complete"] or any(row["conflict"]) or row["status"] not in ("direct", "name_only"):
            result = "original_warning"
        else:
            result = "same"
            equal = a["equal"]
    return dict(status=result, native=given, equal=equal, source=row["source"], version=pin(row),
                indices=[[[v["heading"], v["value"]] for v in group] for group in hits],
                claims=pin(claims), pages=pin(points), confirmation=pin(hits))


def measure(base, scope, cache, archive, *, refresh=False):
    require(scope in INVENTORY and DIGEST.fullmatch(archive), "Unknown original register")
    packet = open_register(base / ROOT / "readings", archive)
    require(packet["ledger"] == ledger(base, scope) and packet["source"] == INVENTORY[scope][-1],
            "Changes to source or host inventory")
    records = [[p, n, assess(r, refs, points)]
               for p, r, n, refs, points in located(base, scope, packet, cache, refresh=refresh)]
    return dict(scope=scope, archive=archive, reader_versions=VERSIONS, records=records, provider_values_used=False,
                returns_examined=False, **LOCKS)


def report(base, scope, cache, archive, *, save=False, refresh=False):
    data = measure(base, scope, cache, archive, refresh=refresh)
    records = data["records"]
    proof = pin(data)
    if save:
        require(persist(base / ROOT / "wrapped", data) == proof, "Different position result")
    return dict(scope=scope, proof=proof, pages=len(records), documents=len({p for p, _, _ in records}),
                statuses=Counter(str(len(v["native"])) + "/" + v["status"] for p, n, v in records),
                equal=sum(v["equal"] is True for _, _, v in records), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(INVENTORY))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--cache", type=Path, required=True)
    cli.add_argument("--archive", required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--refresh", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
