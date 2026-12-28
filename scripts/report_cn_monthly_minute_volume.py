"""Measure positive minute labels on the unchanged monthly observations and controls."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import time
from decimal import Decimal
import json
from pathlib import Path

from scripts.cn_monthly_minute_source import (
    BASE, CLOCK, CONTROL, DATES, INDEX, PROOFS, REVISION, SAFETY, STORE, pin, require, split,
)
from scripts.report_cn_activity import (
    ACTIVITY, CONTROL_HASH, COVERED, DISPUTES, EVIDENCE, HALT_KEYS, OBSERVATIONS, calendars, describe, persist, pinned,
    read_plan,
)
from scripts.report_cn_dated_repairs import load


OLD = "9f7ca6e21348d7863fe5106d0f34b5d3e27cdd0c4e8b09e36893ecfaf0a8ab3e"
TRANSFER = "c34500c98e714a978b6c6b6cffacd85a25fa695f71d31950a7b83ef201937b74"
PROOF = "62e7704b7102dd170f0b43d45e8f2d7dcc6b5e3f5e34ecbc3a1af65684f1db61"
WIDTHS = ("month_end", "first_session", "sessions_2_to_5")
MISSING = {"missing", "absent_symbol"}


def received(base):
    folder = base / STORE.name / "profiles"
    meta = load(folder, TRANSFER)
    require(meta["host"] == "quantitative" and meta["stage"] == 4 and meta["proof"] == PROOFS[4]
            and meta["inputs"][:4] == [CONTROL, DATES, INDEX, REVISION], "Unknown volume evidence")
    packet = {k: v for k, v in meta.items() if k not in ("proof", "ordered")}
    records = []
    for key in meta["ordered"]:
        part = load(folder, key)
        require(part["host"] == meta["host"], "Unexpected source")
        records.extend(part["records"])
    packet["records"] = records
    require(pin(packet) == PROOFS[4] and split(packet) == meta, "Changed minute comparison")
    return packet


def timing(base):
    original = base / EVIDENCE.name
    gaps = pinned(original / "halt-untimed.json", HALT_KEYS)
    existing = pinned(original / "halt-controls.json", CONTROL_HASH)
    controls = {(c, d): tuple((time.fromisoformat(a), time.fromisoformat(b)) for a, b in items)
                for c, d, items in existing}
    periods, _, _ = calendars(original, gaps, controls)
    require(len(periods) == 2112 and len(controls) == 878 and not periods.keys() & controls.keys(),
            "Different calendar controls")
    return periods | controls


def selected(base):
    prior = load(base / ACTIVITY.name / "review", OLD)
    plan = read_plan(base / ACTIVITY.name)
    require(prior["plan"] == CONTROL and prior["capture"] == COVERED and prior["observations"] == OBSERVATIONS
            and prior["controls"] == CONTROL_HASH and len(prior["records"]) == 5416, "Changed control scope")
    cases = set()
    all_rows = {}
    for src, current in zip(plan["rows"], prior["records"], strict=True):
        key = src["symbol"], src["day"]
        require(key not in all_rows and all(current[k] == v for k, v in src.items()), "Changed control or session")
        all_rows[key] = current
        if src["kind"] in DISPUTES and src["slot"] in WIDTHS:
            cases.add(key)
    names = {s for s, _ in cases}
    paired = {(s, all_rows[s, d]["prior"]): d for s, d in cases if all_rows[s, d]["prior"]}
    require(len(cases) == 307 and len(names) == 204 and len(paired) == 269 and all(
            all_rows[k]["kind"] == "control" and all_rows[k]["paired"] == target for k, target in paired.items()),
            "Different disputed or preceding dates")
    rows = {k: v for k, v in all_rows.items() if k[0] in names}
    require(pin({s: sorted(d for c, d in rows if c == s) for s in names}) == DATES, "Changed selected dates")
    return rows, cases, paired


def ticks(value):
    require(type(value) is str and value.startswith("0x"), "Expected a minute mask")
    n = int(value, 16)
    require(0 <= n < 1 << 331 and hex(n) == value, "Unexpected range or repeated encoding")
    labels = [570+i for i in range(n.bit_length()) if n & (1 << i)]
    require(set(labels) <= set(CLOCK) | {780}, "Unknown minute label")
    return labels


def second(stamp):
    require(stamp.tzinfo is None and stamp.microsecond == 0, "Invalid calendar precision")
    return stamp.hour*3600 + stamp.minute*60 + stamp.second


def boundaries(periods, stamps):
    answers = []
    for a, b in periods or ():
        start, end = second(a), second(b)
        require(start < end, "Empty halt interval")
        seconds = [t*60 for t in stamps]
        answers.append(dict(start=start, end=end, before=any(t < start for t in seconds), on_start=start in seconds,
                            interior=any(start < t < end for t in seconds), on_end=end in seconds,
                            after=any(t > end for t in seconds), next_minute=end+60 in seconds))
    return answers


def compare(symbol, day, checked, prior, periods):
    require(checked["day"] == day and (symbol, day) == (prior["symbol"], prior["day"]),
            "Wrong minute or daily record")
    meta = dict(symbol=symbol, day=day, earlier=pin(prior), evidence=pin(checked), grid=checked["grid"],
                kind=prior["kind"], calendar=prior.get("calendar"), issuer=bool(prior.get("issuer_hour")),
                slot=prior.get("slot"), known=describe(periods), band=bool(prior.get("band")),
                early=prior.get("previous"), paired=prior.get("paired"), previous=prior["activity"]["comparison"] if prior["activity"] is not None else "not_requested")
    if prior["kind"] in DISPUTES:
        require(meta["calendar"] == describe(periods), "Conflicting calendar")
    if checked["grid"] in MISSING:
        require(checked["rows"] == 0, "Missing session with observations")
        return dict(meta, observed=False)
    labels = ticks(checked["positive"])
    count = len(labels)
    require(checked["activity"] == count <= checked["unique"] <= checked["rows"] and
            checked["first"] == (labels[0] if labels else None) and checked["last"] == (labels[-1] if labels else None)
            and (checked["grid"] != "complete" or checked["rows"] == checked["unique"] == len(CLOCK)
                 and not checked["outside"] and not checked["missing"]), "Contradictory minutes")
    daily = Decimal(prior["daily_shares"])
    require(daily.is_finite() and int(daily) == daily > 0, "Wrong daily volume")
    equal = checked["total"] == pin([symbol, day, int(daily)])
    valid = equal and checked["grid"] == "complete" and bool(labels)
    return dict(meta, observed=True, exact=equal, verified=valid, first=checked["first"], last=checked["last"],
                active=count, start=570 in labels, interior=any(570 < t < 630 for t in labels),
                at_end=630 in labels, after=any(t > 630 for t in labels), rows=checked["rows"],
                hour=valid and labels[0] >= 630, on_hour=valid and labels[0] == 630,
                next_label=valid and labels[0] == 631, interval=boundaries(periods, labels))


def combine(rows, cases, paired, periods, packet):
    indexed = {(s["symbol"], r["day"]): r for s in packet["records"] for r in s["observations"]}
    require(set(rows) == set(indexed) and len(indexed) == 1852 and len(packet["records"]) == 204 and
            sum(len(r["observations"]) for r in packet["records"]) == len(indexed), "Changed source count")
    out = []
    for (s, d), prior in rows.items():
        key = s, d
        term = compare(s, d, indexed[key], prior, periods.get(key))
        out.append(dict(term, main=key in cases, focus=key in cases and prior["slot"] in WIDTHS[:2],
                        control=key in paired, lead=prior.get("prior")))
    require(sum(r["focus"] for r in out) == 66 and sum(r["issuer"] for r in out if r["main"]) == 49
            and Counter(r["previous"] for r in out if r["main"]) ==
            {"not_requested": 306, "no_observations": 1}, "Changed month-end evidence")
    return out


def inspect(base):
    packet = received(base)
    records = combine(*selected(base), timing(base), packet)
    return dict(host="server", inputs=[OLD, CONTROL, OBSERVATIONS, CONTROL_HASH, HALT_KEYS, DATES, TRANSFER, PROOFS[4]],
                records=records, **SAFETY)


def profile(rows):
    observed = [r for r in rows if r["observed"]]
    valid = [r for r in observed if r["verified"]]
    return dict(total=len(rows), grids=Counter(r["grid"] for r in rows), observed=len(observed),
                matching=sum(r["exact"] for r in observed), zero=sum(not r["active"] for r in observed),
                verified=len(valid), unconfirmed=sum(not r["verified"] for r in observed),
                interior_interval=sum(any(v["interior"] for v in r["interval"]) for r in valid),
                before_1030=sum(r["first"] < 630 for r in valid), first=Counter(str(r["first"]) for r in observed),
                supported=Counter(r["first"] for r in valid), **{key: sum(r[key] for r in valid)
                for key in ("start", "interior", "at_end", "after", "hour", "on_hour", "next_label")})


def pairing(rows):
    controls = {(r["symbol"], r["day"]): r for r in rows if r["control"]}
    table = Counter()
    for case in rows:
        if not case["main"] or not case["lead"]:
            continue
        row = controls.pop((case["symbol"], case["lead"]))
        require(row["paired"] == case["day"] and row["day"] < case["day"], "Wrong paired comparison")
        both = case.get("verified") and row.get("verified")
        table["pairs"] += 1
        if both:
            table["both"] += 1
            table["control_start"] += row["start"]
            table["case_start"] += case["start"]
            table["case_hour"] += case["hour"]
            table["control_hour"] += row["hour"]
            table["joint"] += row["start"] and case["hour"]
    require(not controls, "Unpaired ordinary control")
    return table


def counts(data):
    rows = data["records"]
    groups = dict(all=rows, monthly=[r for r in rows if r["main"]], focus=[r for r in rows if r["focus"]],
                  ordinary=[r for r in rows if r["control"]], delays=[r for r in rows if r["kind"] == "delayed_open"],
                  other=[r for r in rows if not (r["main"] or r["control"])])
    monthly = groups["monthly"]
    for key in WIDTHS:
        groups[key] = [r for r in monthly if r["slot"] == key]
    for key in ("0930_to_1030", "after_0930", "0930_other", "no_interval"):
        groups[key] = [r for r in monthly if r["calendar"] == key]
    groups["issuer"] = [r for r in monthly if r["issuer"]]
    groups["without"] = [r for r in monthly if not r["issuer"] and r["calendar"] == "no_interval"]
    return dict(groups={k: profile(v) for k, v in groups.items()}, pairs=pairing(rows))


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed historical minute comparison")
    if save:
        persist(base / STORE.name / "comparison", doc)
    return dict(proof=PROOF, counts=counts(doc), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
