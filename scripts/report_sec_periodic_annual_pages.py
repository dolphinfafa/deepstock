"""Compare literal page breaks to each of the 36 original repeated annual risk markers."""
from __future__ import annotations

import argparse
from bisect import bisect_left, bisect_right
from collections import Counter
import json
import re

from scripts.report_sec_navigation import compact
from scripts.report_sec_periodic_annual_repeats import (
    ANNUALS, GUARDS, OUTPUT, PROOF as REPEATS, QUEUE, ROOT, SECTIONS, DataStore, blocks, inspect_one, label,
    navigation, pin, position_map, previous, receipt, require, source_list, structural, write_json,
)
from scripts.report_sec_periodic_sections import HIDDEN, IGNORE


PROOF = "3409f72fc4d818b84500405563342d8f98885833216d19a20dfb879bccf09008"
BREAK = re.compile(r"\s*((?:page-)?break-(before|after))\s*:\s*(always|page|left|right|recto|verso)\s*(?:!important\s*)?",
                   re.I | re.ASCII)


def breaks(body):
    from lxml import etree

    root = etree.HTML(body.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
    require(root is not None, "Cannot inspect source pages")
    stream, marks, size = [], [], 0

    def append(value):
        nonlocal size
        if value:
            clean = compact(value)
            size += len(clean)
            stream.append(clean)

    def walk(node):
        style = node.get("style", "")
        if not isinstance(node.tag, str) or node.tag in IGNORE or "hidden" in node.attrib or HIDDEN.search(style):
            return
        rules = [found for rule in style.split(";") if (found := BREAK.fullmatch(rule)) is not None]
        start = size
        append(node.text)
        for child in node:
            walk(child)
            append(child.tail)
        for test in rules:
            pos = start if test[2].lower() == "before" else size
            marks.append(dict(position=pos, kind=test[1].lower(), value=test[3].lower(), tag=node.tag))

    walk(root)
    return "".join(stream), sorted(marks, key=lambda r: r["position"])


def preceding(stream, markers, edges, a):
    i = bisect_right(markers, a)
    if not i:
        return dict(distance=None, prefix="not_declared", number=False)
    start = markers[i-1]
    prefix = label(stream[start:a])
    category = ("exact" if start == a else "empty" if not prefix else "contents" if prefix == "tableofcontents"
                else "page" if prefix.isdigit() else "page_contents" if re.fullmatch(r"\d+tableofcontents", prefix)
                else "other")
    j = bisect_left(edges, start)
    page_number = j > 0 and edges[j] == start and label(stream[edges[j-1]:start]).isdigit()
    return dict(distance=a-start, prefix=category, number=bool(page_number))


def location(positions, starts, current, following):
    require(positions == sorted(set(positions)) and current < following, "Repeated or inverted boundary")
    return dict(next_breaks=bisect_right(positions, following)-bisect_right(positions, current),
                exact_target=current in starts,
                target_offsets=[t-current for t in starts],
                same_page=[bisect_right(positions, k) == bisect_right(positions, current) for k in starts])


def compare(body, text, original, reviewed):
    require(inspect_one(body, text, original) == reviewed, "Changed original markers")
    stream, marks = breaks(body)
    points = sorted({r["position"] for r in marks})
    visible, _, _ = navigation(body)
    require(visible == stream == "".join(text.split()), "Changed visible text")
    edges = blocks(body, stream)
    readings = reviewed["records"]
    positions = position_map(text, [v[k] for v in readings for k in ("start", "body", "stop")])
    targets = original["navigation"]["targets"]
    result = []
    for i, r in enumerate(readings):
        left, right = positions[r["start"]], positions[r["stop"]]
        if i < len(readings)-1:
            require(right == positions[readings[i+1]["start"]], "Unexpected intervening item")
        declared = preceding(stream, points, edges, left)
        links = location(points, targets, left, right)
        require(links["target_offsets"] == [q[i] for q in reviewed["offsets"]], "Different target distance")
        result.append(dict(index=i+1, earlier=pin(r), end=r["reason"] == "end", continued=r["continued"],
                           zero_words=r["words"] == 0, **declared, **links))
    end = preceding(stream, points, edges, positions[readings[-1]["stop"]])
    return dict(source=pin(reviewed), metadata=pin(marks), declarations=len(marks), unique=len(points),
                kinds=dict(Counter(m["kind"] for m in marks)), final=end, records=result,
                target_at_break=[p in points for p in targets], confirmed=False)


def inspect():
    queue = source_list()
    verified = previous(ROOT / "verified", ANNUALS)
    prior = previous(ROOT / "repeated-markers", REPEATS)
    sections = previous(ROOT / "section-audit", SECTIONS)
    require(pin(queue) == QUEUE and len(sections["records"]) == 106 and len(prior["records"]) == 3,
            "Different annual selection")
    details = {}
    for url, record in prior["records"].items():
        old, row = sections["records"][url], queue["annuals"][url]
        proof = verified["records"][url]
        where = OUTPUT if proof["original"] else ROOT
        body, ref = receipt(where, DataStore(where), row)
        text = structural(body)["text"]
        require(row["form"] == "10-K" and pin(proof) == old["source"] and proof["selection"] == pin(row)
                and ref == proof["receipt"] and pin(text) == proof["projection"] and pin(old) == record["source"],
                "Changed receipt or projection")
        details[url] = compare(body, text, old, record)
    require(sum(len(r["records"]) for r in details.values()) == 36, "Changed risk heading count")
    return dict(host="quantitative", inputs=[REPEATS, ANNUALS, SECTIONS, QUEUE], records=details, **GUARDS)


def counts(packet):
    results = {}
    for url, record in packet["records"].items():
        rows = record["records"]
        results[url.rsplit("/", 1)[-1]] = dict(
            count=len(rows), declarations=record["declarations"], unique=record["unique"], rules=record["kinds"],
            before=Counter(r["prefix"] for r in rows), after=Counter(r["next_breaks"] for r in rows[:-1]),
            continued=sum(r["continued"] for r in rows), numbers=sum(r["number"] for r in rows),
            zero=sum(r["zero_words"] for r in rows), end_breaks=rows[-1]["next_breaks"],
            target=record["target_at_break"], hit=[r["index"] for r in rows if r["exact_target"]],
            page=[r["index"] for r in rows if any(r["same_page"])], end=record["final"])
    return results


def report(*, save=False):
    doc = inspect()
    require(pin(doc) == PROOF, "Changed annual pages")
    if save:
        path = ROOT / "repeated-pages" / (PROOF+".json")
        if not path.exists():
            write_json(path, doc)
        require(previous(path.parent, PROOF) == doc, "Changed retained declarations")
    return dict(proof=PROOF, counts=counts(doc), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
