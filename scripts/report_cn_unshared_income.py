"""Verify every frozen physical interval for the unshared-column audit before comparing any supplied value."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_unshared_income import read
from scripts.report_cn_unshared_geometry import (
    DEFAULT, LOCKS, ROOT, SECTION, describe, load, locations, physical, pin, require, scope_rows,
)


POSITIONS = {
    "server": ["aa938e888ac4dbc72a9da9f79480506f58deeb6abe682c2bd125a9c68a5e6f94",
               "52e1faeea2e0350a8fe1d94c6e95855213ffba78e3be96c096c64d033f564ad9", 23, 49],
    "previous": ["200347da7ec2bf2f14aadf314280e8b3c2ba3e071e7e378e0dad8ba6e39a389d",
                 "45b0abd2eb7bba6d8962776ca331c19bb58c150f2ffe6d03d4bd07fbfc3c71e4", 47, 96],
    "large": ["5aaf37dd115adc7685680d49e4a18d3bd31f811e7130276a13bfb74c28feba83",
              "9b0c6aec8ef257b41e46bba203d558cba19c45ca31f6b8bd81dc138732a442f6", 0, 0],
    "additional": ["8df736da3c85956347d775ab84b9c24a82f88d22f15df73e66ab7247896af2b9",
                   "bd57632cdf7e32b6ea0a0f8c70b6d8049ac5db24072a93e3fab0eef814ffea88", 1496, 3144],
}
EXTRA = "unshared-statements"
FIRST = {
    "server": "1350f846d5446531df24624827e8e80e7cb94417dd5fc4a1d3b4705b6785044e",
    "previous": "3da8b193db141a97969291acc191953f43ecfe81e5bcbcc06da1fedd37493f5e",
    "large": "d55619482e14fc1f35c1144b38ebc7db9b8acce2940d9b4b3c25dd9125548524",
    "additional": "7060beb606f18597fadd5c8da15eaf9a642bbe482659c7268d578c0599462ed7",
}


def totals(records):
    ok = [r for r in records.values() if r["status"] == "matched"]
    return dict(files=len(records), pages=sum(v["pages"] for v in records.values()),
                results=Counter(v["status"] for v in records.values()),
                by_reader=[Counter(v["readings"][i] for v in records.values()) for i in range(2)],
                matched=len(ok), dates=Counter(v["period"][4:] for v in ok),
                page_count=Counter(v["page"] - v["title"] + 1 for v in ok))


def report(base, scope, folder, *, save=False, progress=False):
    key, proof, count, pages = POSITIONS[scope]
    inventory = load(base / ROOT / SECTION, proof)
    sources, stores = inventory["records"], locations(base, scope)
    selected = scope_rows(base, scope, key)
    require(inventory["scope"] == scope and inventory["selection"] == key and not inventory["provider_values_used"]
            and inventory["parts"] == 1 and inventory["part"] == 0 and not inventory["input_changes"]
            and len(selected) == len(sources) == count and set(sources) == {p for p, v in selected},
            "Changed positions or incomplete coverage")
    findings = {}
    for i, (path, record) in enumerate(selected, 1):
        points = physical(path, record, stores, folder)
        require(describe(record, points) == sources[path], "Changed original position")
        findings[path] = dict(original=record["original"], period=record["period"], pages=len(points),
                              source=record["source"], positions=pin(sources[path]), **read(points, record["period"]))
        if progress and (i == 1 or not i % 100 or i == count):
            print(json.dumps(dict(scope=scope, complete=i, total=count)), flush=True)
    data = dict(scope=scope, positions=proof, selection=key, records=findings, provider_values_used=False, **LOCKS)
    prior = {p: {k: x for k, x in v.items() if k != "issuer"} for p, v in findings.items()}
    require(pin(dict(data, records=prior)) == FIRST[scope], "Changed pre-existing statement readings")
    summary = totals(findings)
    summary["prepared"] = sum(bool(r.get("issuer")) for r in findings.values())
    require(summary["pages"] == pages, "Lost intermediate page")
    checksum = pin(data)
    if save:
        require(persist(base / ROOT / EXTRA, data) == checksum and load(base / ROOT / EXTRA, checksum) == data,
                "Different positions")
    return dict(scope=scope, proof=checksum, provider_values_used=False, **summary, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("scope", choices=sorted(POSITIONS))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--progress", action="store_true")
    cli.add_argument("--save", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
