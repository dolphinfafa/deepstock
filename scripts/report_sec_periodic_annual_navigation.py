"""Review native heading and fragment boundaries of the 106 pinned prior-year annual filings."""
from __future__ import annotations

import argparse
from bisect import bisect_left
from collections import Counter
import json

from scripts.report_sec_disputed_sections import blocks, check_end, label, navigation, position_map, qualify
from scripts.report_sec_periodic_annual_risk_text import (
    ANNUALS, GUARDS, OUTPUT, PROOF as SECTIONS, QUEUE, ROOT, DataStore, assess, measure, pin, previous, receipt,
    require, source_list, structural, write_json,
)
from scripts.report_sec_periodic_sections import headings, title_end


PROOF = "8db208f882f57d7ec7a70c19751c912aabbab69a2878e63f33178d0970d65bd1"
TITLES = {"1a": ("riskfactors", "riskfactor"), "1b": ("unresolvedstaffcomments", "unresolvedstaffcomment"),
          "1c": ("cybersecurity",), "2": ("properties",)}


def printed(stream, edges, pos, number):
    index = bisect_left(edges, pos)
    prefixes = ("partiitem"+number, "item"+number)
    candidates = {prefix+caption for prefix in prefixes for caption in TITLES[number]}
    if index >= len(edges) or edges[index] != pos:
        return dict(layout="inline", stop=None)
    for k in range(index+1, len(edges)):
        text = label(stream[pos:edges[k]])
        if text in candidates:
            return dict(layout="isolated" if k == index+1 else "split", stop=edges[k])
        if not any(t.startswith(text) for t in candidates):
            break
    return dict(layout="other", stop=None)


def landing(stream, edges, nav, positions, links, begin, number):
    proof = printed(stream, edges, begin, number)
    caption = TITLES[number][0]
    counts = Counter()
    for _, b, key, title in links:
        if b > begin or positions.get(key) != [begin]:
            continue
        text = label(title)
        if qualify(title, "i", number, caption):
            kind = "complete"
        elif text in ("item"+number, "partiitem"+number):
            kind = "number"
        elif text.isdigit():
            kind = "page"
        else:
            kind = "other"
        counts[kind] += 1
    target = nav["targets"][0] if number == "1a" and len(nav["targets"]) == 1 else None
    if target is None:
        offset, prefix = None, "none"
    else:
        offset = target-begin
        gap = label(stream[min(target, begin):max(target, begin)])
        prefix = ("exact" if not offset else "after" if offset > 0 else "contents" if gap == "tableofcontents" else
                  "empty" if not gap else "page" if gap.isdigit() else "other")
    return dict(proof, start=begin, number=number, direct=dict(counts), offset=offset, position=prefix)


def audit(body, text, section, nav):
    stream, positions, links = navigation(body)
    require(stream == "".join(text.split()), "Unmapped printed coordinates")
    edges = blocks(body, stream)
    failures = Counter()
    for _, b, key, title in links:
        if qualify(title, "i", "1a", "riskfactors"):
            marks = positions.get(key, ())
            kind = ("missing" if not marks else "duplicate" if len(marks) > 1 else "backward" if marks[0] < b
                    else "forward")
            failures[kind] += 1
    require(sum(failures.values()) == nav["caption_links"] and failures["forward"] == nav["forward_links"],
            "Changed link classification")
    result = dict(status=nav["status"], links=dict(failures), checked=nav["status"] == "both")
    if section["words"] is None:
        require(nav["status"] == "unbounded", "Inconsistent missing section")
        return dict(result, counts={k: section[k] for k in ("headings", "candidates", "unbounded", "contents")})
    items = headings(text)
    start, = [h[0] for h in items if title_end(text, h, "10-K", "risk") == section["start"]]
    end, = [h for h in items if h[0] == section["stop"] and h[3] in ("1b", "1c", "2")]
    marks = position_map(text, [start, section["start"], end[0]])
    begin, stop = marks[start], marks[end[0]]
    require(begin < marks[section["start"]] < stop, "Inverted printed section")
    opening = landing(stream, edges, nav, positions, links, begin, "1a")
    closing = landing(stream, edges, nav, positions, links, stop, end[3])
    if opening["stop"] is not None:
        require(opening["stop"] >= marks[section["start"]] and not label(stream[marks[section["start"]]:opening["stop"]]),
                "Unexpected text beyond numbered title")
    disagreement = None
    if nav["status"] == "end_disagreement":
        disagreement = check_end(stream, edges, positions, links, "10-K", "risk", stop, nav)
    return dict(result, opening=opening, closing=closing, disagreement=disagreement,
                printed=all(m["stop"] is not None for m in (opening, closing)))


