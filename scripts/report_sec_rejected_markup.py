"""Preserve the 19 original independent reader failures. Check only the two registered empty-row or span issues."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
import json

from deepstock.strategies.us.sec_events import sessions
from scripts import sec_additional_tables as tables
from scripts.capture_sec_spacing_supplement import preserve
from scripts.report_sec_attachment_losses import LOCKS, PROOF_OF_LOSSES, position_failure
from scripts.report_sec_attachment_spacing import SPACING, read
from scripts.report_sec_exhibit_only import (
    EVENTS, FORMS, OUTPUT, PILOT, PROOF as SOURCE_PROOF, SOURCE, horizon, pin, positions, previous,
    redacted, require, select, verify,
)
from scripts.report_sec_other_exhibits import body, files, href_names
from scripts.report_sec_primary_windows import locked


def locate(cells, end):
    kind, main = positions(cells, end)
    require(kind == "located" and max(c["end"] for c in cells) == end, "Different latest quarterly or annual cells")
    reason, old = previous(cells, end, main)
    return main, reason, old


def term(original, rejected, spaced, before, after, corpus):
    require(original["current"] == "reader" and not original["paired"]
            and rejected == position_failure(before, original, corpus), "Different original rejection")
    end = original["end"]
    main, why, old = locate(before, end)
    file = main[0]["version"]
    index = main[0]["table"]
    raw = corpus[file]
    require(redacted(main) == original["main"] and original["current_check"] == verify(raw, main)
            and not spaced["paired"], "Unverified primary location or spacing diagnostic")
    first, second = original["current_check"]
    unchanged = before == after
    if not unchanged:
        latest = max(v["end"] for v in after)
        _, other = positions(after, latest)
        unchanged = latest == end and main == other and previous(after, end, main) == (why, old)
    inspection = dict(end=end, version=file, table=index, current_check=[first, second], prior_eligible=why,
                      prior_original=verify(raw, old) if old else [], main=redacted(main), prior=redacted(old),
                      original=pin(original), failures=rejected["readers"], spacing=pin(spaced),
                      positions_unchanged=unchanged, strict=False)
    if second != "markup":
        return dict(inspection, result="control", current=second, earlier="withheld", paired=False)
    require(first == "markup", "Different reader veto")
    narrative = tables.inspect(raw, index)
    evidence = narrative[-1]
    reserved = {(n, i) for n, i, _, _ in evidence["controls"]} | {(n, i) for n, i, _ in evidence["spans"]}
    require(not any((x["row"], x["cell"]) in reserved for x in main + old), "EPS on a control or span")
    current = tables.read(narrative, main)
    earlier = tables.read(narrative, old) if old else why
    both = current == earlier == "verified"
    result = ("spacing_conflict" if not unchanged else "confirmed" if both else
              "current_" + current if current != "verified" else "prior_" + earlier)
    return dict(inspection, evidence=narrative[-1], result=result, current=current, earlier=earlier,
                paired=result == "confirmed")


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
        if full["current"] == "reader":
            groups = [[c for c in group if c["form"] == form] for group in (before, after)]
            terms[form] = term(full, attribution["by_form"][form], physical, *groups, bodies)
    require(terms, "Expected a reader veto")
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
                and pin(base) == loss["source"] == adjusted["source"], "Changed rejection population")
        if any(c["current"] == "reader" for c in base["checks"].values()):
            rows.append(review(i, event, base, loss, adjusted))
    items = [v for r in rows for v in r["checks"].values()]
    require(len(items) == 19 and sum(v["result"] == "control" for v in items) == 8
            and sum(v["paired"] for r in rows for v in r["checks"].values() if r["earlier_result"] == "verified") == 0,
            "Different reader subset or unintended overlap")
    return dict(records=rows, sources=[SOURCE_PROOF, PROOF_OF_LOSSES, SPACING], **LOCKS)


def summarize(rows):
    terms = [(r["i"], k, v) for r in rows for k, v in r["checks"].items()]
    confirmed = sorted({i for i, _, v in terms if v["paired"]})
    return dict(events=len(rows), terms=len(terms), layout=Counter(
                    v.get("evidence", {}).get("layout", "control") for _, _, v in terms),
                original=Counter(v["current_check"][1] for _, _, v in terms),
                outcomes=Counter(k + "/" + v["result"] for _, k, v in terms),
                prior=Counter(v["earlier"] for _, _, v in terms), unchanged=sum(v["positions_unchanged"]
                        for _, _, v in terms), confirmed=confirmed, pairs=sum(v["paired"] for _, _, v in terms))


PROOF = "2b3d6d57ee63ef45e0a4d254ba39a68a4318ede09082b5c36184dd37987f38ec"


def report(*, save=False):
    data = measure()
    require(pin(data) == PROOF, "Changed markup or signed evidence")
    return dict(proof=preserve(OUTPUT, "markup-review", data, save=save),
                **summarize(data["records"]), **LOCKS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(parser.parse_args())), sort_keys=True))
