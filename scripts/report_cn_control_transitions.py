"""Reopen the paired control dates and preserve all previous source questions."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.cn_control_early_borders import CODE as EARLY, PROOF as INTERIM
from scripts.cn_control_final_balances import (
    BONUS, CODE, DEFAULT, INDEX, ISSUE, OTHER, PROOF as CHANGES, PUBLICATIONS, ROOT, SAFETY, SCOPE,
    intervals, load, persist, pin, require,
)
from scripts.report_cn_control_fixed_balances import units
from scripts.report_cn_control_release_bases import (
    CANDIDATES, DATES, PRIOR as HISTORY, PROOF as SERIES, RATES, ROOT as PREVIOUS, comparisons, group, inputs,
    observations, pinned_sessions, rates, relative,
)


PROOF = "7bb8d21dc295932726ff02840471a6bd9f56552a7967298d2016af5407d86e31"


def tests(code, interim, events):
    if code == EARLY:
        return {n: dict(day=v["day"], open=v["markers"]) for n, v in interim["fixed"].items()}
    require(code == CODE and events.keys() == SCOPE.keys(), "Unexpected final control issuer")
    result = {}
    for n, record in sorted(events.items()):
        require((record["day"], record["period"], record["effective"]) == SCOPE[n][:3], "Changed publication clocks")
        for side, row in zip(("before", "after"), record["tests"], strict=True):
            result[n+"/"+side] = dict(day=record["day"], **row)
    return result


def apply(row, previous, code, fixed, readings, live, issued):
    date = row["day"]
    require(bool(fixed) == (code in (EARLY, CODE)) and readings.keys() == fixed.keys(), "Wrong control scope")
    require(row["different"] == previous["different"] and previous["source"] == pin(row), "Wrong original rates")
    exact = sorted(k for k, v in fixed.items() if v["open"] == live)
    both = sorted(k for k in exact if fixed[k].get("issued") == issued)
    details = {}
    for family in RATES:
        old = previous["details"][family]
        agreed = {k: relative(date, fixed[k]["day"]) for k, v in readings.items() if v[family] != "out"}
        current = bool(agreed or old["combined"])
        result = dict(matches=agreed, added=current and not old["combined"], combined=current,
                      edges=[k for k, v in readings.items() if v[family] == "edge"])
        if "clock" in old:
            clocks = list(agreed.values())
            if old["clock"] != "unresolved":
                clocks.append(old["clock"])
            result.update(previous=old["clock"], clock=group(clocks))
        details[family] = result
    return dict(day=date, source=pin(previous), different=row["different"], exact=exact, both=both,
                tested=bool(fixed), current_fit=row["readings"]["current"]["first"], details=details)


def day_test(day, symbol, read, other, fixed):
    code = symbol[:6]
    first, second, current = inputs(day, read, other, symbol=symbol)
    share, = [r for r in read(day, "daily_basic") if r["ts_code"] == symbol]
    issued = units(share["total_share"], 10000)
    require(issued and current and 0 < current <= issued, "Unbalanced original share totals")
    test = {k: v["open"] for k, v in fixed.items()}
    values = comparisons(first, second, test, code=code)
    return values, intervals(current, code=code), intervals(issued, code=code), rates(first, second, current)


def inspect(base, *, progress=False):
    interim = load(base / ROOT / "interim", INTERIM)
    events = load(base / ROOT / "changes", CHANGES)
    require(interim["host"] == events["host"] == "quantitative" and events["inputs"] == [PUBLICATIONS, INDEX, OTHER]
            and len(events["carry"]) == 5 and all(len(k[-1]) == 3 for k in events["carry"]), "Changed original chain")
    earlier = load(base / PREVIOUS / "chronology", SERIES)["records"]
    original = load(base / HISTORY / "full-comparison", DATES)["records"]
    held, extra = observations(base)
    _, _, _, read = pinned_sessions(base / DEFAULT.name)
    other = held | extra
    ledger = {}
    require(earlier.keys() == original.keys() == CANDIDATES.keys(), "Changed issuer scope")
    for symbol, sequence in sorted(original.items()):
        code = symbol[:6]
        targets = tests(code, interim, events["records"]) if code in (EARLY, CODE) else {}
        rows = []
        for row, prior in zip(sequence, earlier[symbol], strict=True):
            day = row["day"]
            require(prior["day"] == day, "Shifted positive date")
            if "different" not in row:
                require(row == prior, "Gap no longer intact")
                rows.append(row)
                continue
            if targets:
                checks, current, issued, live = day_test(day, symbol, read, other, targets)
                require(live == row["readings"]["current"], "Different daily inputs")
            else:
                checks, current, issued = {}, None, None
            rows.append(apply(row, prior, code, targets, checks, current, issued))
        ledger[symbol] = rows
        if progress:
            print("verified", symbol, flush=True)
    return dict(host="server", inputs=[INTERIM, CHANGES, SERIES, DATES], records=ledger, **SAFETY)


def totals(rows):
    counts = Counter()
    for r in rows:
        if "details" not in r:
            counts["other"] += 1
            continue
        counts["days"] += 1
        counts["disputed"] += r["different"]
        counts["live"] += r["current_fit"] != "out"
        counts["exact"] += bool(r["exact"])
        counts["both"] += bool(r["both"])
        for family, details in r["details"].items():
            counts[family] += details["combined"]
            counts[family+"_added"] += details["added"]
            counts[family+"_edge"] += bool(details["edges"])
            if "clock" in details:
                counts[family+"_changed"] += details["clock"] != details["previous"]
                counts[family+"_"+details["clock"]] += 1
        for n in (BONUS, ISSUE):
            counts[n+"_current"] += n+"/after" in r["exact"]
            counts[n+"_both"] += n+"/after" in r["both"]
    return counts


def counts(data):
    records = data["records"]
    return {**{sym: totals(rows) for sym, rows in records.items()},
            "all": totals([v for rows in records.values() for v in rows])}


def report(base=DEFAULT.parent, *, save=False):
    result = inspect(base)
    require(pin(result) == PROOF, "Changed date, class or chronology")
    if save:
        persist(base / ROOT / "matches", result)
    return dict(proof=PROOF, counts=counts(result), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
