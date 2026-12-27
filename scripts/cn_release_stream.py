"""Auditable monthly income states. Publication on the cutoff date remains unavailable."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date
from itertools import groupby
import re

from scripts.report_cn_correction_evidence import amount
from scripts.report_cn_statement_evidence import require

DIGEST = re.compile(r"[0-9a-f]{64}")
SOURCES = ("1", "joined")


def day(value):
    require(type(value) is str and len(value) == 8 and value.isascii() and value.isdigit(), "Wrong calendar precision")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        require(False, "Invalid calendar date")
    require(parsed.strftime("%Y%m%d") == value, "Invalid calendar date")
    return value


def roles(latest):
    require(latest[4:] in ("0331", "0630", "0930", "1231"), "Unsupported fiscal period")
    parts = {"current": latest}
    if latest[4:] != "1231":
        old = str(int(latest[:4]) - 1)
        parts.update(annual=old + "1231", interim=old + latest[4:])
    return parts


def grouped(entries):
    """Combine exact duplicates. A same-day disagreement is a single unresolved observation."""
    groups = defaultdict(lambda: defaultdict(set))
    for origin, period, published, token in entries:
        require(origin in ("1", "4", "5") and day(period) < day(published) <= "20201231"
                and period[4:] in ("0331", "0630", "0930", "1231"), "Unexpected period, class or date")
        require(type(token) is str and (DIGEST.fullmatch(token) or token == "-" or (origin == "4" and token == "!")),
                "Wrong amount fingerprint")
        for key in (("1", "joined") if origin == "1" else ("joined",) if origin == "5" else ("4",)):
            groups[published, key, period][token].add(origin)
    for (stamp, key, period), amounts in sorted(groups.items()):
        token = next(iter(amounts)) if len(amounts) == 1 else "?"
        yield stamp, key, period, token, sorted({s for source in amounts.values() for s in source})


def snapshots(entries, cutoffs):
    """Advance only when the release date is strictly earlier. The snapshot does not retain mutable views."""
    require(cutoffs and cutoffs == sorted(set(cutoffs)), "Expected distinct increasing cutoffs")
    by_source = {k: {} for k in (*SOURCES, "4")}
    stream = iter(grouped(entries))
    pending = next(stream, None)
    for cut in cutoffs:
        require("20111230" <= day(cut) <= "20201130", "Outside the fixed development cutoffs")
        while pending is not None and pending[0] < cut:
            stamp, key, period, token, sources = pending
            by_source[key][period] = (stamp, token, sources)
            pending = next(stream, None)
        results = {}
        for key in SOURCES:
            available = by_source[key]
            components = []
            if available:
                for role, p in roles(max(available)).items():
                    stamp, token, kinds = available.get(p, (None, None, []))
                    other, compared, _ = by_source["4"].get(p, (None, None, []))
                    components.append([role, p, stamp, token, kinds.copy(), other, compared])
            results[key] = components
        yield cut, results


def total(components, values):
    """Only exact signed fen form a trailing total. Preserve missing and conflicting releases."""
    if not components:
        return None
    mapping = {role: p for role, p, *_ in components}
    require("current" in mapping and len(mapping) == len(components) and mapping == roles(mapping["current"]),
            "Different period or role")
    if any(row[3] in (None, "?", "-") for row in components):
        return None
    result = 0
    for role, _, _, token, *_ in components:
        require(token in values and type(values[token]) is int and amount(values[token]) == token,
                "Different signed component")
        result += (-1 if role == "interim" else 1) * values[token]
    return result


def warning(components):
    if any(r[3] in (None, "?", "-") for r in components):
        return None
    notices = [r[6] for r in components if r[5] and r[5] >= r[2] and r[6] != r[3]]
    if not notices:
        return None
    return "ambiguous" if any(v in ("?", "-", "!") for v in notices) else "different"


def verify_reference(results, detail):
    """Compare each present and absent term with the separate SQL materialization."""
    expected = sorted((source, role, period, stamp, token, later, compared)
                      for source, records in results.items() for role, period, stamp, token, _, later, compared in records)
    require(expected == sorted(detail), "Different role, publication date or signed value")


def terminal(entries):
    """Negative control only. Do not use a terminal state to produce a cutoff observation."""
    final = {s: {} for s in SOURCES}
    for stamp, source, period, token, _ in grouped(entries):
        if source in SOURCES:
            final[source][period] = stamp, token
    return final


def later_effect(components, known, end, amounts, cut):
    """Hold the dated fiscal periods fixed. Late changes are counted separately from dated inputs."""
    stats = Counter()
    if not components:
        stats["no_period"] = 1
        return stats
    alternate = []
    for role, period, stamp, token, *_ in components:
        last, value = end.get(period, (None, None))
        alternate.append([role, period, last, value])
        if (last, value) != (stamp, token):
            require(last and last >= cut and (not stamp or last > stamp), "Terminal record precedes the cutoff")
            stats["later_version"] = 1
            if value != token:
                stats["different_terms"] = 1
                stats["role_" + role] = 1
    latest = total(alternate, amounts)
    if known is None:
        stats["would_fill" if latest is not None else "still_incomplete"] = 1
    elif latest is None:
        stats["would_lose"] = 1
    elif latest != known:
        stats["different_total"] = 1
        if latest * known < 0:
            stats["opposite"] = 1
        if latest * known == 0:
            stats["zero_transition"] = 1
    elif stats["different_terms"]:
        stats["offsetting"] = 1
    elif stats["later_version"]:
        stats["same_amount"] = 1
    else:
        stats["unchanged"] = 1
    return stats


def ordered_detail(cursor):
    for (code, cutoff), rows in groupby(cursor, key=lambda row: row[:2]):
        yield (code, cutoff), [r[2:] for r in rows]
