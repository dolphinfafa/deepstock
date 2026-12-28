"""Characterize all native Item 1A markers in the three annual reports with repeated headings."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter
import json

from scripts.report_sec_navigation import TARGET, check_one, end_agrees, heading_start, qualify
from scripts.report_sec_periodic_annual_navigation import (
    ANNUALS, GUARDS, OUTPUT, PROOF as NAVIGATION, QUEUE, ROOT, SECTIONS, DataStore, assess, blocks, headings,
    label, measure, navigation, pin, position_map, previous, printed, receipt, require, source_list, structural,
    title_end, write_json,
)
from scripts.report_sec_periodic_sections import WORDS, contents, valid_end


PROOF = "8f8822d89be2f8db0086691fd85d2ba7057af717d19d8e4722da3b5425e80e98"


def spans(text):
    items = headings(text)
    rows = []
    for i, item in enumerate(items):
        title = title_end(text, item, "10-K", "risk")
        if title is None:
            continue
        repeated = any(title_end(text, h, "10-K", "risk") is not None for h in items[i+1:])
        if contents(text, items, title, item[0], repeated):
            continue
        between = []
        for following in items[i+1:]:
            pos, offset, part, number = following
            if title_end(text, following, "10-K", "risk") is not None:
                kind = "another_start"
                break
            if number in ("1b", "1c", "2") and part in ("", "i") and valid_end(text, offset, number, "10-K", "risk"):
                kind = "end"
                break
            if part and part != "i":
                kind = "different_part"
                break
            between.append(number)
        else:
            kind, pos, number = "no_next_item", len(text), None
        require(pos >= title > item[0], "Reversed repeated boundaries")
        rows.append(dict(start=item[0], body=title, stop=pos, next=number, reason=kind,
                         other=between, words=len(WORDS.findall(text[title:pos]))))
    return rows


def block_observation(stream, edges, position, body):
    require(position < body, "Empty title")
    k = bisect_left(edges, position)
    exact = k < len(edges) and edges[k] == position
    j = bisect_left(edges, body)
    require(j < len(edges), "Missing end of heading block")
    tail = label(stream[body:edges[j]])
    phrase = label(stream[position:body])
    next_block = label(stream[edges[j]:edges[j+1]]) if j+1 < len(edges) else ""
    preceding = label(stream[edges[k-1]:edges[k]]) if exact and k else ""
    previous = label(stream[edges[k-2]:edges[k-1]]) if exact and k > 1 else ""
    return dict(title=pin(phrase), entire=pin(label(stream[position:edges[j]])), native=exact,
                layout=printed(stream, edges, position, "1a")["layout"], suffix=pin(tail),
                empty=not tail, continued=tail in ("continued", "contd"),
                next_continued=not tail and next_block in ("continued", "contd"),
                number=tail.isdigit(), contents_before=preceding == "tableofcontents",
                after_page=previous == "tableofcontents" and preceding.isdigit(),
                contents_after=next_block == "tableofcontents")


def end_links(stream, positions, links, stop, latest):
    part, _, endings = TARGET["10-K", "risk"]
    observed = []
    for _, b, ref, title in links:
        targets = positions.get(ref, [])
        if len(targets) != 1 or b > latest or targets[0] <= latest:
            continue
        dest = targets[0]
        for item, caption in endings:
            if qualify(title, part, item, caption):
                observed.append(dict(item=item, offset=dest-stop,
                                     heading=heading_start(stream, dest, part, item, caption),
                                     agrees=end_agrees(stream, dest, stop, part, item, caption)))
    return observed


def inspect_one(body, text, old):
    require(old["risk"]["status"] == "repeated_or_unbounded" and old["navigation"]["status"] == "unbounded",
            "Different original status")
    rows = spans(text)
    require(len(rows) == old["risk"]["headings"] == old["risk"]["unbounded"]+1 and
            old["risk"]["candidates"] == 1 and rows[-1]["reason"] == "end"
            and all(r["reason"] == "another_start" for r in rows[:-1]), "Changed repeated heading sequence")
    stream, positions, links = navigation(body)
    require(stream == "".join(text.split()), "Original character map mismatch")
    edges = blocks(body, stream)
    offsets = position_map(text, [r[k] for r in rows for k in ("start", "body", "stop")])
    targets = old["navigation"]["targets"]
    results = []
    for i, r in enumerate(rows):
        start, content = offsets[r["start"]], offsets[r["body"]]
        native = block_observation(stream, edges, start, content)
        result = dict(r, **native, pointed=start in targets,
                      internal=sum(start < t < content for t in targets),
                      label="first" if not i else "last" if i == len(rows)-1 else "middle",
                      links=sum(b <= start and positions.get(ref) == [start] for a, b, ref, title in links))
        results.append(result)
    final = rows[-1]
    closing = printed(stream, edges, offsets[final["stop"]], final["next"])
    check = check_one(stream, positions, links, "10-K", "risk",
                      dict(words=final["words"], start=final["body"], stop=final["stop"]), offsets)
    checked = end_links(stream, positions, links, offsets[final["stop"]], offsets[final["start"]])
    distances = [[target-offsets[r["start"]] for r in rows] for target in targets]
    return dict(source=pin(old), records=results, close=closing, final_item=final["next"], offsets=distances,
                end_links=checked,
                exact_starts=[r["label"] for r in results if r["pointed"]], original_targets=len(targets),
                final_navigation=check["status"], final_target=check.get("end_item"), confirmed=False)


def inspect():
    coverage = previous(ROOT / "navigation", NAVIGATION)
    archive = previous(ROOT / "verified", ANNUALS)
    sections = previous(ROOT / "section-audit", SECTIONS)
    queue = source_list()
    require(pin(queue) == QUEUE and len(coverage["records"]) == 106 and len(coverage["pairs"]) == 56
            and sum(v["combined"] for v in coverage["pairs"]) == 20, "Changed annual population")
    docs = {}
    for url, finding in coverage["records"].items():
        if finding["status"] != "unbounded":
            continue
        old = sections["records"][url]
        item, proof = queue["annuals"][url], archive["records"][url]
        base = OUTPUT if proof["original"] else ROOT
        body, ref = receipt(base, DataStore(base), item)
        original = structural(body)
        text = original["text"]
        measured = measure(item, original)
        navigated = assess(body, text, measured)
        require(ref == proof["receipt"] and pin(item) == proof["selection"] and pin(proof) == old["source"]
                and pin(text) == proof["projection"] and pin(measured) == old["boundaries"]
                and pin(navigated) == old["mapping"] and finding["evidence"] == pin(old),
                "Changed repeated annual evidence")
        docs[url] = inspect_one(body, text, old)
    require(len(docs) == 3 and sum(len(r["records"]) for r in docs.values()) == 36, "Unexpected annual selection")
    return dict(host="quantitative", inputs=[NAVIGATION, SECTIONS, QUEUE, ANNUALS], records=docs, **GUARDS)


def counts(packet):
    result = {}
    for name, entry in packet["records"].items():
        rows = entry["records"]
        result[name.rsplit("/", 1)[-1]] = dict(total=len(rows), blocks=len({r["entire"] for r in rows}),
            layout=Counter(r["layout"] for r in rows), following=Counter(r["reason"] for r in rows),
            other=sum(len(r["other"]) for r in rows), targets=entry["original_targets"], exact=entry["exact_starts"],
            links=[i+1 for i, r in enumerate(rows) if r["links"]], final=entry["final_navigation"],
            end_item=entry["final_item"], end=entry["close"]["layout"],
            agreed=sorted(set(r["item"] for r in entry["end_links"] if r["agrees"])),
            **{key: sum(v[key] for v in rows) for key in ("continued", "next_continued", "empty", "number",
                                                         "contents_before", "after_page", "contents_after", "internal")})
    return result


def report(*, save=False):
    packet = inspect()
    require(pin(packet) == PROOF, "Different original annual blocks")
    if save:
        path = ROOT / "repeated-markers" / (PROOF+".json")
        if not path.exists():
            write_json(path, packet)
        require(previous(path.parent, PROOF) == packet, "Different annual markers")
    return dict(proof=PROOF, counts=counts(packet), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
