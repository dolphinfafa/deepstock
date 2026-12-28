"""Compare daily and later disclosed C1 indicator copies in all 108 monthly windows."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from scripts.report_cn_monthly_indicator_replay import (
    CALENDAR, COPIES, DAILY, DEFAULT, GUARDS, PROOF as LOCAL, ROOT, TARGETS, audit, compare, detached,
    listing_bounds, load, normalize_session, persist, pin, pinned_sessions, reconstruct, require, single,
)
from scripts.report_cn_opening_checks import calendar_slots


PROOF = "248cfa96c30590584fa3e813cdb4ed815e8ff2883e5763ef8f260401a812187b"
SOURCES = [CALENDAR, COPIES, LOCAL]


def applications(row, positions, cutoffs):
    index = positions[row["day"]]
    available = {date: i-index for i, date in cutoffs if 0 <= i-index < 250}
    expected = {v["cutoff"]: v["age"] for v in row["links"]}
    require(len(expected) == len(row["links"]) and expected == available
            and min(expected) == row["earliest_use"] and (row["day"] in expected) == row["direct"],
            "Calendar differs from registered use")
    return available


def delayed_session(row, basic, bar, day, symbols, active, data, prior):
    now = row["earliest_use"]
    require(day == row["statement"]["published"] < now and not row["daily"] and not row["direct"]
            and prior["status"] == "same_day" and not prior["fields"]
            and prior["original"] == pin(data), "Not the publication-day control")
    hypothesis = reconstruct(bar, basic, as_of=now)
    changed = detached(bar, basic, hypothesis, as_of=now)
    require(changed == row["proposed"], "Different delayed values")
    amended = dict(data, daily_basic=[changed if r is basic else r for r in data["daily_basic"]])
    current, a = normalize_session(day, symbols, active, data)
    updated, b = normalize_session(day, symbols, active, amended)
    check, c = normalize_session(day, symbols, active, {k: v[::-1] for k, v in amended.items()})
    issue, name = row["issue"], row["symbol"]
    index = symbols.index(name)
    require(active[index] and a == Counter(prior["old"]) and b == c and prior["original"] == pin(data),
            "Changed controls on the delayed session")
    audit(a, b, issue)
    compare(updated, check, index, ())
    return compare(current, updated, index, TARGETS[issue])


def uses(age, fields):
    """Only current capitalizations and the historical turnover appear in the specified monthly inputs."""
    require(type(age) is int and 0 <= age < 250 and set(fields) <= {"turnover", "float_mcap", "total_mcap"},
            "Wrong field family or age")
    return dict(long_turnover="turnover" in fields, short_turnover="turnover" in fields and age < 20,
                current_float="float_mcap" in fields and age == 0, current_total="total_mcap" in fields and age == 0)


def inspect(base, *, copies=None, sessions=None):
    docs = load(base / ROOT / "indicator-copies", COPIES) if copies is None else copies
    local = load(base / ROOT / "indicator-sessions", LOCAL) if sessions is None else sessions
    require(pin(docs) == COPIES and pin(local) == LOCAL and len(docs["unmodified"]) == 389,
            "Changed private copies")
    prior = {(r["symbol"], r["day"]): r for r in local["records"]}
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    positions = {d: i for i, d in enumerate(days)}
    cutoffs = [(i, days[i]) for i, slot in calendar_slots(days).items() if slot == "month_end"]
    symbols = [r["ts_code"] for r in names]
    starts, stops = listing_bounds(names, days)
    grouped = defaultdict(list)
    for item in docs["records"]:
        name, day = item["symbol"], item["day"]
        stock = prior[name, day]
        require(pin(item) == stock["source"] and item["direct"] == stock["direct"], "Different replay keys")
        calendar = applications(item, positions, cutoffs)
        i = positions[day]
        tables = ("daily", "daily_basic") if item["daily"] else DAILY
        data = {key: read(day, key) for key in tables}
        bar, basic = (single(data, k, name, day) for k in ("daily", "daily_basic"))
        require(item["bar"] == pin(bar) and item["before"] == basic, "Altered provider inputs")
        fields = stock["fields"]
        if not item["daily"]:
            fields = delayed_session(item, basic, bar, day, symbols, (starts <= i) & (i < stops), data, stock)
        require(set(fields) == TARGETS[item["issue"]], "Different normalized fields at later clock")
        for cut, age in calendar.items():
            proposed = reconstruct(bar, basic, as_of=cut)
            require(proposed and proposed.source.published < cut and proposed.source.issue == item["issue"] and
                    detached(bar, basic, proposed, as_of=cut) == item["proposed"], "Different month-end proposal")
            original = uses(age, stock["fields"])
            later = uses(age, fields)
            require(original == later and basic["turnover_rate"] == item["proposed"]["turnover_rate"],
                    "New input use due to a later disclosure")
            grouped[name, cut].append(dict(day=day, age=age, issue=item["issue"], prior=pin(stock),
                                          daily=stock["fields"], later=fields, changed=later, delayed=not item["daily"]))
    rows = [dict(symbol=k[0], cutoff=k[1], links=v) for k, v in sorted(grouped.items())]
    require(len(rows) == 31 and sum(len(r["links"]) for r in rows) == 2902 and
            sum(v["delayed"] for r in rows for v in r["links"]) == 16, "Missing links")
    return dict(host="server", inputs=SOURCES, cutoffs=[d for _, d in cutoffs],
                retained=pin(docs["unmodified"]), records=rows, **GUARDS)


def counts(rows):
    def describe(seq):
        links = [v for r in seq for v in r["links"]]
        changed = Counter(k for v in links for k, yes in v["changed"].items() if yes)
        months = Counter(k for r in seq for k in {k for v in r["links"] for k, yes in v["changed"].items() if yes})
        return dict(months=len(seq), links=len(links), short=sum(v["age"] < 20 for v in links),
                    later=sum(v["delayed"] for v in links), direct=sum(v["age"] == 0 for v in links),
                    extra_differences=sum(v["daily"] != v["later"] for v in links),
                    changed=changed, changed_months=months,
                    touched=sum(any(any(v["changed"].values()) for v in r["links"]) for r in seq))
    return {s: describe([r for r in rows if r["symbol"] == s]) for s in sorted({r["symbol"] for r in rows})}


def report(base=DEFAULT.parent, *, save=False):
    doc = inspect(base)
    require(pin(doc) == PROOF, "Changed calendar or resulting input changes")
    if save:
        require(persist(base / ROOT / "indicator-use", doc) == PROOF, "Different monthly review")
    return dict(proof=PROOF, counts=counts(doc["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
