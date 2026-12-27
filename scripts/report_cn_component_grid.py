"""Rebuild the complete month-end evidence grid. Keep later retry flags outside each cutoff record."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import shutil

import numpy as np

from scripts import report_cn_monthly_overlap as monthly
from scripts.audit_cn_statement_timeline import persist
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_dated_repairs import load
from scripts.report_cn_turnover_suspensions import SAFETY
from scripts.report_cn_turnover_windows import (
    ABSENT, AREA, BASIC, DAILY_PIN, DEFAULT, HALT, POSITIVE, REGISTER, WITHHELD, ZERO,
    calendar, pin, require,
)

ORIGINAL = "3062b0887f8b8878e7919a319e84a792c755f416a69c765e9fd41d1c36ba7952"
GRID = "d8692e0c98f42c64150b8cffc671a90ddd3183276b80855f4f83731f7db89e47"
POPULATION = "6bf18e091eaf73124ea7a6c436985a9329eb20dfc3d53c7993ec282e50ffa965"
STATES = {1: {POSITIVE, ZERO, BASIC}, 2: {HALT}, 3: {ABSENT}}


def boundary(kind, status, withheld, band, risk):
    require(kind in range(1, 7) and risk in (0, 1, 2) and band in (0, 1)
            and status in STATES[1 if kind > 3 else kind]
            and (kind >= 4) == withheld and not (band and kind in (2, 3)), "Conflicting session evidence")
    return [kind, status, band, risk]


def build(base, *, progress=False):
    require(shutil.disk_usage(base).free > 12 * 2**30 + 2**26, "Insufficient reserve")
    amounts = monthly.finance(base)
    if progress:
        print("fiscal", len(amounts), flush=True)
    fields = monthly.calendar(base)
    verified = monthly.summarize(base, amounts, *fields, save=False)
    require(verified["evidence"] == ORIGINAL and verified["diagnostic_rows"] == 39003,
            "Source window fingerprint changed")
    if progress:
        print("window grid", verified["evidence"], flush=True)
    original_days, names, risk, condition, bands, _ = fields
    days, axis, states, flags, _ = masks(base)
    require(original_days == days and [[r["ts_code"], r["list_date"], r["delist_date"]] for r in names] == axis,
            "Different listing axis")
    cuts, _, groups = calendar(days, axis, states)
    mature, _, _ = monthly.windows(days, [k[0] for k in axis], [date.fromisoformat(v[1]) for v in axis],
                                   risk, condition, bands)
    require(list(mature) == cuts.tolist() and all(np.array_equal(mature[t], np.flatnonzero(groups["mature"][i]))
                                                  for i, t in enumerate(cuts)), "Wrong dated age grid")
    old = load(base / monthly.EXTRA.name / "overlap", ORIGINAL)
    marked = {(r[0], r[1]): r[2:] for r in old["rows"]}
    require(len(marked) == 39003, "Duplicate original observation")
    out, later = [], []
    for t, indices in mature.items():
        for j in indices:
            code = axis[j][0]
            key = (code, days[t])
            require(key in amounts, "Missing or repeated monthly record")
            fiscal, alert, selected = amounts.pop(key)
            tags = monthly.attributes(code, days, t, j, risk, condition, bands)
            row = marked.pop(key, None)
            if row is None:
                require(not tags and not selected and fiscal not in monthly.GAPS and alert == "none", "Unmarked issue")
                level = ""
            else:
                require(row[:2] == [fiscal, alert] and bool(row[2]) == selected and row[3] == sorted(tags),
                        "Wrong fiscal or session marker")
                level = row[2]
            opening = boundary(int(condition[t, j]), int(states[t, j]), bool(flags[t, j] & WITHHELD),
                               int(bands[t, j]), int(risk[t, j]))
            out.append([*key, fiscal, alert, level, *opening])
            other = sorted(r for r in tags if r.startswith("later_") or r == "off")
            if other:
                later.append([*key, other])
    require(not amounts and not marked and len(out) == 253720, "Different dated populations")
    return dict(original=ORIGINAL, daily=DAILY_PIN, activity=REGISTER, entries=out, subsequent=later,
                population=pin([[r[0], r[1]] for r in out]), **SAFETY)


def brief(packet):
    return dict(proof=pin(packet), population=packet["population"], rows=len(packet["entries"]),
                risk=Counter(str(r[-1]) for r in packet["entries"]),
                opening=Counter(str(r[5]) for r in packet["entries"]),
                observations_with_following_tags=len(packet["subsequent"]), **SAFETY)


def verify(packet):
    require(pin(packet) == GRID and packet["original"] == ORIGINAL and packet["population"] == POPULATION
            and packet["daily"] == DAILY_PIN and packet["activity"] == REGISTER and
            pin([[r[0], r[1]] for r in packet["entries"]]) == POPULATION, "Original development grid changed")
    return packet


def grid(base):
    return verify(load(base / AREA / "component_grid", GRID))


def report(base, *, rebuild=False, progress=False):
    if rebuild:
        source = verify(build(base, progress=progress))
        require(persist(base / AREA / "component_grid", source) == GRID, "Changed historical grid")
    return brief(grid(base))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--rebuild", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
