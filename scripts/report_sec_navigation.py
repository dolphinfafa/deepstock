"""Compare frozen development filing boundaries to same-document navigation. Offline only."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import unquote

from deepstock.data.store import DataStore, write_json
from scripts.capture_sec_periodic_pairs import OUTPUT, documents, frozen, manifest, pin, receipt
from scripts.report_sec_periodic_coverage import read_tables, timing
from scripts.report_sec_periodic_sections import (
    HIDDEN, IGNORE, KINDS, PROJECTION, RECEIPTS, SECTIONS, normalize, projection,
)
from scripts.report_sec_source_pilot import require

NAVIGATION = "7047ff6e5d700bb798a757d030c2dd8df1efce25bb752c58e30cf350fc0b4570"

# Compare the independently pointed heading and the first subsequent form-specific item.
TARGET = {
    ("10-K", "risk"): ("i", "1a", (("1b", "unresolvedstaff"), ("1c", "cybersecurity"), ("2", "properties"))),
    ("10-K", "mdna"): ("ii", "7", (("7a", "quantitative"), ("8", "financialstatements"))),
    ("10-Q", "risk"): ("ii", "1a", (("2", "unregisteredsales"), ("3", "defaultsupon"),
                                    ("4", "minesafety"), ("5", "otherinformation"), ("6", "exhibits"))),
    ("10-Q", "mdna"): ("i", "2", (("3", "quantitative"), ("4", "controlsandprocedures"))),
}
PHRASE = {"risk": "riskfactors", "mdna": "managementsdiscussionandanalysis"}
LONG_TITLE = "offinancialconditionandresultsofoperations"


def compact(s):
    return normalize(s).replace(" ", "")


def label(s):
    return re.sub("[^a-z0-9]", "", s.lower().replace("&", "and"))


def navigation(body):
    """Keep printed character coordinates independent of the block-based section reader."""
    from lxml import etree

    root = etree.HTML(body.encode("utf-8"), parser=etree.HTMLParser(no_network=True, encoding="utf-8"))
    require(root is not None, "No root in primary filing")
    positions, links = defaultdict(list), []
    pieces, length = [], 0

    def append(piece):
        nonlocal length
        if piece:
            visible = compact(piece)
            length += len(visible)
            pieces.append(visible)

    def read(node):
        tag = node.tag
        if not isinstance(tag, str) or tag in IGNORE or "hidden" in node.attrib or HIDDEN.search(node.get("style", "")):
            return
        for ident in {node.get("id"), node.get("name") if tag == "a" else None}:
            if ident:
                positions[ident].append(length)
        destination = node.get("href", "") if tag == "a" else ""
        offset, first = length, len(pieces)
        append(node.text)
        for child in node:
            read(child)
            append(child.tail)
        if destination.startswith("#") and len(destination) > 1:
            title = "".join(pieces[first:])
            if title and len(title) <= 240:
                links.append((offset, length, unquote(destination[1:]), title))

    read(root)
    return "".join(pieces), positions, sorted(links)


def qualify(title, part, item, caption):
    """Discard isolated numbers, unrelated item titles and the opposite part."""
    text = label(title)
    for prefix in ("part" + part + "item" + item, "item" + item, ""):
        if text.startswith(prefix + caption):
            suffix = text[len(prefix + caption):]
            if caption == "riskfactors":
                return not suffix or suffix.isdigit()
            if caption == PHRASE["mdna"]:
                return not suffix or suffix.isdigit() or suffix.removeprefix(LONG_TITLE).isdigit() or suffix == LONG_TITLE
            return True
    return False


def position_map(text, marks):
    cols = sorted(set(marks))
    out = {}
    cursor = count = 0
    for n in cols:
        require(cursor <= n <= len(text), "Outside retained projection")
        count += len("".join(text[cursor:n].split()))
        out[n] = count
        cursor = n
    return out


def heading_start(stream, target, part, item, caption):
    """The fragment must land at a typed item or its printed caption, without a search ahead."""
    printed = label(stream[target:target + 260])
    for title in ("part" + part + "item" + item, "item" + item, ""):
        if printed.startswith(title + caption):
            return True
    return False


def start_agrees(stream, target, body_start, part, item, caption):
    # The prior reader starts after the text of the title.
    if not target < body_start <= target + 240:
        return False
    return qualify(stream[target:body_start], part, item, caption)


def end_agrees(stream, target, stop, part, item, caption):
    # The prior reader ends before the next item, sometimes including its part prefix.
    if abs(target - stop) > 36:
        return False
    gap = label(stream[min(target, stop):max(target, stop)])
    markers = ("", "part" + part, "item" + item, "part" + part + "item" + item)
    return gap in markers and heading_start(stream, stop, part, item, caption)


def check_one(stream, destinations, links, form, kind, saved, offsets):
    part, item, ends = TARGET[form, kind]
    phrase = PHRASE[kind]
    printed = [(a, b, ref) for a, b, ref, title in links if qualify(title, part, item, phrase)]
    unique = [(a, b, destinations[k][0]) for a, b, k in printed if len(destinations.get(k, [])) == 1
              and destinations[k][0] >= b]
    starts = sorted({p for a, b, p in unique})
    stats = dict(caption_links=len(printed), forward_links=len(unique), targets=starts)
    if saved.get("words") is None:
        return dict(stats, status="unbounded")
    if not printed or not unique:
        return dict(stats, status="unresolved_link" if printed else "no_caption")
    if len(starts) != 1:
        return dict(stats, status="ambiguous_start")
    target = starts[0]
    begin, stop = offsets[saved["start"]], offsets[saved["stop"]]
    if not heading_start(stream, target, part, item, phrase):
        return dict(stats, status="imprecise_target")
    if not start_agrees(stream, target, begin, part, item, phrase):
        return dict(stats, status="start_disagreement")
    first_link = min(a for a, _, _ in unique)
    candidates = []
    for a, b, dest, title in links:
        if a <= first_link or b > target or len(destinations.get(dest, [])) != 1:
            continue
        pos = destinations[dest][0]
        if pos <= target:
            continue
        for number, caption in ends:
            if qualify(title, part, number, caption) and heading_start(stream, pos, part, number, caption):
                candidates.append((a, pos, number, caption))
    if not candidates:
        return dict(stats, status="start_only")
    _, pos, number, caption = min(candidates)
    if any(p < pos or (n == number and p != pos) for _, p, n, _ in candidates):
        return dict(stats, status="ambiguous_end")
    result = "both" if end_agrees(stream, pos, stop, part, number, caption) else "end_disagreement"
    return dict(stats, status=result, end_target=pos, end_item=number)


def assess(body, text, saved):
    require(sha256(text.encode()).hexdigest() == saved["normalized_sha256"], "Different normalized document")
    stream, positions, links = navigation(body)
    equal = stream == "".join(text.split())
    out = dict(characters=len(stream), anchors=len(links), same_projection=equal,
               duplicate_ids=sum(len(v) > 1 for v in positions.values()))
    marks = [saved[k][n] for k in KINDS for n in ("start", "stop") if saved[k]["words"] is not None]
    offsets = position_map(text, marks)
    for k in KINDS:
        previous = saved[k]
        if previous["words"] is not None:
            fragment = text[previous["start"]:previous["stop"]]
            require(sha256(fragment.encode()).hexdigest() == previous["digest"], "Changed SEC section")
        out[k] = (check_one(stream, positions, links, saved["form"], k, previous, offsets) if equal else
                  dict(status="unmapped_projection"))
    return out


def totals(pairs, indexed, checked):
    docs = defaultdict(Counter)
    by_form = defaultdict(Counter)
    timing_screen = defaultdict(Counter)
    original, anchors, same, multiple = Counter(), 0, 0, 0
    for url, data in checked.items():
        rec = indexed[url]
        form = rec["form"]
        original[form] += 1
        anchors += int(bool(data["anchors"]))
        multiple += int(bool(data["duplicate_ids"]))
        same += int(data["same_projection"])
        for k in KINDS:
            docs[form + "_" + k][data[k]["status"]] += 1

    missing = Counter()
    _, events = read_tables()
    for event, m in zip(pairs, events, strict=True):
        require(event["index"] == int(m["index"]) and event["session"] == m["session"], "Different event")
        current = event["current"]
        if not current:
            missing["no_current"] += 1
            continue
        if len(event["candidates"]) != 1:
            missing["no_pair"] += 1
            continue
        form = current["form"]
        ids = [current["url"], event["candidates"][0]["url"]]
        require(all(indexed[u]["form"] == form for u in ids), "Mismatched periodic report")
        sole = all(indexed[u]["identity"] == "single" for u in ids)
        match = Counter(pair=1)
        for k in KINDS:
            ok = all(checked[u][k]["status"] == "both" for u in ids)
            long = all(indexed[u][k]["status"] == "long" for u in ids)
            match[k + "_linked"] = int(ok)
            match[k + "_long"] = int(long)
            match[k + "_long_linked"] = int(long and ok)
            match[k + "_long_linked_sole"] = int(long and ok and sole)
        match["both_long_linked"] = int(all(match[k + "_long_linked"] for k in KINDS))
        match["both_long_linked_sole"] = int(sole and match["both_long_linked"])
        by_form[form].update(match)
        when = timing(datetime.fromisoformat(current["accepted"]), date.fromisoformat(current["filed"]),
                      date.fromisoformat(event["session"]), datetime.fromisoformat(m["results_accepted_utc"]))[0]
        group = "original_clock" if when.endswith("_possible") else "late"
        timing_screen[group].update(match)
    require(sum(counts["pair"] for counts in by_form.values()) == 181 and timing_screen["original_clock"]["pair"] == 40
            and missing == {"no_current": 17, "no_pair": 2}, "Incomplete event population")
    return dict(events=len(pairs), documents=original, has_links=anchors, duplicate_id_files=multiple,
                same_characters=same, boundaries=docs, pairs=by_form, timing=timing_screen, missing=missing)



def discrepancies(text, saved, result):
    """Only disclose form, field and item-number differences, never the identity or filing content."""
    outcomes = []
    for k in KINDS:
        x = result[k]
        if x["status"] not in ("start_disagreement", "end_disagreement"):
            continue
        previous = saved[k]
        if x["status"] == "start_disagreement":
            start = previous["start"]
            distance = position_map(text, [start])[start] - x["targets"][0]
            label = "start_beyond_caption" if distance > 240 else "start_other"
        else:
            stop = previous["stop"]
            m = re.match(r"(?:part\s+i{1,2}[\s.:-]+)?item[\s.:]*(\d+\s?[abc]?)\b", text[stop:stop + 42], re.I)
            earlier = "".join(m[1].split()).lower() if m else "other"
            label = "end_" + earlier + "_to_" + x["end_item"]
        outcomes.append((saved["form"] + "_" + k, label, previous["status"] == "long"))
    return outcomes


def report(output=OUTPUT, *, save=False, progress=False):
    store = DataStore(output)
    pairs = frozen()
    index = json.loads((output / "section-index" / (SECTIONS + ".json")).read_bytes())
    require(pin(index) == SECTIONS, "Changed SEC section evidence")
    detail, refs = {}, {}
    alerts, impacted = defaultdict(Counter), 0
    for n, (url, row) in enumerate(documents(pairs).items(), 1):
        body, ref = receipt(output, store, row)
        refs[url] = ref
        data = projection(body, ref, output / PROJECTION)
        detail[url] = assess(body, data["text"], index[url])
        issues = discrepancies(data["text"], index[url], detail[url])
        impacted += int(bool(issues))
        for name, tag, long in issues:
            alerts[name][tag] += 1
            alerts[name]["long"] += int(long)
        if progress and n % 50 == 0:
            print(json.dumps(dict(verified=n)), flush=True)
    versions = manifest(refs)
    require(index.keys() == refs.keys() and versions == json.loads((output / "verified.json").read_bytes())
            and versions["receipts_sha256"] == RECEIPTS, "Changed SEC evidence")
    key = pin(detail)
    require(key == NAVIGATION, "Changed SEC navigation evidence")
    if save:
        path = output / "navigation" / (key + ".json")
        if not path.exists():
            write_json(path, detail)
        require(json.loads(path.read_bytes()) == detail, "Cannot verify navigation evidence")
    return dict(totals(pairs, index, detail), offset_check=dict(documents=impacted, by_item=alerts),
                navigation_sha256=key, sections_sha256=SECTIONS,
                receipts_sha256=RECEIPTS, historical_delivery_verified=False, strategy_input_approved=False,
                trials_run=0, orders_authorized=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save-index", action="store_true")
    print(json.dumps(report(save=cli.parse_args().save_index), sort_keys=True, allow_nan=False))
