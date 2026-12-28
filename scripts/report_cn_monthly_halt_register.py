"""Trace a historical monthly halt question across the original evidence without filling an opening."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path

from deepstock.research.portfolio.adapters.cn import CODE_CHANGES, exchange_symbol
from scripts.report_cn_monthly_minute_boundaries import PROOF as EDGES
from scripts.report_cn_monthly_minute_gaps import PROOF as GAPS
from scripts.report_cn_monthly_minute_paired import DAILY, PROOF as PAIRS, ROOT as ALTERNATE
from scripts.report_cn_monthly_minute_seconds import PROOF as SECONDS, ROOT as DATED
from scripts.report_cn_monthly_minute_volume import (
    BASE, DISPUTES, PROOF as MINUTES, SAFETY, STORE, WIDTHS, load, persist, pin, require, selected,
)
from scripts.report_cn_monthly_overlap import DEFAULT, SESSION_SHA, calendar_slots, listing_bounds, pinned_sessions


ROOT = "cn-monthly-halt-register-20261228"
DAYS = "a283860c38bd69af66c3e7988b44e27696b73bf44c1b63664a844a2c46069617"
INPUTS = [SESSION_SHA, DAYS, MINUTES, EDGES, GAPS, DAILY[False], PAIRS, SECONDS]
PROOF = "6d4d44f305e464f0ebd408c1b61ea8563268aae46268904db720bd15d6557c7d"
GRID = {"exact": "full_agree", "different": "full_differ", "partial": "partial", "absent": "missing"}


def keyed(records):
    lookup = {(r["symbol"], r["day"]): r for r in records}
    require(len(records) == len(lookup), "Repeated security and session")
    return lookup


def axis(days):
    slots = calendar_slots(days)
    by_day = {}
    for start, slot in slots.items():
        if slot != "month_end":
            continue
        for offset in range(6):
            j = start + offset
            require(days[j] not in by_day and slots[j] == WIDTHS[min(offset, 2)], "Conflicting calendar role")
            by_day[days[j]] = (days[start], offset, j)
    require(len(by_day) == 648 and pin(days) == DAYS, "Different historical session calendar")
    return by_day


def age_at(listed, cutoff):
    age = (date.fromisoformat(cutoff)-date.fromisoformat(listed)).days
    return "future_listing" if age < 0 else "young" if age < 365 else "mature"


def identity(symbol, day):
    issuer = CODE_CHANGES.get(symbol, (symbol, None))[0]
    require(exchange_symbol(issuer, day) == symbol, "Wrong historical exchange code")
    return issuer


def schedule(rec, fixed, listings):
    symbol, day = rec["symbol"], rec["day"]
    issuer = identity(symbol, day)
    cutoff, offset, index = fixed[day]
    first, last, listed = listings[issuer]
    age = age_at(listed, cutoff)
    require(rec["session"] == index and first <= index < last and (first > index-offset) == (age == "future_listing")
            and rec["slot"] == WIDTHS[min(offset, 2)], "Wrong calendar session or listing interval")
    return dict(issuer=issuer, cutoff=cutoff, offset=offset, age=age, first_listing=index == first)


def time_group(value):
    if value is None:
        return "unavailable"
    require(type(value) is int and (570 <= value <= 690 or 781 <= value <= 900), "Invalid first label")
    return "early" if value < 630 else "at" if value == 630 else "later"


def combine(old, minute, gaps, edge, daily, pair, dated):
    key = old["symbol"], old["day"]
    sources = [minute, gaps, edge, daily] + [r for r in (pair, dated) if r is not None]
    require(all(key == (r["symbol"], r["day"]) for r in sources) and minute["earlier"] == pin(old)
            and edge["source"] == gaps["source"] == pin(minute) and minute["kind"] == old["kind"]
            and edge["main"] == gaps["main"] == daily["main"] == minute["main"]
            and edge["control"] == gaps["control"] == minute["control"]
            and minute["control"] != minute["main"], "Inconsistent activity sources")
    require(edge["verified"] == (gaps["category"] == "exact") == bool(minute.get("verified"))
            and GRID[gaps["category"]] == daily["category"] and daily["status"] == "observed"
            and edge["first"] == gaps.get("first") == minute.get("first")
            and edge["timed"] == bool(edge["intervals"]) and bool(dated) == edge["literal"],
            "Different evidence completeness")
    if pair:
        require(pair["original"] == pin(minute) and pair["daily"] == pin(daily)
                and pair["available"] == minute["observed"] and pair["distributors_agree"] == daily["daily"]
                and pair["verified"] == edge["verified"], "Wrong alternate minute record")
    if dated:
        require(dated["old"] == pin(edge) and dated["verified"] == edge["verified"] and
                dated["original"] == [t for r in edge["intervals"] for t in r["interior"]],
                "Different original clock question")
    details = {k: minute[k] for k in ("symbol", "day", "main", "focus", "kind", "slot", "band", "known")}
    precision = None
    if dated is not None:
        precision = dict(timed=dated["timed"], original=len(dated["original"]),
                         labels=[dict(stamp=t["stamp"], kind=t["kind"], exact=t["seconds_supported"],
                                      seconds=t["end_free"]) for t in dated.get("primary", [])])
    return dict(details, source=pin(old), inputs=[pin(r) if r is not None else None
                for r in (minute, gaps, edge, daily, pair, dated)], verified=edge["verified"], grid=gaps["category"],
                missing=gaps.get("gaps"), daily_equal=daily["daily"], minute_daily=minute.get("exact"),
                second_daily=daily["minute"], first=edge["first"], timing=time_group(edge["first"]),
                second=pair["first"] if pair else None, second_timing=time_group(pair["first"] if pair else None),
                alternate_primary=pair["secondary_total"] if pair else None,
                alternate_secondary=pair["alternate_daily"] if pair else None,
                intervals=[[v["start"], v["end"]] for v in edge["intervals"]], literal=edge["literal"],
                prior_memo=edge["status"], additional_memo=edge["memo"], issuer_wording=edge["issuer"],
                issuer_hour=edge["issuer_hour"], precision=precision)


def inspect(base):
    folder = base / STORE.name
    old, cases, controls = selected(base)
    minute, edge, gaps, daily, pair, dated = [
        keyed(load(path, proof)["records"]) for path, proof in (
            (folder / "comparison", MINUTES), (folder / "boundaries", EDGES), (folder / "gap-review", GAPS),
            (folder / "daily-audit", DAILY[False]), (base / ALTERNATE.name / "paired", PAIRS),
            (base / DATED.name / "sensitivity", SECONDS))]
    require(old.keys() == minute.keys() == edge.keys() == gaps.keys() and daily.keys() == cases | controls.keys()
            and len(daily) == 576 and len(pair) == 227 and dated.keys() == {k for k, v in edge.items() if v["literal"]},
            "Different date selection")
    _, days, names, _ = pinned_sessions(base / DEFAULT.name)
    start, stop = listing_bounds(names, days)
    listings = {n["ts_code"]: (a, b, n["list_date"]) for n, a, b in zip(names, start.tolist(), stop.tolist(), strict=True)}
    require(len(listings) == len(names), "Repeated listing")
    fixed = axis(days)
    entries = {k: combine(old[k], minute[k], gaps[k], edge[k], daily[k], pair.get(k), dated.get(k)) for k in daily}
    rows = []
    for k in sorted(cases, key=lambda x: (x[1], x[0])):
        r = entries[k]
        event = schedule(old[k], fixed, listings)
        prior = minute[k]["lead"]
        peer = entries[k[0], prior] if prior else None
        require(r["main"] and r["kind"] in DISPUTES and r["focus"] == (event["offset"] < 2)
                and (not peer or (not peer["main"] and peer["kind"] == "control" and controls[k[0], prior] == k[1]
                and days[old[k]["session"]-1] == prior and identity(k[0], prior) == event["issuer"])),
                "Wrong prior session, label or duty")
        rows.append(dict(r, **event, prior=peer))
    require(len(rows) == 307 and sum(bool(r["prior"]) for r in rows) == 269 and all(
            r["first"] is not None or r["second"] is not None for r in rows), "Monthly evidence missing")
    return dict(host="server", inputs=INPUTS, records=rows, **SAFETY)


def profile(rows):
    peers = [r["prior"] for r in rows if r["prior"]]
    exact = [r for r in rows if r["verified"]]
    return dict(dates=len(rows), names=len({r["issuer"] for r in rows}), cuts=len({r["cutoff"] for r in rows}),
                keys=len({(r["issuer"], r["cutoff"]) for r in rows}), listing=sum(r["first_listing"] for r in rows),
                ages=Counter(r["age"] for r in rows), grid=Counter(r["grid"] for r in rows),
                clock=Counter(r["known"] for r in rows), first=Counter(r["timing"] for r in rows),
                checked=Counter(r["timing"] for r in exact), second=Counter(r["second_timing"] for r in rows),
                hold=sum(r["literal"] for r in rows), band=sum(r["band"] for r in rows),
                daily=sum(r["daily_equal"] for r in rows), overlaps=sum(r["verified"] and r["second"] is not None
                for r in rows), issuer=sum(r["issuer_hour"] for r in rows),
                controls=len(peers), control_grid=Counter(r["grid"] for r in peers),
                both_exact=sum(bool(r["prior"] and r["prior"]["verified"]) for r in exact))


def counts(doc):
    rows = doc["records"]
    groups = dict(all=rows, focus=[r for r in rows if r["focus"]], missing_interval=[r for r in rows if not r["intervals"]],
                  no_clock=[r for r in rows if not r["intervals"] and not r["issuer_hour"]])
    groups.update({str(i): [r for r in rows if r["offset"] == i] for i in range(6)})
    return {k: profile(v) for k, v in groups.items()}


def report(base=BASE, *, save=False, symbol=None, day=None):
    folder = base / ROOT / "dates"
    if symbol is not None or day is not None:
        require(symbol and day and not save, "Specify one exact original security and session for offline lookup")
        rows = [r for r in load(folder, PROOF)["records"] if r["symbol"] == symbol and r["day"] == day]
        require(len(rows) == 1, "No such disputed date in the register")
        return dict(retrospective=rows[0], **SAFETY)
    packet = inspect(base)
    require(pin(packet) == PROOF, "Changed chronological register")
    if save:
        persist(folder, packet)
    return dict(proof=PROOF, counts=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--symbol")
    cli.add_argument("--day")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
