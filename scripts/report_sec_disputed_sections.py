"""Read the exact HTML blocks at conflicting SEC offsets. This never changes an original section."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, datetime
import json
from pathlib import Path

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, documents, frozen, manifest, pin, receipt
from scripts.report_sec_navigation import (
    LONG_TITLE, NAVIGATION, PHRASE, TARGET, assess, compact, heading_start, label, navigation,
    position_map, qualify, totals,
)
from scripts.report_sec_periodic_coverage import read_tables, timing
from scripts.report_sec_periodic_sections import (
    BLOCK, HIDDEN, IGNORE, KINDS, RECEIPTS, SECTIONS, structural,
)
from scripts.report_sec_source_pilot import require

REVIEW = "07ccb4839dcefbab516dc02e08c90cf724b703ecf1cb8fb6203c282b9ebcbac9"
DISPUTED = ("start_disagreement", "end_disagreement")
TITLES = {
    ("10-Q", "mdna", "3"): ("quantitativeandqualitativedisclosuresaboutmarketrisk",),
    ("10-Q", "risk", "2"): (
        "unregisteredsalesofequitysecuritiesanduseofproceeds",
        "unregisteredsalesofequitysecuritiesuseofproceedsandissuerpurchasesofequitysecurities",
    ),
    ("10-Q", "risk", "5"): ("otherinformation",),
    ("10-K", "risk", "1b"): ("unresolvedstaffcomments",),
}


def blocks(body, stream):
    """Project every native block to its visible character interval, without following links."""
    from lxml import etree

    root = etree.HTML(body.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
    require(root is not None, "No SEC filing body")
    divisions = {0}
    pieces = []
    length = 0

    def append(raw):
        nonlocal length
        if raw:
            text = compact(raw)
            length += len(text)
            pieces.append(text)

    def walk(node):
        if (not isinstance(node.tag, str) or node.tag in IGNORE or "hidden" in node.attrib
                or HIDDEN.search(node.get("style", ""))):
            return
        if node.tag in BLOCK:
            divisions.add(length)
        append(node.text)
        for child in node:
            walk(child)
            append(child.tail)
        if node.tag in BLOCK:
            divisions.add(length)

    walk(root)
    require("".join(pieces) == stream, "Native SEC blocks changed the visible stream")
    divisions.add(length)
    return sorted(divisions)


def isolated(stream, edges, pos):
    i = bisect_left(edges, pos)
    if i + 1 >= len(edges) or edges[i] != pos:
        return ""
    return label(stream[pos:edges[i + 1]])


def title_key(title, part, item, variants):
    for prefix in ("part" + part + "item" + item, "item" + item):
        for text in variants:
            if title == prefix + text:
                return text
    return ""


def check_start(stream, edges, form, kind, start, target):
    part, item, _ = TARGET[form, kind]
    phrase = PHRASE[kind]
    titles = (phrase, phrase + LONG_TITLE)
    numbered = [a for a in edges if target <= a < start and
                title_key(isolated(stream, edges, a), part, item, titles)]
    labels = label(stream[target:start])
    counts = dict(source_to_body=start - target, captions=labels.count(phrase), numbered=len(numbered),
                  navigation_marker="tableofcontents" in labels)
    if (len(numbered) == 1 and labels.count(phrase) == 2 and numbered[0] > target
            and isolated(stream, edges, target) == phrase and "tableofcontents" in labels
            and title_key(label(stream[numbered[0]:start]), part, item, titles)):
        return dict(counts, finding="repeated_caption_before_numbered_heading", confirmed_link=False)
    return dict(counts, finding="unresolved_start", confirmed_link=False)


def check_end(stream, edges, positions, links, form, kind, stop, info):
    part, _, ends = TARGET[form, kind]
    target, later = info["targets"][0], info["end_target"]
    item = info["end_item"]
    require(target < stop < later and heading_start(stream, later, part, item, dict(ends)[item]),
            "Unverified later item")
    block = isolated(stream, edges, stop)
    matches = [(number, title_key(block, part, number, TITLES.get((form, kind, number), ())))
               for number, _ in ends]
    found = [(n, caption) for n, caption in matches if caption]
    data = dict(displacement=later - stop, later=item, earlier_isolated=bool(found), confirmed_link=False)
    if len(found) != 1:
        return dict(data, finding="no_isolated_title")
    number, caption = found[0]
    ordered = [k for k, _ in ends]
    require(ordered.index(number) < ordered.index(item), "Unordered printed items")
    data["earlier"] = number
    # Search all earlier references to this exact item. Keep links with incomplete labels separate.
    anchors, other, candidates = set(), set(), set()
    for _, b, ref, title in links:
        if b > target or len(positions.get(ref, [])) != 1:
            continue
        pos = positions[ref][0]
        if not target < pos < later:
            continue
        if qualify(title, part, number, dict(ends)[number]):
            candidates.add(pos)
            if label(title).removeprefix("part" + part).removeprefix("item" + number) == caption:
                anchors.add(pos)
        if label(title) == "item" + number:
            other.add(pos)
    data.update(caption_targets=len(anchors), number_targets=len(other), qualified_targets=len(candidates))
    if len(candidates | other) > 1:
        return dict(data, finding="competing_targets")
    if not anchors and not other:
        return dict(data, finding="printed_without_matching_link" if not candidates else "caption_variation")
    pos, = anchors | other
    data["offset"] = pos - stop
    if not anchors:
        result = "item_number_only"
    elif pos == stop:
        result = "exact_caption"
    elif pos < stop and label(stream[pos:stop]) == "tableofcontents":
        result = "contents_marker"
    elif stop < pos < edges[bisect_left(edges, stop) + 1]:
        result = "within_printed_heading"
    else:
        result = "other_displacement"
    return dict(data, finding=result)


def inspect(body, saved, nav):
    text = structural(body)["text"]
    require(assess(body, text, saved) == nav, "Navigation or text changed")
    stream, destinations, links = navigation(body)
    edges = blocks(body, stream)
    findings = {}
    for k in KINDS:
        case = nav[k]
        if case["status"] not in DISPUTED:
            continue
        sec = saved[k]
        marks = position_map(text, [sec["start"], sec["stop"]])
        if case["status"] == "start_disagreement":
            review = check_start(stream, edges, saved["form"], k, marks[sec["start"]], case["targets"][0])
        else:
            review = check_end(stream, edges, destinations, links, saved["form"], k, marks[sec["stop"]], case)
        findings[k] = dict(review, original=case["status"], long=sec["status"] == "long")
    return findings


def summary(pairs, indexed, nav, details):
    stories, counts = defaultdict(Counter), Counter()
    for key, fields in details.items():
        for k, review in fields.items():
            stats = stories[indexed[key]["form"] + "_" + k]
            stats[review["finding"]] += 1
            stats["long"] += int(review["long"])
            if review["original"] == "end_disagreement":
                stats["standalone"] += int(review["earlier_isolated"])
            counts[review["original"]] += 1
    require(counts == {"start_disagreement": 2, "end_disagreement": 26} and len(details) == 27,
            "Unexpected disputed sections")
    _, events = read_tables()
    affected = defaultdict(Counter)
    for event, source in zip(pairs, events, strict=True):
        current = event["current"]
        docs = ([current] if current else []) + event["candidates"]
        if not any(d["url"] in details for d in docs):
            continue
        require(current and int(source["index"]) == event["index"], "Event mismatch")
        clock = timing(datetime.fromisoformat(current["accepted"]), date.fromisoformat(current["filed"]),
                       date.fromisoformat(event["session"]), datetime.fromisoformat(source["results_accepted_utc"]))[0]
        group = "original_clock" if clock.endswith("_possible") else "late"
        a = affected[group]
        a["events"] += 1
        a["current"] += int(current["url"] in details)
        a["both_documents"] += int(len(docs) == 2 and all(d["url"] in details for d in docs))
        a["prior"] += int(any(r["url"] in details for r in event["candidates"]))
        if len(docs) == 2:
            a["pairs"] += 1
            a["both_long"] += int(all(indexed[r["url"]][k]["status"] == "long" for k in KINDS for r in docs))
            require(not all(nav[r["url"]][k]["status"] == "both" for k in KINDS for r in docs),
                    "Disputed pair entered the reference count")
    return dict(discrepancies=counts, documents=len(details), by_source=stories, affected=affected,
                remaining=totals(pairs, indexed, nav)["timing"])


def report(output=OUTPUT, *, save=False):
    refs = {}
    store = DataStore(output)
    pairs = frozen()
    records = documents(pairs)
    indexed = json.loads((output / "section-index" / (SECTIONS + ".json")).read_bytes())
    nav = json.loads((output / "navigation" / (NAVIGATION + ".json")).read_bytes())
    require(pin(indexed) == SECTIONS and pin(nav) == NAVIGATION and records.keys() == indexed.keys() == nav.keys(),
            "Changed SEC inputs")
    details = {}
    for url, record in records.items():
        body, refs[url] = receipt(output, store, record)
        if any(nav[url][k]["status"] in DISPUTED for k in KINDS):
            details[url] = inspect(body, indexed[url], nav[url])
    evidence = manifest(refs)
    require(evidence["receipts_sha256"] == RECEIPTS and
            evidence == json.loads((output / "verified.json").read_bytes()), "Unverified SEC archive")
    results = summary(pairs, indexed, nav, details)
    record = dict(details=details, receipts=RECEIPTS, sections=SECTIONS, navigation=NAVIGATION)
    digest = pin(record)
    require(digest == REVIEW, "SEC block evidence changed")
    if save:
        path = output / "section-checks" / (digest + ".json")
        if not path.exists():
            write_json(path, record)
        require(json.loads(path.read_bytes()) == record, "Changed review output")
    return dict(results, evidence=digest, original_changes=0, historical_delivery_verified=False,
                strategy_input_approved=False, trials_run=0, orders_authorized=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, default=OUTPUT)
    cli.add_argument("--save", action="store_true")
    options = cli.parse_args()
    print(json.dumps(report(options.output, save=options.save), sort_keys=True))
