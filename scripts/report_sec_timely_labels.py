"""Measure literal basic and diluted labels in retained result exhibits without changing a signed position."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import re

from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_attachment_losses import (
    EVENTS, LOCKS, OUTPUT, PILOT, PROOF, PROOF_OF_LOSSES, SOURCE, body, files, first, href_names, pin, require, select,
)
from scripts.report_sec_exhibit_pairs import IndependentTable
from scripts.report_sec_joint_gaps import PROOF as HISTORIES
from scripts.report_sec_primary_windows import locked
from scripts.report_sec_source_pilot import SAMPLE


IDS = (8, 11, 54, 63, 88, 93, 95, 111, 116, 121, 138, 145, 152, 158, 165, 175)
KINDS = ("basic", "diluted")
TOKENS = re.compile(r"\b(basic|diluted)\b", re.I)
NUMERIC = re.compile(r"(?<![\d.,])(?:\d{0,3}\.\d{1,4})(?![\d%])")
SHARES = re.compile(r"\b(?:weighted|outstanding|average|shares used|denominator)\b", re.I)
LIMIT = re.compile(r"\b(?:non[- ]?gaap|adjusted|continuing|discontinued|dividend|outlook|industry|guidance)\b", re.I)


def tags(text):
    return sorted({m.lower() for m in TOKENS.findall(text)})


def summarize(grid):
    text = [first.normalize(" ".join(label or "" for _, _, label in row)) for row in grid]
    result = []
    for i, line in enumerate(text):
        kinds = tags(line)
        if not kinds:
            continue
        left = " ".join(text[max(0, i-2):i]) if len(line) < 85 else ""
        next_row = text[i+1] if i + 1 < len(text) and not tags(text[i+1]) else ""
        signal = " ".join([left, line, next_row])
        share = bool(SHARES.search(line))
        paired = bool(first.UNIT.search(signal) and first.PROFIT.search(signal))
        near = bool(NUMERIC.search(line) or NUMERIC.search(next_row))
        result.append(dict(row=i, kinds=kinds, shares=share, restricted=bool(LIMIT.search(line)),
                           near=near, earnings=paired, hint=paired and near and not share, line=pin(line)))
    return result


def projection(grid):
    return [[[x, y, first.normalize(s)] for x, y, s in row if s] for row in grid]


def independent(raw, index, grid):
    second = IndependentTable(index, empty_controls=True)
    second.feed(raw)
    second.close()
    if not second.valid():
        return dict(verified=False, flags=sorted(second.invalid) or ["unclosed"])
    left, right = projection(grid), projection(second.rows)
    return dict(verified=left == right, flags=[] if left == right else ["different_positions"],
                rows=pin(right), hidden_controls=len(second.removed), collapsed=len(second.collapsed_rows))


def describe(raw, check):
    from lxml import etree

    tree = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(tree is not None, "Unreadable exhibit")
    fragments = []
    for leaf in tree.iter():
        if not isinstance(leaf.tag, str):
            continue
        if leaf.text and first.shown(leaf):
            fragments.append(leaf.text)
        if leaf.tail and leaf.getparent() is not None and first.shown(leaf.getparent()):
            fragments.append(leaf.tail)
    visible = tags(first.normalize(" ".join(fragments)))
    observed = {}
    total = 0
    for i, table in enumerate(tree.iter("table")):
        total += 1
        if not TOKENS.search(first.normalize(" ".join(table.itertext()))):
            continue
        grid = first.grid(table)
        rows = summarize(grid)
        record = dict(rows=rows, present=bool(grid), layout=pin(projection(grid)))
        if check and any("basic" in r["kinds"] for r in rows):
            record["second"] = independent(raw, i, grid)
        observed[str(i)] = record
    return dict(visible=visible, count=total, candidates=observed, compressed=tags(first.normalize("".join(fragments))))


def profile(records):
    tables = [t for doc in records.values() for t in doc["candidates"].values()]
    visible = sorted(set(k for doc in records.values() for k in doc["visible"]))
    concepts = sorted(set(k for t in tables for r in t["rows"] for k in r["kinds"]))
    joint = [t for t in tables if {k for r in t["rows"] for k in r["kinds"]} == set(KINDS)]
    possible = [t for t in joint if {k for r in t["rows"] if r["hint"] for k in r["kinds"]} == set(KINDS)]
    separate = [t for t in possible if {r["kinds"][0] for r in t["rows"] if r["hint"] and len(r["kinds"]) == 1}
                == set(KINDS)]
    return dict(visible="+".join(visible) or "none", concepts="+".join(concepts) or "none",
                shared=len(joint), possible=len(possible), separate=len(separate),
                verified=sum(t.get("second", {}).get("verified", False) for t in separate))


def event(i, chosen, original, why, loss):
    acc = chosen["accession"]
    primary, names = files(PILOT, acc)
    data, _, meta = body(PILOT, chosen, chosen["primary_document"], primary)
    links = href_names(data)
    require(i == original["i"] == loss["index"] and acc == original["accession"] == why["accession"]
            and int(chosen["cik"]) == int(why["cik"]) == int(original["cik"])
            and original["primary"] == pin(meta) and original["documents"].keys() == set(names.values())
            and len(names) == len(set(names.values())) and names.keys() <= links
            and pin(original) == loss["source"] and (i in IDS) == (why["reason"] == "original_absent"),
            "Lost or changed development event")
    docs = {}
    for name, receipt in sorted(names.items()):
        raw, _, doc = body(PILOT, chosen, name, receipt)
        original_doc = original["documents"][receipt]
        record = describe(raw, i in IDS)
        require(pin(doc) == original_doc["source"] and original_doc["linked"]
                and record["count"] == original_doc["tables"], "Changed attachment")
        docs[receipt] = record
    return dict(index=i, accession=acc, exhibits=docs, counts=profile(docs), previous=why["reason"],
                form=why["form"], original=pin(original), loss=loss["last"])


def counts(records):
    return dict(events=len(records), files=sum(len(r["exhibits"]) for r in records),
                tables=sum(v["count"] for r in records for v in r["exhibits"].values()),
                empty=sum(not r["exhibits"] for r in records),
                visible=Counter(r["counts"]["visible"] for r in records),
                concepts=Counter(r["counts"]["concepts"] for r in records),
                shared=sum(bool(r["counts"]["shared"]) for r in records),
                possible=sum(bool(r["counts"]["possible"]) for r in records),
                separate=sum(bool(r["counts"]["separate"]) for r in records))


def report(output=OUTPUT, *, save=False, progress=False):
    original = locked(output / "exhibit-only", PROOF)
    reason = locked(output / "joint-gaps", HISTORIES)
    loss = locked(output / "exhibit-attribution", PROOF_OF_LOSSES)
    require(not original["periodic_inputs"] and original["original"] == SAMPLE and not loss["outcomes_examined"]
            and not loss["periodic_inputs"] and not reason["outcomes_examined"], "Unsupported inputs")
    records = []
    for i, group in enumerate(zip(select(SOURCE / EVENTS), original["events"], reason["records"], loss["records"],
                                  strict=True)):
        records.append(event(i, *group))
        if progress and (i + 1) % 20 == 0:
            print("checked", i + 1, flush=True)
    require(len(records) == len({r["accession"] for r in records}) == 200
            and sum(len(r["exhibits"]) for r in records) == 263 and sum(not r["exhibits"] for r in records) == 2,
            "Changed sample")
    focus = [records[i] for i in IDS]
    result = dict(records=records, exhibits=PROOF, attribution=PROOF_OF_LOSSES, calendar=HISTORIES,
                  signed_cells_added=0, **LOCKS)
    proof = preserve(output, "timely-labels", result, save=save)
    return dict(proof=proof, all=counts(records), focus=counts(focus),
                aligned=[r["index"] for r in focus if r["counts"]["verified"]],
                both=[r["index"] for r in focus if r["counts"]["shared"]],
                separate=[r["index"] for r in focus if r["counts"]["separate"]], signed_cells_added=0, **LOCKS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
