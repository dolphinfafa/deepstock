"""Trace the four preselected C1 time series across missing and contested sessions."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_disclosure_inventory import COVERAGE, DEFAULT, EARLIER, ROOT, SAFETY, load, persist, pin, require
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_paired_share_quantities import fit
from scripts.report_cn_preceding_share_dates import fields, raw_row, transitions
from scripts.report_cn_turnover_alignment import (
    AREA, FULL, INDICATORS, PAIRED, WINDOWS, batches, collect, measure, pair_check, pairing, primary, units,
)
from scripts.report_cn_turnover_windows import (
    BASIC, DAILY_PIN, FLAGS, LABELS, POSITIVE, QUOTE_CONFLICT, WITHHELD, ZERO, compare, pinned_sessions,
)


CANDIDATES = {"002563.SZ": ("20140101", "20151231"), "002564.SZ": ("20140101", "20151231"),
              "002357.SZ": ("20130101", "20131231"), "002358.SZ": ("20130101", "20131231")}
SOURCE = "a94d97c2ee7a345951c2f11232888105517fe9e35e6129d15a58d437f489dea7"
PROOF = "9ddd2c8097f86a68833038e3d4078d958518f52239fd4b09841c07e147e1d969"


def extract(day, code, bar, basic, state, bits):
    visible = state in {POSITIVE, ZERO, BASIC, QUOTE_CONFLICT}
    require(visible == bool(bar) and (not visible or bool(basic))
            and all(item["ts_code"] == code and item["trade_date"] == day for item in (bar, basic) if item),
            "Archive row conflicts with stored date or status")
    series = raw_row(day, code, basic)
    if visible:
        require(compare(bar, basic) == (bits & ~WITHHELD), "Daily arithmetic changed")
    return dict(day=day, row=series, status=LABELS[state], flags=[k for k, v in FLAGS.items() if bits & v],
                observed=pin([None if r is None else {k: str(v) for k, v in r.items()} for r in (bar, basic)]))


def timeseries(base, *, progress=False):
    days, axis, states, flags, _ = masks(base)
    _, calendar, _, read = pinned_sessions(base / DEFAULT.name)
    require(days == calendar and days == sorted(set(days)), "Unverified trading day")
    cols = {r[0]: i for i, r in enumerate(axis) if r[0] in CANDIDATES}
    require(cols.keys() == CANDIDATES.keys(), "Unknown issuer")
    answer = {code: [] for code in CANDIDATES}
    for i, day in enumerate(days):
        needed = {c for c, (a, b) in CANDIDATES.items() if a <= day <= b}
        if not needed:
            continue
        present = []
        for endpoint in ("daily", "daily_basic"):
            selected = [r for r in read(day, endpoint) if r["ts_code"] in needed]
            values = {r["ts_code"]: r for r in selected}
            require(len(selected) == len(values), "Repeated daily key")
            present.append(values)
        for c in sorted(needed):
            j = cols[c]
            answer[c].append(extract(day, c, present[0].get(c), present[1].get(c),
                                     int(states[i, j]), int(flags[i, j])))
        if progress and i % 200 == 0:
            print("verified calendar through", day, flush=True)
    return answer



def adjacent(timeline, index):
    """Keep the observed dates at the two nearest different balances. Retain intervening absences."""
    current = timeline[index]["row"]
    amount = fields(current)["open"]
    result = {}
    for name, step in (("before", -1), ("after", 1)):
        cursor = index + step
        missing = 0
        while 0 <= cursor < len(timeline):
            row = timeline[cursor]["row"]
            if row[3] != "valid":
                missing += 1
            elif fields(row)["open"] != amount:
                result[name] = (row[0], abs(cursor-index), missing, fields(row)["open"])
                break
            cursor += step
    return result


def rates(first, second, basis):
    q, r = first
    v, t = second
    return dict(first=fit(q, basis, r, 4, 4), wide=fit(v, basis, t, 6, 4), second=fit(v, basis, t, 6, 6))


def date_check(timeline, index, source, other, extra, observation):
    day, _, code, side, _, qty, floating, total, _, rate, *_ = source
    here = timeline[index]
    require(here["day"] == day and here["status"] == LABELS[POSITIVE] and
            here["row"] == [day, floating, total, "valid"] and (extra["ts_code"], extra["trade_date"]) == (code, day),
            "Historical selection or class changed")
    volume, alternate = units(other[1], 1), units(other[2], 10**6)
    arguments = (qty, rate), (volume, alternate)
    tests = {label: rates(*arguments, basis) for label, basis in (
        ("current", floating), ("total", total), ("free", units(extra["free_share"], 10000)))}
    require((tests["current"]["first"] != "out") == observation["first_fits4"] and
            (tests["current"]["wide"] != "out") == observation["second_fits4"] and
            (tests["current"]["second"] != "out") == observation["second_fits6"], "Different rate or denominator")
    nearby = {}
    for label, (when, age, missing, amount) in adjacent(timeline, index).items():
        nearby[label] = dict(day=when, distance=age, missing=missing)
        tests[label] = rates(*arguments, amount)
    return dict(day=day, code=code, side=side, comparison=pin(observation), adjacent=nearby,
                dispute=not observation["within_rate"], readings=tests)


def runs(data):
    intervals = []
    for i, row in enumerate(data):
        if not i or data[i-1]["status"] != row["status"]:
            intervals.append([row["status"], row["day"], row["day"], 1])
        else:
            intervals[-1][2] = row["day"]
            intervals[-1][3] += 1
    return intervals


def inspect(base, *, progress=False):
    series = timeseries(base, progress=progress)
    require(pin(series) == SOURCE, "Different development records")
    prior = load(base / EARLIER / "control-dates", COVERAGE)
    windows = load(base / AREA / "review", WINDOWS)
    paired, days = pairing(base)
    secondary, metadata = batches(base, paired, days)
    first, dates = primary(base, paired)
    info, receipt = collect(base)
    previous = pair_check(first, secondary, dates, metadata)
    require(dates == days and pin(previous) == PAIRED and receipt["proof"] == FULL and
            pin(measure(first, info, days, windows["records"])) == INDICATORS, "Different original source")
    evidence = {}
    for c, rows in series.items():
        idx = {v["day"]: i for i, v in enumerate(rows)}
        selected = []
        for raw, prior_pair in zip(first, previous["records"], strict=True):
            if raw[2] != c:
                continue
            k = raw[0], c
            require(raw[0] in idx, "Pair outside the issuer window")
            selected.append(date_check(rows, idx[k[0]], raw, secondary[k], info[k], prior_pair))
        dates = {r["day"] for r in selected}
        require(len(dates) == len(selected) and dates, "Missing or repeated comparison dates")
        evidence[c] = dict(states=runs(rows), transitions=transitions([v["row"] for v in rows]),
                           observed=pin(rows), comparisons=selected,
                           flags=Counter(k for r in rows for k in r["flags"]))
    require([r["day"] for r in evidence["002564.SZ"]["comparisons"] if r["dispute"]] ==
            [r["day"] for r in prior["controls"] if r["different"]], "Changed original control day")
    return dict(host="server", inputs=[SOURCE, COVERAGE, DAILY_PIN, PAIRED, FULL, INDICATORS, WINDOWS],
                records=evidence, **SAFETY)


def totals(rows):
    counts = Counter()
    for r in rows:
        for name, result in r["readings"].items():
            counts[name] += 1
            for k, status in result.items():
                counts[name+"_"+k] += status != "out"
                counts["edge"] += status == "edge"
    return dict(counts)


def counts(packet):
    result = {}
    for k, v in packet["records"].items():
        rows = v["comparisons"]
        result[k] = dict(sessions=sum(i[3] for i in v["states"]), changes=len(v["transitions"]),
                         paired=totals(rows), disputes=totals([r for r in rows if r["dispute"]]))
    return result


def report(base=DEFAULT.parent, *, progress=False, save=False):
    data = inspect(base, progress=progress)
    require(pin(data) == PROOF, "Changed earlier or later class test")
    if save:
        persist(base / ROOT / "daily", data)
    return dict(proof=PROOF, counts=counts(data), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
