"""Inventory only marked omissions in the fixed 2024 5.02 source cohort. No provider requests."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import re

from scripts.report_us_departure_extracts import (
    AREA, ENDPOINTS, EXTRACTS, GUARDS, KEYS, MINIMUM, RECEIPTS, ROOT, body, build, fingerprint,
    normalize, persist, pin, read_all, require, select,
)
from scripts.report_us_departure_passages import validate

PUBLIC = "111643b6e9cbcb1a4ccb7299c45994453f9515630519d874ca796710820796d7"
OBSERVED = "1e1ba44b0cff3359805a93333c7c2aaa5c2b09a37d2efa8ba53d12570a7e4827"
MARKS = re.compile(r"(?:\.{3,}|\u2026)+")


def sections(raw):
    """In the original string only. Do not invent breaks at punctuation or silently drop short pieces."""
    raw_parts = MARKS.split(raw)
    parts = [normalize(p) for p in raw_parts]
    require(normalize(raw) and "".join(parts) == normalize(raw), "Passage lost content")
    return tuple(parts)


def disposition(stats):
    require(len(stats) == 3, "Wrong omission fields")
    alternatives, sizes, refs = stats
    require(type(alternatives) is int and alternatives > 0 and isinstance(sizes, list)
            and isinstance(refs, list), "Wrong occurrence record")
    if alternatives != 1:
        require(not sizes and not refs, "Cannot select one of several layouts")
        return "conflict"
    require(sizes and any(sizes) and all(type(x) is int and x >= 0 for x in sizes), "Invalid partition")
    nonempty = [v for v in sizes if v]
    if len(nonempty) == 1:
        require(not refs, "Single piece incorrectly marked")
        return "none" if len(sizes) == 1 else "edge"
    if min(nonempty) < MINIMUM:
        require(not refs, "Cannot omit short passages")
        return "short"
    for ref in refs:
        validate(ref)
    require([r[0] for r in refs] == nonempty, "Changed internal sequence")
    return "internal"


def describe(acc, layouts):
    require(layouts, "Unknown passage")
    if len(layouts) != 1:
        return [len(layouts), [], []]
    parts = next(iter(layouts))
    nonempty = [s for s in parts if s]
    valid = len(nonempty) >= 2 and all(len(s) >= MINIMUM for s in nonempty)
    return [1, list(map(len, parts)), [fingerprint(acc, "support", x) for x in nonempty] if valid else []]


def ordering(intervals):
    """All positions are half-open. Repeated or missing evidence cannot identify a unique omission."""
    require(len(intervals) >= 2 and all(type(a) is int and type(b) is int and 0 <= a < b
            for matches in intervals for a, b in matches), "Invalid offsets")
    if any(not positions for positions in intervals):
        return "absent"
    if any(len(positions) > 1 for positions in intervals):
        return "ambiguous"
    spans = [positions[0] for positions in intervals]
    if any(a[0] > b[0] for a, b in zip(spans, spans[1:])):
        return "reversed"
    gaps = [b[0]-a[1] for a, b in zip(spans, spans[1:])]
    if min(gaps) < 0:
        return "overlap"
    return "ordered" if max(gaps) > 0 else "adjacent"


def literal(plain, pieces):
    hits = []
    for part in pieces:
        require(len(part) >= MINIMUM, "Short internal text")
        where = plain.find(part)
        matches = []
        while where >= 0 and len(matches) < 2:
            matches.append([where, where+len(part)])
            where = plain.find(part, where+1)
        hits.append(matches)
    return ordering(hits)


def filing(key, data, originals):
    acc = key[1]
    categories, text = ENDPOINTS
    primary, _ = select(key, data[text, acc], text)
    labels, _ = select(key, data[categories, acc], categories)
    full, section, _ = body(primary)
    plain = normalize(full)
    item = normalize(section)
    layouts = defaultdict(set)
    chars = Counter()
    for tag in labels:
        value = tag["supporting_text"]
        parts = sections(value)
        whole = fingerprint(acc, "support", normalize(value))
        require(whole is not None, "Unexpected short citation")
        layouts[tuple(whole)].add(parts)
        chars["dots"] += bool(re.search(r"\.{3,}", value))
        chars["ellipsis"] += "\u2026" in value
    require([list(ref) for ref in sorted(layouts)] == originals, "Original passage set changed")
    names, public = [], []
    for ref in sorted(layouts):
        group = layouts[ref]
        stats = describe(acc, group)
        classification = disposition(stats)
        public.append(stats)
        result = dict(form=classification, matched=any("".join(z) in plain for z in group))
        if classification == "internal":
            parts = [part for part in next(iter(group)) if part]
            result.update(body=literal(plain, parts), section=literal(item, parts))
        names.append(result)
    return public, dict(filing=key, labels=len(labels), marks=dict(chars), rows=names)


def summary(rows):
    passages = [p for f in rows for p in f["rows"]]
    require(len(passages) == 228 and sum(row["labels"] for row in rows) == 230 and len(rows) == 117,
            "Different original cohort")
    return dict(filings=len(rows), labels=230, distinct=len(passages), forms=Counter(p["form"] for p in passages),
                original=Counter(p["form"] for p in passages if p["matched"]),
                marks=sum((Counter(f["marks"]) for f in rows), Counter()),
                body=Counter(p["body"] for p in passages if "body" in p),
                section=Counter(p["section"] for p in passages if "section" in p))


def evidence(root):
    published, native = build(root)
    require(pin(published) == RECEIPTS and pin(native) == EXTRACTS, "Wrong prior source sample")
    keys, old, new, _ = read_all(root)
    data = old | new
    packets, details = [], []
    for key, (bound, _, references) in zip(keys, published["matches"], strict=True):
        require(bound == key, "Issuer mismatch across reports")
        stats, record = filing(key, data, references)
        packets.append([key, stats])
        details.append(record)
    share = dict(host="server", previous=RECEIPTS, filings=KEYS, partitions=packets, **GUARDS)
    aggregates = dict(host="server", source=EXTRACTS, transfer=pin(share), details=details,
                      counts=summary(details), **GUARDS)
    return share, aggregates


def report(root=ROOT, *, save=False):
    public, local = evidence(root)
    require(pin(public) == PUBLIC and pin(local) == OBSERVED, "Changed provider omissions")
    if save:
        base = root / "artifacts/research" / AREA
        persist(base / "partitions", public)
        persist(base / "omissions", local)
    return dict(proof=pin(local), public=pin(public), counts=local["counts"], **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
