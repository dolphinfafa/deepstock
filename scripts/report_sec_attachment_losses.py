"""Locate attrition in the 200 original 8-K exhibit checks. No changes to extracted amounts or event times."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events import sessions
from scripts import report_sec_exhibit_eps as first
from scripts.report_sec_exhibit_only import EVENTS, FORMS, OUTPUT, PILOT, PROOF, SOURCE, horizon, pin, require, select
from scripts.report_sec_exhibit_pairs import IndependentTable
from scripts.report_sec_other_exhibits import body, files, href_names

PROOF_OF_LOSSES = "385c85dfeb5c1ba582f0a06496b2cf120348fe8aa7e3ad7b7a2714311318310f"
STEPS = ("no_file", "no_table", "no_concept", "no_grid", "no_currency_or_label", "excluded",
         "no_row", "no_amount", "no_date", "dated")
LOCKS = dict(periodic_inputs=False, historical_delivery_verified=False, strategy_input_approved=False,
             holdout_locked=True, outcomes_examined=False, trials_run=0)


def stage(table, ordinal):
    if not any(first.CONCEPT.search(t) for t in table.itertext()):
        return "no_concept", [], {}
    grid = first.grid(table)
    if not grid:
        return "no_grid", [], {}
    stats = Counter()
    cells = first.table_candidates(grid, ordinal, stats)
    step = ("no_currency_or_label" if not stats["money_and_concept"] else "excluded" if stats["excluded_table"]
            else "no_row" if not stats["eps_rows"] else "no_amount" if not stats["eps_cells"]
            else "no_date" if not stats["dated"] else "dated")
    require(len(cells) == stats["dated"], "Lost a dated EPS location")
    return step, cells, stats


def inspect(raw):
    from lxml import etree

    tables = etree.HTML(raw.encode("utf-8"), parser=etree.HTMLParser(encoding="utf-8", no_network=True))
    require(tables is not None, "Missing original table tree")
    stops, counts, rows = Counter(), Counter(), []
    for i, element in enumerate(tables.iter("table")):
        stop, found, stats = stage(element, i)
        stops[stop] += 1
        counts["tables"] += 1
        if stop not in ("no_concept", "no_grid"):
            counts["readable"] += 1
        counts.update(stats)
        rows.extend(found)
    original = first.scan(raw)
    require(original == {"counts": dict(counts), "cells": rows} and sum(stops.values()) == counts["tables"],
            "Reader and table attribution diverged")
    return rows, stops


def position_failure(cells, outcome, bodies):
    label = outcome["current"]
    facts = dict(current=label, prior=outcome["earlier"], paired=outcome["paired"], strict=outcome["strict"])
    if not cells:
        require(label == "absent", "Unrecorded dated location")
        return facts
    current = [v for v in cells if v["end"] == outcome["end"]]
    kind = Counter(v["kind"] for v in current)
    facts["current_kinds"] = "+".join(sorted(kind))
    facts["unique"] = sorted(k for k in kind if kind[k] == 1)
    if label == "reader":
        require(len(outcome["main"]) == 2, "Incomplete reader failure")
        record = outcome["main"][0]
        raw = bodies[record["version"]]
        failures = []
        for mode, item in zip((False, True), outcome["current_check"], strict=True):
            reason = []
            if item == "markup":
                reader = IndependentTable(record["table"], empty_controls=mode)
                reader.feed(raw)
                reader.close()
                require(not reader.valid(), "Unreproduced markup failure")
                reason = sorted(reader.invalid) or ["incomplete_structure"]
            failures.append(dict(code=item, structure=reason))
        facts["readers"] = failures
    return facts


def event(index, selected, frozen):
    acc = selected["accession"]
    primary, names = files(PILOT, acc)
    text, _, meta = body(PILOT, selected, selected["primary_document"], primary)
    links = href_names(text)
    require(frozen["i"] == index and acc == frozen["accession"] and selected["cik"] == frozen["cik"]
            and pin(meta) == frozen["primary"] and set(names.values()) == frozen["documents"].keys()
            and len(names) == len(set(names.values())) and names.keys() <= links, "Different original attachment set")
    corpus, seen, all_cells, stops = {}, {}, [], Counter()
    for name, version in sorted(names.items()):
        raw, _, receipt = body(PILOT, selected, name, version)
        cells, stages = inspect(raw)
        additions = [dict(v, version=version) for v in cells]
        require(frozen["documents"][version] == dict(source=pin(receipt), linked=True, locations=pin(additions),
                cells=len(additions), tables=sum(stages.values())), "Changed receipt, position or table count")
        corpus[version] = raw
        seen[version] = dict(tables=stages, cells=len(additions))
        all_cells.extend(additions)
        stops.update(stages)
    ends = {}
    accepted = datetime.fromisoformat(selected["acceptance_at"])
    require(accepted.isoformat() == frozen["acceptance"], "Different filing time")
    local = accepted.astimezone(sessions.NEW_YORK).date()
    for form in FORMS:
        observed = horizon(all_cells, corpus, form, local)
        require(pin(observed) == pin(frozen["checks"][form]), "Different dates, decisions or signed cells")
        ends[form] = position_failure([v for v in all_cells if v["form"] == form], observed, corpus)
    reached = max(stops, key=STEPS.index, default="no_table" if seen else "no_file")
    require((reached == "dated") == bool(all_cells), "Inconsistent coverage")
    group = "verified" if any(v["paired"] for v in ends.values()) else "unpaired" if all_cells else "no_cells"
    return dict(index=index, source=pin(frozen), documents=seen, last=reached, status=group, by_form=ends)


def summarize(rows):
    groups = Counter(r["status"] for r in rows)
    tables = Counter()
    for r in rows:
        for doc in r["documents"].values():
            tables.update(doc["tables"])
    all_pairs = [q for r in rows for q in r["by_form"].values() if q["paired"]]
    losses = [r for r in rows if r["status"] == "unpaired"]
    joint = Counter("+".join(v["current"] for v in r["by_form"].values()) for r in losses)
    late = [v for r in losses for v in r["by_form"].values() if "readers" in v]
    details = {}
    for form in FORMS:
        observations = [r["by_form"][form] for r in losses]
        details[form] = dict(stopped=Counter(v["current"] for v in observations),
                             single=Counter("+".join(v["unique"]) or "none" for v in observations if "unique" in v))
    require(len(rows) == len({r["index"] for r in rows}) == 200 and groups ==
            {"no_cells": 109, "unpaired": 47, "verified": 44} and len(all_pairs) == 57
            and sum(r["strict"] for r in all_pairs) == 28
            and len({k for r in rows for k in r["documents"]}) == 263, "Changed historical population")
    return dict(status=groups, tables=tables, first=Counter(r["last"] for r in rows), pairs=len(all_pairs),
                files=sum(len(r["documents"]) for r in rows), current=joint, forms=details,
                reader=Counter("+".join(v["code"] for v in u["readers"]) for u in late),
                markup=[Counter("+".join(u["readers"][i]["structure"]) for u in late
                                if u["readers"][i]["structure"]) for i in range(2)])


def report(output=OUTPUT, *, save=False, progress=False):
    original = json.loads((output / "exhibit-only" / (PROOF + ".json")).read_bytes())
    require(pin(original) == PROOF, "Different 8-K register")
    rows = []
    for i, (selected, frozen) in enumerate(zip(select(SOURCE / EVENTS), original["events"], strict=True)):
        rows.append(event(i, selected, frozen))
        if progress and (i + 1) % 50 == 0:
            print(json.dumps(dict(events=i + 1)), flush=True)
    counts = summarize(rows)
    packet = dict(records=rows, source=PROOF, **LOCKS)
    key = pin(packet)
    require(key == PROOF_OF_LOSSES, "Different table-level attribution")
    if save:
        path = output / "exhibit-attribution" / (key + ".json")
        if not path.is_file():
            write_json(path, packet)
        require(json.loads(path.read_bytes()) == packet, "Changed attribution evidence")
    return dict(proof=key, **counts, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
