"""Freeze only public evidence before comparing dated shares with the licensed archive."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_paired_action_tables import RESULT, review
from scripts.cn_paired_distributions import BUCKET, OBSERVED, reference
from scripts.cn_paired_share_inventory import PUBLIC
from scripts.cn_paired_table_readings import (
    CONFIRMED, DEFAULT, EVIDENCE, HOST, LOCATION, PUBLICATIONS, ROOT, SAFETY, assignments, load, persist,
    pin, require, stores, view,
)

OUT = "9faaf7987894d1037af4f7ddd86907dd0d45f44b656c8a49e15ee4c9cdbd5342"
CATEGORIES = ("issued", "limited", "open")
SEQUENCE = (("1208246295", "1207969625"), ("1208326809", "1207991735"),
            ("1207991735", "1207995730"), ("1207991735", "1208538971"),
            ("1208194761", "1208194767"), ("1208194767", "1208435877"),
            ("1208435877", "1208473323"))


def imprint(code, day, number, side, field, value):
    require(code.isascii() and code.isdigit() and len(code) == 6 and day.isdigit() and len(day) == 8
            and number.isdigit() and side in ("before", "after") and field in CATEGORIES
            and type(value) is int and value >= 0, "Invalid share identity")
    key = [PUBLICATIONS, code, day, number, side, field]
    return [pin([*key, "exact", value]), pin([*key, BUCKET, value//BUCKET])]


def compare(left, right):
    require(all(type(obj[k]) is int for obj in (left, right) for k in CATEGORIES), "Missing public count")
    return [k for k in CATEGORIES if left[k] == right[k]]


def comparisons(ends, moves, earlier):
    links = {}
    for a, b in SEQUENCE:
        links[a + "/" + b] = compare(ends[a][1], ends[b][1 if b == "1207991735" else 0])
    plan = {k: v[0] for k, v in moves["1207995730"].items()}
    reported = {k: v[0] for k, v in moves["1208538971"].items()}
    matched = compare(plan, reported)
    before = earlier["claims"]["601127"]["before_plan"]
    distribution = {}
    for n in ("1208326809", "1207991735", "1207995730", "1208538971"):
        distribution[n] = [reference("601127", "20201023", "before_plan", d["issued"]) == before for d in ends[n]]
    return dict(sequence=links, cancellation=matched, earlier_plan=distribution)


def register(code, cut, number, date, kind, dates, quantities):
    require(date < cut and len(quantities) == 2, "No earlier disclosure")
    if dates:
        require(len(dates) == 2 and dates[0] < dates[1] < date, "Unverified retrospective window")
    claims = {}
    for side, end in zip(("before", "after"), quantities, strict=True):
        require(end["issued"] == end["limited"] + end["open"] and end["issued"] > 0, "Unbalanced original counts")
        claims[side] = {k: imprint(code, cut, number, side, k, end[k]) for k in CATEGORIES}
    return dict(publication=date, kind=kind, dates=dates, claims=claims)


def build(base):
    dates = load(base / ROOT / "queries", PUBLIC)["days"]
    windows = {c: (a, b) for c, a, b in dates}
    require(len(windows) == len(dates) == 56, "Wrong source windows")
    assigned = {code: dict(end=cut, publications={}, unresolved=[]) for code, (a, cut) in windows.items()}
    ledgers = assignments(base, HOST)
    locs = load(base / ROOT / "locations", LOCATION[HOST])["records"]
    docs = load(base / ROOT / "titles", PUBLICATIONS)["documents"]
    rules = load(base / ROOT / "borders", EVIDENCE)["records"]
    prior = load(base / ROOT / "endpoints", CONFIRMED)["records"]
    allocation = load(base / ROOT / "distribution", OBSERVED)
    actions, values = review(base)
    require(pin(actions) == RESULT, "Unverified public action readings")
    roots, ends, changes, attempts = stores(base), {}, {}, {}
    movement = [p for p, loc in sorted(locs.items()) if loc["events"]["movement"]]
    for p in movement:
        doc = docs[p]
        code, number, day = doc["code"], Path(p).stem, doc["day"]
        first, cut = windows[code]
        require(first <= day <= cut and number not in attempts, "Out-of-scope public action")
        row = assigned[code]
        if doc["form"] == "full":
            record, counts = view(base, p, rules[p], doc, locs[p], roots, ledgers[p])
            require(record == prior[p], "Different periodic observation")
            if record.get("evidence"):
                kind = "report"
                dates = [str(int(record["period"][:4])-1) + "1231", record["period"]]
            else:
                counts = None
        else:
            record = actions["records"][number]
            counts = None
            if number in values and record["printed"]["consistent"]:
                counts, changes[number] = values[number]
                kind, dates = record["kind"], record["printed"]["dates"]
        attempts[number] = pin(record)
        if counts is None or day >= cut:
            row["unresolved"].append(number)
            continue
        ends[number] = counts
        row["publications"][number] = register(code, cut, number, day, kind, dates, counts)
    require(len(attempts) == 45 and len(ends) == 14, "Changed public comparison coverage")
    notes = comparisons(ends, changes, allocation)
    originals = [r for r in prior.values() if r["code"] == "601838"]
    require(len(originals) == 2 and {r["original"] for r in originals} == {True, False},
            "Different amendment history")
    same = originals[0]["table"]["readings"] == originals[1]["table"]["readings"]
    return dict(host=HOST, sources=[PUBLIC, PUBLICATIONS, CONFIRMED, RESULT, OBSERVED], inventory=pin(attempts),
                records=assigned, links=notes, repeated_601838=same, **SAFETY)


def stats(data):
    rows = list(data["records"].values())
    return dict(issuers=len(rows), any_movement=sum(bool(v["publications"] or v["unresolved"]) for v in rows),
                with_quantities=sum(bool(v["publications"]) for v in rows),
                notices=Counter(r["kind"] for x in rows for r in x["publications"].values()),
                unresolved=sum(len(x["unresolved"]) for x in rows))


def report(base=DEFAULT.parent, *, save=False):
    packet = build(base)
    require(pin(packet) == OUT, "Changed issuer or share observations")
    if save:
        persist(base / ROOT / "public-ends", packet)
    return dict(proof=OUT, counts=stats(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
