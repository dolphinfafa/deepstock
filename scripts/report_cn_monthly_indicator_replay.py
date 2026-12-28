"""Run unchanged mainland joins on full sessions with the original and proposed indicators."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np

from deepstock.research.portfolio.adapters.cn import DAILY, FLAGS, FLOATS, normalize_session
from deepstock.research.portfolio.adapters.cn_disclosures import WINDOWS, detached, reconstruct, source_for
from scripts.report_cn_listing_gaps import listing_bounds
from scripts.report_cn_monthly_indicator_reconstruction import (
    CALENDAR, DEFAULT, GUARDS, PROOF as COPIES, ROOT, SOURCES, load, persist,
    pin, pinned_sessions, require,
)


PROOF = "7a8dd330de722c199e8e434431ff1cb34188f918e206d0ed458a30c0d14b487d"
GAP = ("002563.SZ", "20140704")
TARGETS = {"restriction": {"float_mcap"}, "exercise": {"float_mcap", "total_mcap", "turnover"},
           "distribution": set(), "reclassification": set()}


def select(records, days):
    rows = {(r["symbol"], r["day"]): r for r in records}
    planned, controls = set(), set()
    for w in WINDOWS:
        i, j = days.index(w.first), days.index(w.last)
        require(i >= 2 and j+2 < len(days), "Insufficient adjacent history")
        planned.update((w.symbol, d) for d in days[i:j+1])
        controls.update((w.symbol, d) for d in days[i-2:i]+days[j+1:j+3])
    require(len(rows) == len(records) and rows.keys() == planned - {GAP}
            and all(source_for(s, d).issue == rows[s, d]["issue"] for s, d in rows),
            "Unreviewed session within a discrepancy window")
    for k in (controls - planned) | {GAP}:
        require(source_for(*k) is None, "Control overlaps an effective window")
        rows[k] = None
    return rows


def compare(old, new, index, expected):
    require(old.keys() == new.keys() == set(FLOATS + FLAGS), "Unexpected normalized fields")
    changes = []
    for k, a in old.items():
        b = new[k]
        require(a.shape == b.shape and a.dtype == b.dtype, "Changed normalized axis")
        mask = (a != b) & ~(np.isnan(a) & np.isnan(b))
        if np.any(mask):
            require(mask[index] and np.count_nonzero(mask) == 1, "Change outside the selected name")
            changes.append(k)
    require(set(changes) == set(expected), "Unplanned field changes")
    return sorted(changes)


def audit(current, revised, issue):
    expected = current.copy()
    if issue == "exercise":
        require(current["invalid_basic"] > 0, "Missing original indicator failure")
        expected["invalid_basic"] -= 1
    require(expected == revised, "Other session accounting changed")


def single(data, table, sym, day):
    rows = [row for row in data[table] if row["ts_code"] == sym]
    require(len(rows) == 1 and rows[0]["trade_date"] == day, "Wrong source observation")
    return rows[0]


def replay(sym, day, data, symbols, active, row):
    before = pin(data)
    j = symbols.index(sym)
    require(active[j], "Inactive issuer in a proposed window")
    base, old = normalize_session(day, symbols, active, data)
    changes = set()
    issue = None
    revised = data
    gap = (sym, day) == GAP
    direct = False
    if gap:
        require(row is None and base["suspended"][j] and base["turnover"][j] == 0
                and np.isnan(base["open"][j]) and not any(r["ts_code"] == sym for table in ("daily", "daily_basic")
                                                        for r in data[table]), "Changed internal suspension")
        status = "halt"
    else:
        bar, basic = single(data, "daily", sym, day), single(data, "daily_basic", sym, day)
        proposal = reconstruct(bar, basic, as_of=day)
        status = "adjacent"
        if row is None:
            require(proposal is None, "Application outside scope")
        else:
            direct = row["direct"]
            require((row["symbol"], row["day"]) == (sym, day) and row["bar"] == pin(bar)
                    and row["before"] == basic and (proposal is not None) == row["daily"],
                    "Original indicator or daily clock changed")
            status = "same_day"
            if proposal:
                issue = proposal.source.issue
                after = detached(bar, basic, proposal, as_of=day)
                require(issue == row["issue"] and after == row["proposed"], "Different proposal")
                changes = TARGETS[issue]
                status = issue
                revised = dict(data, daily_basic=[after if r is basic else r for r in data["daily_basic"]])
            else:
                require(day == row["statement"]["published"] < row["earliest_use"] and not direct,
                        "Missing prior observation")
    new, amended = normalize_session(day, symbols, active, revised)
    reverse, counters = normalize_session(day, symbols, active, {k: v[::-1] for k, v in revised.items()})
    diff = compare(base, new, j, changes)
    compare(new, reverse, j, ())
    audit(old, amended, issue)
    require(counters == amended and pin(data) == before, "Unstable joins or mutated session store")
    if issue is not None:
        require(new["float_mcap"][j] == after["circ_mv"]*10000
                and new["total_mcap"][j] == after["total_mv"]*10000
                and new["turnover"][j] == after["turnover_rate"]/100, "Unexpected conversion")
        if issue == "exercise":
            require(all(np.isnan(base[k][j]) for k in changes), "Expected original missing fields")
    return dict(symbol=sym, day=day, status=status, direct=direct, original=before, fields=diff,
                source=pin(row), old=dict(old), new=dict(amended), inputs=pin(revised["daily_basic"]))


def counts(records):
    return dict(status=Counter(r["status"] for r in records),
                changed=Counter(k for r in records for k in r["fields"]),
                cutoff=Counter(k for r in records if r["direct"] for k in r["fields"]),
                before=sum(r["old"].get("invalid_basic", 0) for r in records),
                after=sum(r["new"].get("invalid_basic", 0) for r in records),
                withheld=sum(r["new"].get("withheld_opens", 0) for r in records),
                active=sum(r["old"]["expected"] for r in records),
                quoted=sum(r["new"]["quoted"] for r in records))


def inspect(base, *, packet=None, progress=False):
    docs = load(base / ROOT / "indicator-copies", COPIES) if packet is None else packet
    require(pin(docs) == COPIES and docs["inputs"] == SOURCES and all(docs[k] == v for k, v in GUARDS.items()),
            "Unexpected indicator evidence")
    _, days, names, read = pinned_sessions(base / DEFAULT.name)
    symbols = [r["ts_code"] for r in names]
    starts, stops = listing_bounds(names, days)
    jobs = select(docs["records"], days)
    results = []
    for (sym, day), row in sorted(jobs.items()):
        i = days.index(day)
        data = {k: read(day, k) for k in DAILY}
        result = replay(sym, day, data, symbols, (starts <= i) & (i < stops), row)
        results.append(result)
        if progress and (len(results) <= 2 or len(results) % 50 == 0):
            print("Sessions", len(results), flush=True)
    require(len(results) == len({r["day"] for r in results}) == 285
            and sum(r["direct"] for r in results) == 13, "Unexpected validation scope")
    return dict(host="server", inputs=[COPIES, CALENDAR], records=results, **GUARDS)


def report(base=DEFAULT.parent, *, save=False):
    data = inspect(base)
    require(pin(data) == PROOF, "Changed session replay")
    if save:
        persist(base / ROOT / "indicator-sessions", data)
        require(pin(load(base / ROOT / "indicator-sessions", PROOF)) == PROOF, "Changed retained replay")
    return dict(proof=PROOF, counts=counts(data["records"]), **GUARDS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
