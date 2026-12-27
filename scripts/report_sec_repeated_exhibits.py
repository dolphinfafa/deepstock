"""Measure repeated exhibit locations without changing a decision or dispensing with a failed check."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal
import json

from deepstock.data.store import write_json
from deepstock.strategies.us.sec_events import sessions
from scripts.capture_sec_periodic_pairs import OUTPUT, SOURCE, pin
from scripts.report_sec_exhibit_eps import PILOT, scan
from scripts.report_sec_exhibit_only import FORMS, KINDS, PROOF, horizon, redacted, token, verify
from scripts.report_sec_other_exhibits import body, files, href_names
from scripts.report_sec_source_pilot import EVENTS, require, select

REPEATS = "98e86490c04d61d90af5c69144fe9d9a02c9b297e5666f919ea7bd1188740b33"


def partition(cells):
    """Account for every basic and diluted location before taking any signed comparison."""
    groups = defaultdict(lambda: defaultdict(list))
    for c in cells:
        left, right = c["column"]
        require(c["kind"] in KINDS and 0 <= left < right, "Unexpected EPS coordinates")
        groups[c["version"], c["table"], left, right][c["kind"]].append(c)
    pairs = {}
    for (version, table, a, b), items in sorted(groups.items()):
        if any(len(rows) > 1 for rows in items.values()):
            return "within_column", {}
        if set(items) != set(KINDS):
            return "unpaired_location", {}
        pair = [items[k][0] for k in KINDS]
        if pair[0]["row"] == pair[1]["row"]:
            return "same_row", {}
        identity = tuple((v["row"], v["start"], v["label_sha"]) for v in pair)
        key = version, table, identity
        if key in pairs:
            return "ambiguous_columns", {}
        pairs[key] = pair
    return "located", pairs


def description(cells):
    kinds = {k: [c for c in cells if c["kind"] == k] for k in KINDS}
    locations = {k: len(v) for k, v in kinds.items()}
    repeats = any(n > 1 for n in locations.values())
    conflict = any(len({token(c["signed"]) for c in v}) > 1 for v in kinds.values())
    precision = any(len({Decimal(c["signed"]).as_tuple() for c in v}) > 1 for v in kinds.values())
    return dict(counts=locations, repeat=repeats, conflict=conflict, precision=precision,
                documents=len({r["version"] for r in cells}),
                tables=len({(r["version"], r["table"]) for r in cells}))


def inspect(cells, bodies, original):
    out = dict(current=original["current"], previous=original["earlier"], issues=[], accepted=False, checks=[])
    if not cells:
        return dict(out, status="absent")
    latest = max(c["end"] for c in cells)
    current = [c for c in cells if c["end"] == latest]
    out.update(main=description(current), latest=latest)
    if original["current"] == "future_or_equal":
        return dict(out, status="future_or_equal")
    days = {c["end"] for c in cells if 350 <= (date.fromisoformat(latest) - date.fromisoformat(c["end"])).days <= 380}
    if len(days) != 1:
        return dict(out, status="no_date" if not days else "multiple_dates")
    earlier, = days
    previous = [c for c in cells if c["end"] == earlier]
    out.update(prior=description(previous), earlier=earlier)
    for when in ("main", "prior"):
        data = out[when]
        if data["conflict"]:
            out["issues"].append(when + "_conflict")
        elif data["precision"]:
            out["issues"].append(when + "_different_precision")
    one, main = partition(current)
    two, prior = partition(previous)
    out.update(separation=[one, two])
    if out["issues"]:
        return dict(out, status=out["issues"][0])
    if one != "located" or two != "located":
        return dict(out, status=("main_" + one) if one != "located" else ("prior_" + two))
    if main.keys() != prior.keys():
        return dict(out, status="different_locations")
    rules = {0, 1}
    for key, pair in sorted(main.items()):
        a, b = pair[0]["column"]
        c, d = prior[key][0]["column"]
        if b > c and d > a:
            return dict(out, status="overlap")
        raw = bodies[key[0]]
        result = [verify(raw, values) for values in (pair, prior[key])]
        rules &= {j for j in (0, 1) if all(row[j] == "verified" for row in result)}
        out["checks"].append(dict(main=redacted(pair), prior=redacted(prior[key]), verdicts=result))
    require(2 * len(main) == len(current) == len(previous), "Unaccounted location")
    if not rules:
        return dict(out, status="reader")
    return dict(out, accepted=True, strict=0 in rules, status="multiple" if len(main) > 1 else "single")


def event_check(event, frozen):
    acc = event["accession"]
    accepted = datetime.fromisoformat(event["acceptance_at"])
    day = accepted.astimezone(sessions.NEW_YORK).date()
    require((acc, event["cik"], accepted) ==
            (frozen["accession"], frozen["cik"], datetime.fromisoformat(frozen["acceptance"])),
            "Different event identity or date")
    primary, names = files(PILOT, acc)
    raw, _, header = body(PILOT, event, event["primary_document"], primary)
    links = href_names(raw)
    require(frozen["primary"] == pin(header) and len(names) == len(frozen["documents"])
            and set(names.values()) == frozen["documents"].keys(), "Changed SEC primary or attachment inventory")
    bodies, cells = {}, []
    for name, version in sorted(names.items()):
        require(version not in bodies and name in links, "Repeated or unlinked document")
        html, _, receipt = body(PILOT, event, name, version)
        found = scan(html)
        group = [dict(cell, version=version) for cell in found["cells"]]
        require(frozen["documents"][version] == dict(source=pin(receipt), linked=True, locations=pin(group),
                cells=len(group), tables=found["counts"].get("tables", 0)), "Changed cell inventory")
        bodies[version] = html
        cells.extend(group)
    checks = {}
    for form in FORMS:
        first = horizon(cells, bodies, form, day)
        require(first == frozen["checks"][form], "Original acceptance status changed")
        view = inspect([c for c in cells if c["form"] == form], bodies, first)
        if first["paired"]:
            require(view["accepted"] and view["status"] == "single" and view["strict"] == first["strict"]
                    and view["checks"][0]["main"] == first["main"] and view["checks"][0]["prior"] == first["prior"],
                    "Different original two-period reading")
        elif view["accepted"]:
            require(view["status"] == "multiple" and first["current"] == "repeated",
                    "Unrelated change in acceptance")
        checks[form] = dict(view, first_readers=first["current_check"], earlier_readers=first["prior_check"])
    return dict(i=frozen["i"], forms=checks)


def measure(output, *, progress=False):
    original = json.loads((output / "exhibit-only" / (PROOF + ".json")).read_bytes())
    require(pin(original) == PROOF and not original["periodic_inputs"], "Missing attachment-only evidence")
    results = []
    for i, (event, frozen) in enumerate(zip(select(SOURCE / EVENTS), original["events"], strict=True)):
        require(frozen["i"] == i, "Different original order")
        results.append(event_check(event, frozen))
        if progress and (i + 1) % 50 == 0:
            print(json.dumps(dict(checked=i + 1)), flush=True)
    require(len(results) == 200 and sum(len(e["documents"]) for e in original["events"]) == 263,
            "Wrong development population")
    return dict(events=results, original=PROOF, strategy_input_approved=False, historical_delivery_verified=False,
                trials_run=0, holdout_locked=True, selection_changes=0, periodic_inputs=False)


def summarize(packet):
    groups = {}
    for form in FORMS:
        rows = [r["forms"][form] for r in packet["events"]]
        rejected = [r for r in rows if r["current"] == "reader"]
        duplicated = [r for r in rows if r["current"] == "repeated"]
        failures = Counter("|".join(v["first_readers"]) for v in rejected)
        groups[form] = dict(total=Counter(r["status"] for r in rows),
                            duplicates=Counter(r["status"] for r in duplicated),
                            across_documents=sum(r["main"]["documents"] > 1 for r in duplicated),
                            across_tables=sum(r["main"]["tables"] > 1 for r in duplicated),
                            precision_conflicts=sum(r["main"]["precision"] for r in duplicated),
                            original_rejected=len(rejected), reader_failures=failures)
    mask = Counter()
    for entry in packet["events"]:
        states = {v["status"] for v in entry["forms"].values()}
        mask["both" if {"single", "multiple"} <= states else "retained" if "single" in states
             else "repeated_only" if "multiple" in states else "none"] += 1
    require(mask["retained"] + mask["both"] == 44 and groups["10-Q"]["total"]["single"] == 43
            and groups["10-K"]["total"]["single"] == 14, "Did not reproduce the original pairs")
    return dict(proof=pin(packet), counts=groups, events=mask, historical_delivery_verified=False, trials_run=0,
                holdout_locked=True, strategy_input_approved=False, selection_changes=0)


def report(output=OUTPUT, *, save=False, progress=False):
    packet = measure(output, progress=progress)
    result = summarize(packet)
    require(result["proof"] == REPEATS, "Changed repeated EPS evidence")
    if save:
        path = output / "exhibit-repeats" / (result["proof"] + ".json")
        if not path.exists():
            write_json(path, packet)
        require(json.loads(path.read_bytes()) == packet, "Different private repeat review")
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
