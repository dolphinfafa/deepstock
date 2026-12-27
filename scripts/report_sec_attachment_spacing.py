"""Can empty non-displayed cells explain lost rows? Preserve every original position and test both independent readers."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json
import re

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events import sessions
from scripts import report_sec_exhibit_eps as first
from scripts.report_sec_attachment_losses import LOCKS, PROOF_OF_LOSSES, stage
from scripts.report_sec_exhibit_only import EVENTS, FORMS, OUTPUT, PILOT, PROOF, SOURCE, horizon, pin, redacted, require, select
from scripts.report_sec_exhibit_pairs import IndependentTable
from scripts.report_sec_other_exhibits import body, files, href_names

SPACING = "90422df4b19a6ba174b66f7540a38e5d1d4114bac6c50a878110acd7c418031d"
HIDDEN = re.compile(r"(?:^|;)\s*display\s*:\s*none\s*(?:!important\s*)?(?:;|$)", re.I)
ZERO = re.compile(r"(?:^|;)\s*font-size\s*:\s*0(?:px|pt)?\s*(?:;|$)", re.I)
ALLOWED = {"p", "span", "b", "i", "u", "font", "br", "div", "strong", "em", "sub", "sup"}


def control(node, removed, collapsed):
    """Require a physically present, genuinely empty, independently identified control."""
    if any(t.strip() for t in node.itertext()):
        return False
    for child in node.iter():
        if child is not node and child.tag not in ALLOWED:
            return False
        if child.get("hidden") is not None or any(n in child.attrib for n in ("value", "alt", "title", "aria-label")):
            return False
        style = child.get("style", "")
        if re.search(r"(?:content|background|url\s*\()", style, re.I):
            return False
    style = node.get("style", "")
    if removed:
        return node.tag == "td" and bool(HIDDEN.search(style))
    if collapsed:
        return bool(HIDDEN.search(node.getparent().get("style", "")))
    return first.shown(node) and any(x.tag == "p" and ZERO.search(x.get("style", "")) and not first.shown(x)
                                     for x in node.iterdescendants())


def confirm(raw, table, index, grid):
    reader = IndependentTable(index, empty_controls=True)
    reader.feed(raw)
    reader.close()
    if not reader.valid():
        return "structure", [], []
    physical = list(table.iter("tr"))
    if not len(physical) == len(grid) == len(reader.rows):
        return "height", [], []
    controls = []
    for n, (tr, row, independent) in enumerate(zip(physical, grid, reader.rows, strict=True)):
        nodes = [node for node in tr if node.tag in ("td", "th")]
        if not len(nodes) == len(row) == len(independent):
            return "width", [], []
        if (n in reader.collapsed_rows) != bool(HIDDEN.search(tr.get("style", ""))):
            return "hidden_row", [], []
        for i, (node, (a, b, text), (left, right, value)) in enumerate(zip(nodes, row, independent, strict=True)):
            if (a, b) != (left, right) or node.get("rowspan", "1") != "1":
                return "position", [], []
            removed = (n, i) in reader.removed
            collapsed = n in reader.collapsed_rows
            if text is not None:
                if text != value or removed or collapsed:
                    return "text", [], []
            elif value or not control(node, removed, collapsed):
                return "content", [], []
            else:
                controls.append([n, i, a, b])
    require(controls, "No unreadable locations")
    return "empty", reader.rows, controls


def rescan(raw, table, index):
    stop, original, stats = stage(table, index)
    if not stats.get("eps_rows"):
        return stop, original, original, None
    grid = first.grid(table)
    rejected = [i for i, row in enumerate(grid) if any(v is None for _, _, v in row) and first.concept(grid, i)]
    if not rejected:
        return stop, original, original, None
    status, viewed, controls = confirm(raw, table, index, grid)
    note = dict(status=status, rows=rejected, controls=controls, table=index, added=0, amounts=0)
    if status != "empty":
        return stop, original, original, note
    counts = Counter()
    found = first.table_candidates(viewed, index, counts)
    require([c for c in found if c["row"] not in rejected] == original and stats["eps_rows"] == counts["eps_rows"]
            and counts["eps_cells"] >= stats["eps_cells"], "Changed a prior reading or visible heading")
    note.update(added=len(found) - len(original), amounts=counts["eps_cells"] - stats["eps_cells"])
    return stop, original, found, note


def read(raw, version):
    from lxml import etree

    root = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(root is not None, "Missing exhibit tree")
    notes, prior, after, stages = [], [], [], Counter()
    for i, table in enumerate(root.iter("table")):
        step, original, revised, note = rescan(raw, table, i)
        stages[step] += 1
        prior.extend(original)
        after.extend(revised)
        if note:
            notes.append(note)
    require(prior == first.scan(raw)["cells"], "Lost a prior exhibit location")
    before = [dict(c, version=version) for c in prior]
    updated = [dict(c, version=version) for c in after]
    return before, updated, stages, notes


def replay(index, selected, original, baseline):
    acc = selected["accession"]
    primary, names = files(PILOT, acc)
    raw, _, header = body(PILOT, selected, selected["primary_document"], primary)
    accepted = datetime.fromisoformat(selected["acceptance_at"])
    require(original["i"] == baseline["index"] == index and baseline["source"] == pin(original)
            and original["accession"] == acc and original["cik"] == selected["cik"]
            and original["acceptance"] == accepted.isoformat() and original["primary"] == pin(header)
            and names.keys() <= href_names(raw) and len(set(names.values())) == len(names)
            and original["documents"].keys() == baseline["documents"].keys() == set(names.values()),
            "Changed 8-K event or associated documents")
    docs, corpus, before, after = {}, {}, [], []
    for name, version in sorted(names.items()):
        raw, _, receipt = body(PILOT, selected, name, version)
        prior, cells, stages, notes = read(raw, version)
        require(original["documents"][version] == dict(source=pin(receipt), linked=True, locations=pin(prior),
                cells=len(prior), tables=sum(stages.values())) and
                baseline["documents"][version] == dict(tables=stages, cells=len(prior)), "Changed exhibit")
        docs[version] = dict(tables=notes, locations=pin(cells), cells=redacted(cells))
        corpus[version] = raw
        before.extend(prior)
        after.extend(cells)
    checks, changes = {}, {}
    day = accepted.astimezone(sessions.NEW_YORK).date()
    for form in FORMS:
        old = horizon(before, corpus, form, day)
        require(pin(old) == pin(original["checks"][form]), "Incomplete baseline")
        new = horizon(after, corpus, form, day) if before != after else old
        checks[form] = new
        changes[form] = ("lost" if not new["paired"] else "kept" if pin([old["main"], old["prior"]]) ==
                         pin([new["main"], new["prior"]]) else "replaced") if old["paired"] else (
                         "gained" if new["paired"] else "neither")
    return dict(index=index, source=pin(original), baseline=baseline["last"], prior=baseline["status"],
                documents=docs, changes=changes, checks=checks, added=len(after) - len(before))


def describe(rows):
    group = [r for r in rows if r["baseline"] == "no_amount"]
    docs = [d for r in rows for d in r["documents"].values()]
    notes = [t for d in docs for t in d["tables"]]
    counts = Counter(v for r in rows for v in r["changes"].values())
    require(len(rows) == len({r["index"] for r in rows}) == 200 and len(docs) == 263 and len(group) == 42
            and sum(counts[k] for k in ("lost", "kept", "replaced")) == 57
            and sum(r["added"] for r in rows) == sum(t["added"] for t in notes), "Changed population")

    def effects(items):
        def level(row):
            parts = [t for d in row["documents"].values() for t in d["tables"]]
            return ("dated" if row["added"] else "amount" if any(t["amounts"] for t in parts) else
                    "empty" if any(t["controls"] for t in parts) else "rejected" if parts else "none")

        return Counter(level(r) for r in items)

    return dict(events=len(rows), files=len(docs), tables=Counter(t["status"] for t in notes),
                rows=sum(len(t["rows"]) for t in notes), controls=sum(len(t["controls"]) for t in notes),
                amounts=sum(t["amounts"] for t in notes), dated=sum(t["added"] for t in notes),
                diagnostic=effects(group), overall=effects(rows), pairs=counts,
                transitions=Counter(r["prior"] + "/" + ("verified" if any(x["paired"] for x in r["checks"].values())
                                    else "unpaired" if any(x["cells"] for x in r["checks"].values()) else "no_cells")
                                    for r in rows))


def report(output=OUTPUT, *, save=False, progress=False):
    original = json.loads((output / "exhibit-only" / (PROOF + ".json")).read_bytes())
    baseline = json.loads((output / "exhibit-attribution" / (PROOF_OF_LOSSES + ".json")).read_bytes())
    require(pin(original) == PROOF and pin(baseline) == PROOF_OF_LOSSES, "Changed source register")
    rows = []
    for i, triple in enumerate(zip(select(SOURCE / EVENTS), original["events"], baseline["records"], strict=True)):
        rows.append(replay(i, *triple))
        if progress and (i + 1) % 50 == 0:
            print(json.dumps(dict(events=i + 1)), flush=True)
    packet = dict(records=rows, source=PROOF, attribution=PROOF_OF_LOSSES, **LOCKS)
    key = pin(packet)
    counts = describe(rows)
    require(key == SPACING, "Changed original or supplementary locations")
    if save:
        path = output / "exhibit-spacing" / (key + ".json")
        if not path.is_file():
            write_json(path, packet)
        require(pin(json.loads(path.read_bytes())) == key, "Changed spacing diagnosis")
    return dict(proof=key, **counts, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
