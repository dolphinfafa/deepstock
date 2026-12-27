"""Test the next prior-close reference and bands. No price repair or return computation."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path

from scripts.cn_preceding_share_inventory import ROOT, SAFETY
from scripts.report_cn_turnover_alignment import (
    AREA, DEFAULT, FULL, INDICATORS, PAIRED, WINDOWS, batches, collect, exchange_symbol, identify,
    listing_bounds, load, measure, pair_check, pairing, persist, pin, pinned_sessions, primary, require, units,
)


RESULT = "1635a77d708a7235c0be1dccc95779b8030238337d92970878834a4359c84ae8"
MATCH = ("open", "low", "high", "pre_close")
SELECT = dict(daily=("open", "low", "high", "close", "pre_close", "vol"),
              adj_factor=("adj_factor",), stk_limit=("up_limit", "down_limit"))


def prices(bar):
    return {k: units(bar[k], 10**6) for k in (*MATCH, "close")}


def bands(price, up, down):
    if None in (up, down) or not (up > down > 0):
        return []
    return [w for w in (5, 10) if all((price*(100+sign*w)+500000)//1000000 == target
                                     for sign, target in ((1, up), (-1, down)))]


def reference(today, basic, factor, following, future_factor, limits):
    values = prices(today)
    require(basic > 0 and all(values[k] and values[k] > 0 for k in ("low", "high", "open", "close"))
            and values["low"] <= min(values["open"], values["close"])
            and values["high"] >= max(values["open"], values["close"]), "Invalid current quote")
    close = values["close"]
    facts = dict(different=abs(close-basic) > 5000, equal=close == basic, whole_fen=basic % 10000 == 0,
                 inside=values["low"] <= basic <= values["high"], fields=[k for k in MATCH if values[k] == basic])
    if following is None:
        return dict(**facts, state="absent")
    if not factor or not future_factor:
        return dict(**facts, state="missing_factor")
    if Decimal(factor) != Decimal(future_factor):
        return dict(**facts, state="changed_factor")
    prev = units(following["pre_close"], 10**6)
    if not prev:
        return dict(**facts, state="missing_reference")
    up, down = (units(limits[k], 100) for k in SELECT["stk_limit"]) if limits else (None, None)
    return dict(**facts, state="stable_factor", daily=prev == close, indicator=prev == basic,
                within=abs(prev-basic) <= 5000, daily_bands=bands(close, up, down),
                indicator_bands=bands(basic, up, down), limits=bool(up and down))


def inventory(base, sample, days):
    _, calendar, universe, read = pinned_sessions(base / DEFAULT.name)
    starts, stops = listing_bounds(universe, days)
    limits = {r["ts_code"]: (int(a), int(b)) for r, a, b in zip(universe, starts, stops, strict=True)}
    require(calendar == days, "Different original session index")
    names, indices = set(limits), {v: i for i, v in enumerate(days)}
    tasks, need = {}, defaultdict(set)
    for day, _, code, *_ in sample:
        i = indices[day]
        master = identify(code, i, names, limits)
        symbols = sorted({master, code})
        later = days[i+1] if i+1 < min(len(days), limits[master][1]) else None
        require(exchange_symbol(master, day) == code and (not later or exchange_symbol(master, later) == code)
                and (day, code) not in tasks, "Changed trading symbol or repeated date")
        tasks[day, code] = (later, symbols)
        for d, apis in ((day, ("daily", "adj_factor")), (later, SELECT)):
            if d:
                for table in apis:
                    need[d, table].update(symbols)
    data = {}
    for (day, table), requested in sorted(need.items()):
        for r in read(day, table):
            symbol = r["ts_code"]
            if symbol not in requested:
                continue
            key = day, table, symbol
            require(r["trade_date"] == day and key not in data, "Repeated previous close reference")
            data[key] = {k: r[k] for k in SELECT[table]}
    return tasks, data


def resolve(data, day, table, symbols, wanted):
    entries = [data[day, table, s] for s in symbols if (day, table, s) in data]
    rows = [{k: r[k] for k in wanted} for r in entries]
    require(not rows or all(v == rows[0] for v in rows), "Competing alias fields")
    return rows[0] if rows else None


def read(data, task, row, detail):
    day, _, code, side, _, volume, _, _, price = row[:9]
    later, symbols = task
    current = resolve(data, day, "daily", symbols, SELECT["daily"])
    following = resolve(data, later, "daily", symbols, ["pre_close"])
    limits = resolve(data, later, "stk_limit", symbols, SELECT["stk_limit"])
    first, last = [(resolve(data, d, "adj_factor", symbols, SELECT["adj_factor"]) or {}).get("adj_factor")
                   for d in (day, later)]
    require(current and price == units(current["close"], 100) and volume == units(current["vol"], 100),
            "Different original daily price or quantity")
    basic = units(detail["close"], 10**6)
    state = reference(current, basic, first, following, last, limits)
    evidence = pin([str(v) for v in [*current.values(), basic, first, last,
                                  (following or {}).get("pre_close"), *(limits or {}).values()]])
    return dict(day=day, code=code, group=side, next_day=later, evidence=evidence, **state)


def inspect(base):
    pairs, days = pairing(base)
    second, metadata = batches(base, pairs, days)
    daily, sessions = primary(base, pairs)
    original = pair_check(daily, second, days, metadata)
    others, stamp = collect(base)
    scope = load(base / AREA / "review", WINDOWS)
    controls = measure(daily, others, days, scope["records"])
    require(pin(original) == PAIRED and days == sessions and stamp["proof"] == FULL and pin(controls) == INDICATORS,
            "Different daily close population")
    tasks, data = inventory(base, daily, days)
    records = []
    for row, control, prior in zip(daily, controls["records"], original["records"], strict=True):
        key = row[0], row[2]
        evidence = read(data, tasks[key], row, others[key])
        require(key == (prior["day"], prior["code"]) == (control["day"], control["code"]) and
                control["different_price"] == evidence["different"], "Changed earlier price difference")
        records.append(dict(**evidence, alternate=prior["price"]))
    for a, b in zip(records[::2], records[1::2], strict=True):
        require(a["day"] == b["day"] and a["group"] == "case" and b["group"] == "peer"
                and not b["different"], "Missing same-session control")
        a["dispute"] = b["dispute"] = a["different"]
    require(len(records) == 734 and sum(r["different"] for r in records) == 12, "Different disputed record set")
    return dict(host="server", inputs=[PAIRED, FULL, WINDOWS, INDICATORS], records=records, **SAFETY)


def counts(data):
    groups = defaultdict(Counter)
    for r in data["records"]:
        name = ("different_" if r["dispute"] else "other_") + r["group"]
        item = groups[name]
        item.update(["rows", r["state"], *r["fields"]])
        for k in ("alternate", "inside", "whole_fen", "equal", "daily", "indicator", "within",
                  "limits", "daily_bands", "indicator_bands"):
            if r.get(k):
                item[k] += 1
    return dict(groups)


def report(base=DEFAULT.parent, *, save=False):
    packet = inspect(base)
    require(pin(packet) == RESULT, "Different neighboring reference")
    if save:
        persist(base / ROOT / "references", packet)
    return dict(proof=RESULT, summary=counts(packet), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