def read(row, verified, old):
    base = OUTPUT if verified["original"] else ROOT
    body, ref = receipt(base, DataStore(base), row)
    require(row["form"] == "10-K" and verified["receipt"] == ref and pin(verified) == old["source"]
            and pin(row) == verified["selection"], "Changed annual filing")
    parsed = structural(body)
    text = parsed["text"]
    body_sections = measure(row, parsed)
    mapped = assess(body, text, body_sections)
    require(pin(text) == verified["projection"] and pin(body_sections) == old["boundaries"]
            and pin(mapped) == old["mapping"] and old["navigation"] == mapped["risk"] and mapped["same_projection"]
            and old["risk"] == body_sections["risk"], "Changed visible annual boundaries")
    return dict(evidence=pin(old), **audit(body, text, old["risk"], old["navigation"]))


def inspect(*, progress=False):
    queue = source_list()
    verified = previous(ROOT / "verified", ANNUALS)
    original = previous(ROOT / "section-audit", SECTIONS)
    require(pin(queue) == QUEUE and len(queue["annuals"]) == 106
            and queue["annuals"].keys() == original["records"].keys() == verified["records"].keys(),
            "Different annual link set")
    docs = {}
    for key, item in queue["annuals"].items():
        docs[key] = read(item, verified["records"][key], original["records"][key])
        if progress and len(docs) % 20 == 0:
            print("reviewed", len(docs), flush=True)
    pairs = []
    for event, old in zip(queue["events"], original["events"], strict=True):
        require(old["source"] == pin(event) and old["index"] == event["index"], "Changed event")
        if not old.get("both"):
            continue
        a, b = [docs[k] for k in event["annuals"]]
        require(old["mapped"] == (a["checked"] and b["checked"]), "Inconsistent original pair")
        pairs.append(dict(source=pin(old), index=old["index"], combined=old["combined"], mapped=old["mapped"],
                          printed=all(r.get("printed") for r in (a, b)), statuses=[a["status"], b["status"]]))
    require(len(pairs) == 56 and sum(r["combined"] for r in pairs) == 20, "Changed paired set")
    return dict(host="quantitative", inputs=[SECTIONS, ANNUALS, QUEUE], records=docs, pairs=pairs, **GUARDS)


def profile(group):
    bounded = [row for row in group if "opening" in row]
    starts, ends = [[r[k] for r in bounded] for k in ("opening", "closing")]
    return dict(total=len(group), bounded=len(bounded), printed=sum(r["printed"] for r in bounded),
                opening=Counter(v["layout"] for v in starts), closing=Counter(v["layout"] for v in ends),
                relation=Counter(v["position"] for v in starts), items=Counter(v["number"] for v in ends),
                start_links=Counter(k for v in starts for k in v["direct"]),
                end_links=Counter(k for v in ends for k in v["direct"]),
                any_start=sum(bool(v["direct"]) for v in starts), any_end=sum(bool(v["direct"]) for v in ends),
                both_linked=sum(bool(r["opening"]["direct"] and r["closing"]["direct"]) for r in bounded))


def counts(data):
    docs = list(data["records"].values())
    groups = {k: profile([v for v in docs if v["status"] == k]) for k in sorted({r["status"] for r in docs})}
    pairs = data["pairs"]
    return dict(statuses=groups, unresolved=profile([r for r in docs if not r["checked"]]),
                combined=sum(r["combined"] for r in pairs), mapped=sum(r["mapped"] for r in pairs),
                printed=sum(r["printed"] for r in pairs), total=len(pairs),
                status_pairs=Counter(k for r in pairs for k in set(r["statuses"]) if k != "both"),
                classifications=Counter(v["disagreement"]["finding"] for v in docs if v.get("disagreement")))


def report(*, save=False):
    packet = inspect()
    require(pin(packet) == PROOF, "Changed annual navigation review")
    if save:
        path = ROOT / "navigation" / (PROOF+".json")
        if not path.exists():
            write_json(path, packet)
        require(previous(path.parent, PROOF) == packet, "Different annual audit output")
    return dict(proof=PROOF, counts=counts(packet), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
