"""Reconstruct every original incomplete dated role before testing a separately printed alternative."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_attachment_losses import LOCKS, PROOF_OF_LOSSES, position_failure
from scripts.report_sec_attachment_spacing import SPACING, read
from scripts.report_sec_exhibit_only import (
    EVENTS, FORMS, OUTPUT, PILOT, PROOF as SOURCE_PROOF, SOURCE, horizon, pin, redacted, require, select,
)
from scripts.report_sec_other_exhibits import body, files, href_names
from scripts.report_sec_primary_windows import locked
from scripts.sec_eps_caption import attempt, mentions


def term(original, rejected, spaced, before, after, corpus):
    require(original["current"] == spaced["current"] == "incomplete" and not original["paired"]
            and not spaced["paired"] and before == after
            and rejected == position_failure(before, original, corpus), "Different original absence")
    anchor, = [c for c in before if c["end"] == original["end"]]
    require(anchor["kind"] == rejected["current_kinds"] and anchor["end"] == max(c["end"] for c in before),
            "Different signed role or end")
    locations = mentions(corpus, anchor)
    body = corpus[anchor["version"]]
    result = attempt(body, anchor, before)
    where = {row["where"] for item in locations.values() for row in item["locations"]}
    which = {row["reason"] for item in locations.values() for row in item["locations"]}
    if result["rule"] != "none":
        scope = result["rule"]
    elif not any(item["literal"] for item in locations.values()):
        scope = "no_literal"
    elif which == {"shares"}:
        scope = "share_count"
    elif where == {"other_document"}:
        scope = "different_attachment"
    elif where == {"other_table"}:
        scope = "different_table"
    else:
        scope = "unresolved"
    return dict(end=original["end"], version=anchor["version"], table=anchor["table"],
                original=pin(original), earlier_cells=redacted(before), search=locations, basis=scope,
                retained=anchor["kind"], spacing=pin(spaced), strict=False, **result)


def review(i, event, previous_row, attribution, spacing):
    key = event["accession"]
    primary, names = files(PILOT, key)
    raw, _, receipt = body(PILOT, event, event["primary_document"], primary)
    when = datetime.fromisoformat(event["acceptance_at"])
    require(previous_row["i"] == i == attribution["index"] == spacing["index"]
            and previous_row["accession"] == key and event["cik"] == previous_row["cik"]
            and previous_row["primary"] == pin(receipt) and names.keys() <= href_names(raw)
            and previous_row["acceptance"] == when.isoformat()
            and pin(previous_row) == attribution["source"] == spacing["source"]
            and len(names) == len(set(names.values()))
            and set(names.values()) == previous_row["documents"].keys() == spacing["documents"].keys(),
            "Different event, time or attachment")
    before, after, bodies = [], [], {}
    for name, version in sorted(names.items()):
        raw, _, receipt = body(PILOT, event, name, version)
        old, extra, counts, notes = read(raw, version)
        require(previous_row["documents"][version] == dict(source=pin(receipt), linked=True, locations=pin(old),
                cells=len(old), tables=sum(counts.values()))
                and spacing["documents"][version] == dict(tables=notes, locations=pin(extra), cells=redacted(extra)),
                "Changed receipt or original signed cells")
        bodies[version] = raw
        before.extend(old)
        after.extend(extra)
    terms = {}
    day = when.astimezone(sessions.NEW_YORK).date()
    for form in FORMS:
        full = horizon(before, bodies, form, day)
        physical = horizon(after, bodies, form, day)
        require(full == previous_row["checks"][form] and physical == spacing["checks"][form],
                "Original date or decision changed")
        if full["current"] == "incomplete":
            groups = [[c for c in group if c["form"] == form] for group in (before, after)]
            terms[form] = term(full, attribution["by_form"][form], physical, *groups, bodies)
    require(terms, "Expected a missing concept")
    return dict(i=i, accession=key, cik=event["cik"], acceptance=when.isoformat(), primary=previous_row["primary"],
                source=pin(previous_row), earlier_result=attribution["status"], checks=terms)


def measure():
    original = locked(OUTPUT / "exhibit-only", SOURCE_PROOF)
    losses = locked(OUTPUT / "exhibit-attribution", PROOF_OF_LOSSES)
    spacing = locked(OUTPUT / "exhibit-spacing", SPACING)
    require(not any(v["periodic_inputs"] for v in (original, losses, spacing)) and len(original["events"]) == 200
            and sum(len(r["documents"]) for r in original["events"]) == 263, "Different exhibit universe")
    rows = []
    for i, (event, base, loss, adjusted) in enumerate(zip(
            select(SOURCE / EVENTS), original["events"], losses["records"], spacing["records"], strict=True)):
        require(i == base["i"] == loss["index"] == adjusted["index"] and event["accession"] == base["accession"]
                and pin(base) == loss["source"] == adjusted["source"], "Changed missing EPS population")
        if any(c["current"] == "incomplete" for c in base["checks"].values()):
            rows.append(review(i, event, base, loss, adjusted))
    items = [v for r in rows for v in r["checks"].values()]
    require(len(items) == 19 and len(rows) == 16 and all(not t["strict"] for t in items)
            and all(r["earlier_result"] == "unpaired" for r in rows), "Missed or overlapping incomplete durations")
    return dict(records=rows, sources=[SOURCE_PROOF, PROOF_OF_LOSSES, SPACING], **LOCKS)


def summarize(rows):
    checks = [(r["i"], name, t) for r in rows for name, t in r["checks"].items()]
    return dict(events=len(rows), terms=len(checks),
                original=Counter(f + "/" + t["retained"] for _, f, t in checks),
                basis=Counter(t["basis"] for _, _, t in checks),
                readers=Counter(t["current"] + "/" + t["earlier"] for _, _, t in checks),
                confirmed=sorted({i for i, _, t in checks if t["paired"]}),
                pairs=sum(t["paired"] for _, _, t in checks))


PROOF = "3309e761d5396b8e7542d28fb65230b7502caa92e6a59d9ba1e6089dcfe781a8"


def report(*, save=False):
    data = measure()
    require(pin(data) == PROOF, "Different incomplete EPS evidence")
    return dict(proof=preserve(OUTPUT, "exhibit-incomplete", data, save=save),
                **summarize(data["records"]), **LOCKS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
