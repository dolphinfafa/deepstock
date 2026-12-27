"""Verify previous C1 page decisions and isolate only the unresolved duration and split revenue labels."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_statement_captions import ELIGIBLE, check
from scripts.cn_statement_units import SOURCE, check as original_units
from scripts.report_cn_statement_units import (
    BATCH, DEFAULT, EXTRA, FACES, LOCKS, POSITIONS, ROOT, SECTION, UNIT, describe, load, locations, physical, pin,
    read, require, scope_rows, verify,
)
from scripts.report_cn_unit_controls import READINGS


CAPTIONS = "caption-positions"


def records(base, host):
    earlier = load(base / ROOT / UNIT, READINGS[host])
    confirmed = verify(base, host, earlier)
    raw = {}
    for s in BATCH[host]:
        selection, proof, count, total = POSITIONS[s]
        inputs = load(base / ROOT / EXTRA, FACES[s])
        rows = inputs["records"]
        require((inputs["scope"], inputs["selection"], inputs["positions"]) == (s, selection, proof)
                and len(rows) == count and not raw.keys() & rows.keys() and sum(r["pages"] for r in rows.values()) == total
                and not inputs["provider_values_used"] and all(inputs[k] == v for k, v in LOCKS.items()),
                "Missing pages, changed primary evidence or host")
        raw.update(rows)
    require({p: v for p, v in raw.items() if v["status"] in SOURCE} == confirmed,
            "Different previous coordinates")
    return raw, earlier["records"]


def select(raw, earlier):
    selected = {}
    for p, r in raw.items():
        if r["status"] not in ELIGIBLE:
            continue
        unit = earlier.get(p)
        require((r["status"] == "period") == bool(unit) and "pair" not in r,
                "Different earlier exception or positive statement")
        if unit and unit["result"] in ("coarse", "exact", "allocation", "precision", "scale_conflict"):
            continue
        selected[p] = dict(scope=r["status"], earlier=pin(r), units=pin(unit) if unit else None)
    return selected


def verified(data, host, raw, prior):
    options = select(raw, prior)
    require(data["host"] == host and data["original"] == pin(raw) and data["units"] == READINGS[host]
            and data["options"] == pin(options) and data["records"].keys() == options.keys()
            and data["pages"] == sum(r["pages"] for r in raw.values()) and not data["provider_values_used"]
            and all(data[k] == v for k, v in LOCKS.items()), "Different earlier selection or pages")
    for p, entry in data["records"].items():
        if entry["result"] == "exact":
            require(entry["step_fen"] == entry["scale"] == 1 and entry["precision"] == 2
                    and any(entry[k] for k in ("embedded", "wrapped", "turned"))
                    and (not entry["embedded"] or raw[p]["period"].endswith("0930"))
                    and not any(entry["residual"]) and len(entry["printed"]) == 2, "Unverified precision")
        else:
            require("printed" not in entry or entry["result"] == "coarse", "An unresolved label leaked a value")
    return options


def inspect(base, host, folder, *, progress=False):
    raw, units = records(base, host)
    options = select(raw, units)
    examined, findings = set(), {}
    for s in BATCH[host]:
        source, coordinate, count, pages = POSITIONS[s]
        prior = load(base / ROOT / SECTION, coordinate)["records"]
        rows = dict(scope_rows(base, s, source))
        require(len(rows) == count and rows.keys() == prior.keys() and not rows.keys() & examined,
                "Changed scope keys")
        stores = locations(base, s)
        for path, r in rows.items():
            points = physical(path, r, stores, folder)
            period = r["period"]
            original = read(points, period)
            require(describe(r, points) == prior[path] and raw[path] == dict(original=r["original"], period=period,
                    pages=len(points), source=r["source"], positions=pin(prior[path]), **original),
                    "Different physical statement or earlier reading")
            if path in units:
                require(units[path] == original_units(points, period, original["status"]), "Different earlier unit")
            if path in options:
                findings[path] = check(points, period, original["status"])
            examined.add(path)
            if progress and not len(examined) % 200:
                print(json.dumps(dict(examined=len(examined), total=len(raw))), flush=True)
    require(examined == raw.keys(), "Missing original review")
    data = dict(host=host, original=pin(raw), units=READINGS[host], options=pin(options), records=findings,
                pages=sum(r["pages"] for r in raw.values()), provider_values_used=False, **LOCKS)
    verified(data, host, raw, units)
    return data, len(raw)


def report(base, host, folder, *, save=False, progress=False):
    data, files = inspect(base, host, folder, progress=progress)
    proof = pin(data)
    if save:
        require(persist(base / ROOT / CAPTIONS, data) == proof and load(base / ROOT / CAPTIONS, proof) == data,
                "Changed caption review")
    hits = [v for v in data["records"].values() if v["result"] == "exact"]
    return dict(proof=proof, host=host, files=files, pages=data["pages"], selected=len(data["records"]),
                results=Counter(r["result"] for r in data["records"].values()),
                mode={k: sum(v[k] for v in hits) for k in ("embedded", "wrapped", "turned")},
                preparer=sum(bool(v["issuer"]) for v in hits), provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(BATCH))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
