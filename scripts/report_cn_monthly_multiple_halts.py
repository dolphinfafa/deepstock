"""Parse complete multiple suspensions on historical C1 controls without changing an opening."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import time
from itertools import groupby
import json
from pathlib import Path
import re

from deepstock.research.portfolio.adapters.cn import DAILY, _join, _opening_issue
from scripts.report_cn_monthly_halt_register import (
    DAYS, DEFAULT, SESSION_SHA, axis, exchange_symbol, identity, keyed, pinned_sessions,
)
from scripts.report_cn_monthly_minute_volume import (
    ACTIVITY, BASE, CONTROL, DISPUTES, SAFETY, WIDTHS, load, persist, pin, read_plan, require,
)


ROOT = "cn-monthly-multiple-halts-20261228"
PROOF = "fc2e5fa88cbaec80fefbbdc2ff07efe120c50acf1201d77bc5d3f10ef2860502"
OPEN = 9 * 3600 + 30 * 60
STAMP = re.compile(r"[0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?")
UNFINISHED = {("000078.SZ", "20150320"): "10:30:00-", ("000979.SZ", "20180828"): "10:37-"}


def clock(text):
    require(isinstance(text, str) and STAMP.fullmatch(text), "Missing or invalid time")
    parts = tuple(map(int, text.split(":")))
    require(parts[0] < 24 and max(parts[1:]) < 60, "Time outside day")
    stamp = time(*parts)
    return stamp.hour*3600 + stamp.minute*60 + stamp.second, "second" if len(parts) == 3 else "minute"


def parse(text):
    require(isinstance(text, str) and text, "No printed interval")
    literal = []
    for item in text.split(","):
        fields = item.split("-")
        require(len(fields) == 2, "Expected one start and end per period")
        (a, x), (b, y) = map(clock, fields)
        require(a < b, "Start must strictly precede same-day end")
        literal.append(dict(start=a, end=b, left=x, right=y))
    ordered = sorted(range(len(literal)), key=lambda i: literal[i]["start"])
    gaps = [literal[j]["start"] - literal[i]["end"] for i, j in zip(ordered, ordered[1:])]
    require(all(n >= 0 for n in gaps), "Repeated or overlapping intervals")
    blocked = any(p["start"] <= OPEN < p["end"] for p in literal)
    first = literal[ordered[0]]
    start = first["start"]
    relation = "after" if start > OPEN else "before" if start < OPEN else first["left"]
    return dict(raw=text, literal=literal, order=ordered, reordered=ordered != list(range(len(literal))),
                touching=gaps.count(0), covers=blocked, first=relation)


def assess(row, entries):
    s, d = row["symbol"], row["day"]
    by_marker = {v["suspend_type"]: v["suspend_timing"] for v in entries}
    require(len(entries) == len(by_marker) and set(by_marker) in ({"S"}, {"R", "S"}) and
            by_marker.get("R") in (None, "") and len({r["ts_code"] for r in entries}) == 1 and
            all(v["trade_date"] == d and exchange_symbol(v["ts_code"], d) == s for v in entries),
            "Changed dates, identities or markers")
    recorded, resumed = by_marker["S"], "R" in by_marker
    issue = _opening_issue(entries, not recorded, resumed)
    require(issue == row["kind"] and (issue in DISPUTES or issue == "delayed_open"), "Changed baseline")
    parsed = None
    if recorded in (None, ""):
        group = "blank_pair" if resumed else "blank_single"
    elif (s, d) in UNFINISHED:
        require(recorded == UNFINISHED[s, d] and not resumed and issue == "unknown_halt_timing",
                "Changed incomplete interval")
        group = "open_end"
    else:
        parsed = parse(recorded)
        group = "multiple" if len(parsed["literal"]) > 1 else "single"
        require((issue == "delayed_open" and group == "single" and parsed["covers"]) or
                (issue == "unknown_halt_timing" and group == "multiple"), "Contradictory original issue")
    return dict(symbol=s, day=d, slot=row["slot"], kind=issue, sources=[pin(row), pin(entries)],
                archive=entries[0]["ts_code"], issuer=identity(s, d),
                group=group, resumed=resumed, recorded=recorded, parsed=parsed, opening_withheld=True)


def inspect(base):
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    master = {v["ts_code"] for v in names}
    plan = read_plan(base / ACTIVITY.name)
    monthly = axis(days)
    chosen = [v for v in plan["rows"] if v["kind"] in DISPUTES or v["kind"] == "delayed_open"]
    require(len(keyed(chosen)) == 2990 and len(master) == len(names), "Changed activity cohort")
    result = []
    for d, rows in groupby(sorted(chosen, key=lambda r: (r["day"], r["symbol"])), key=lambda r: r["day"]):
        raw = {api: read(d, api) if api == "suspend_d" else [] for api in DAILY}
        _, halts = _join(d, raw, master, Counter())
        for r in rows:
            issuer = identity(r["symbol"], d)
            require(issuer in master and days[r["session"]] == d and (d in monthly) == (r["slot"] in WIDTHS) and
                    (d not in monthly or WIDTHS[min(monthly[d][1], 2)] == r["slot"]), "Different issuer or calendar")
            result.append(assess(r, halts[issuer]))
    require(Counter(v["group"] for v in result) == Counter(blank_single=2011, blank_pair=52, open_end=2,
            single=878, multiple=47), "Changed timing population")
    return dict(host="server", inputs=[SESSION_SHA, DAYS, CONTROL], records=result, **SAFETY)


def profile(rows):
    parsed = [r["parsed"] for r in rows if r["parsed"]]
    return dict(dates=len(rows), issuers=len({r["issuer"] for r in rows}),
                aliases=sum(r["archive"] != r["symbol"] for r in rows), groups=Counter(r["group"] for r in rows),
                slots=Counter(r["slot"] for r in rows), resumed=sum(r["resumed"] for r in rows),
                periods=Counter(len(p["literal"]) for p in parsed), reversed=sum(p["reordered"] for p in parsed),
                touching=sum(p["touching"] > 0 for p in parsed), covers=sum(p["covers"] for p in parsed),
                first=Counter(p["first"] for p in parsed))


def counts(rows):
    multiple = [r for r in rows if r["group"] == "multiple"]
    controls = [r for r in rows if r["group"] == "single"]
    return dict(all=profile(rows), controls=profile(controls), multiple=profile(multiple),
                calendar=profile([r for r in multiple if r["slot"] in WIDTHS]))


def report(base=BASE, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Different printed time inventory")
    if save:
        persist(base / ROOT / "intervals", doc)
    return dict(proof=PROOF, counts=counts(doc["records"]), **SAFETY)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
