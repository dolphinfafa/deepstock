"""Freeze domestic opening disputes and immediate controls without inspecting any intraday data."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import json
from pathlib import Path

import numpy as np

from deepstock.data.cn_panel import DAILY
from deepstock.data.store import write_json
from deepstock.research.portfolio.adapters.cn import _join, exchange_symbol
from scripts.capture_cn_panel_inputs import DEFAULT
from scripts.report_cn_correction_evidence import pin
from scripts.report_cn_listing_gaps import SESSION_SHA, pinned_sessions
from scripts.report_cn_opening_checks import calendar_slots
from scripts.report_cn_panel_admission import listing_bounds
from scripts.report_cn_statement_evidence import require
from scripts.report_cn_status_crosscheck import CASES, trading_states

ACTIVITY = DEFAULT.with_name("cn-activity-evidence-20261226")
MAX_DAYS = 10
CONTROL = "79da1f308567adb4870654447391b8b08cbecc063633c956c80f63120e04f701"


def select(days, names, states, bands, slots):
    records = {}
    for i, j in zip(*np.where((states >= 4) | bands), strict=True):
        i, j = int(i), int(j)
        code = names[j]["ts_code"]
        day = days[i]
        orig = exchange_symbol(code, day)
        require((i, j) not in records and states[i, j] in (1, 4, 5, 6), "Repeated or unquoted target")
        prior = (i and states[i - 1, j] == 1 and not bands[i - 1, j]
                 and orig == exchange_symbol(code, days[i - 1]) and names[j]["list_date"] < day)
        records[i, j] = dict(symbol=orig, day=day, kind=CASES[states[i, j]], slot=slots.get(i, "other"),
                             band=bool(bands[i, j]), first=day == names[j]["list_date"],
                             prior=days[i - 1] if prior else None)
        if prior:
            require((i - 1, j) not in records and names[j]["list_date"] <= days[i - 1],
                    "Overlapping target or invalid control")
            records[i - 1, j] = dict(symbol=orig, day=days[i - 1], kind="control", paired=day)
    return records


def sequences(rows):
    """Avoid fetching any session outside the selected set, including gaps across codes."""
    groups = defaultdict(list)
    for r in rows:
        groups[r["symbol"]].append(r)
    out = []
    for code, entries in sorted(groups.items()):
        dates, end = [], None
        for r in sorted(entries, key=lambda x: x["session"]):
            index = r["session"]
            if dates and (index != end + 1 or len(dates) == MAX_DAYS):
                out.append([code, dates])
                dates = []
            require(end is None or end < index, "Repeated activity session")
            dates.append(date.fromisoformat(r["day"]).isoformat())
            end = index
        if dates:
            out.append([code, dates])
    require(len({(k, d) for k, dates in out for d in dates}) == len(rows), "Wrong request union")
    return out


def report(source):
    _, days, names, read = pinned_sessions(source)
    start, stop = listing_bounds(names, days)
    indices = np.arange(len(days))[:, None]
    live = (indices >= start) & (indices < stop)
    states, bands, gaps = trading_states(days, names, live, read)
    records = select(days, names, states, bands, calendar_slots(days))
    symbols = [n["ts_code"] for n in names]
    population = set(symbols)
    rows, previous = [], None
    for (i, j), row in sorted(records.items()):
        if i != previous:
            data = {k: read(days[i], k) if k == "daily" else [] for k in DAILY}
            info, _ = _join(days[i], data, population, Counter())
            previous = i
        matches = info["daily"][symbols[j]]
        volume = Decimal(str(matches["vol"])) * 100
        require(volume.is_finite() and volume > 0 and row["day"] == matches["trade_date"],
                "Nonpositive or unaligned daily control")
        rows.append(dict(row, session=i, daily_shares=str(volume.normalize())))
    summary = Counter(r["kind"] for r in rows)
    summary["band"] = sum(r.get("band", False) for r in rows)
    summary["first"] = sum(r.get("first", False) for r in rows)
    summary["target"] = len(rows) - summary["control"]
    require(summary["band"] == 395 and summary["halt_quote_conflict"] == 2011 and
            summary["unknown_halt_timing"] == 101 and summary["delayed_open"] == 878 and len(gaps) == 2112,
            "Changed control population")
    return dict(rows=rows, groups=sequences(rows), counts=dict(summary), base=SESSION_SHA,
                strategy_input_approved=False, outcomes_examined=False, holdout_locked=True)


def read_plan(directory):
    path = directory / ("control-" + CONTROL + ".json")
    data = json.loads(path.read_bytes())
    require(pin(data) == CONTROL and data["base"] == SESSION_SHA and not data["strategy_input_approved"]
            and data["groups"] == sequences(data["rows"]), "Unreviewed activity control set")
    return data


def main(source, target, save):
    require(source.resolve() != target.resolve() and source.resolve() not in target.resolve().parents,
            "Separate control evidence required")
    data = report(source)
    require(pin(data) == CONTROL, "Changed activity control plan")
    if save:
        path = target / ("control-" + CONTROL + ".json")
        if not path.exists():
            write_json(path, data)
        require(read_plan(target) == data, "Activity output changed")
    return dict(counts=data["counts"], requests=len(data["groups"]), plan=CONTROL,
                holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--source", type=Path, default=DEFAULT)
    cli.add_argument("--target", type=Path, default=ACTIVITY)
    cli.add_argument("--save", action="store_true")
    args = cli.parse_args()
    print(json.dumps(main(args.source, args.target, args.save), sort_keys=True))
