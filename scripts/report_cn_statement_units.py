"""Check the complete unit and duration exception register on the two original hosts with no supplier values."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

from scripts.audit_cn_statement_timeline import persist
from scripts.cn_statement_units import SOURCE, check
from scripts.report_cn_unshared_income import (
    DEFAULT, EXTRA, LOCKS, POSITIONS, ROOT, SECTION, describe, load, locations, physical, pin, read, require,
    scope_rows,
)


FACES = {
    "server": "697c9ea8e7ae6545df32a4ebc6a999f505f72f347576a06b19e6e72c1715eced",
    "previous": "c476dc5fed2c89bd485a47718749e2e5faecc06245100c1470efe1ce1c425039",
    "large": "d55619482e14fc1f35c1144b38ebc7db9b8acce2940d9b4b3c25dd9125548524",
    "additional": "c33e44e787ecdbc5c4ab6a05c5d33a4d92be47da017e754b1381543fd07557bd",
}
BATCH = {"server": ("server",), "quantitative": ("previous", "large", "additional")}
REPLAY = {"server": "2df3c69c98ad620f59f271d2c78f7f7eaf959f0e03e2f8f35c0bfc105b52a72c",
          "quantitative": "78a12bf411b78ef900a2189eca48fbe1e7cc2c2b2abc72a39d3ade05533f9354"}
UNIT = "unit-positions"


def selected(base, host):
    original, chosen = {}, {}
    for scope in BATCH[host]:
        selection, proof, count, total = POSITIONS[scope]
        packet = load(base / ROOT / EXTRA, FACES[scope])
        records = packet["records"]
        require(packet["scope"] == scope and packet["positions"] == proof and packet["selection"] == selection
                and not packet["provider_values_used"] and all(packet[k] == v for k, v in LOCKS.items())
                and len(records) == count and sum(r["pages"] for r in records.values()) == total
                and not records.keys() & original.keys(), "Changed original position reading")
        original.update(records)
        chosen[scope] = sorted(path for path, row in records.items() if row["status"] in SOURCE)
    selection = {p: original[p] for paths in chosen.values() for p in paths}
    history = Counter(r["status"] for r in selection.values())
    expected = {"period": 3} if host == "server" else {"period": 243, "currency": 71, "scaled": 293}
    require(history == expected, "Wrong initial vetoes")
    return chosen, selection


def verify(base, host, data):
    chosen, selection = selected(base, host)
    records = data["records"]
    require(data["host"] == host and records.keys() == selection.keys() and data["paths"] == pin(chosen)
            and data["earlier"] == pin(selection) and pin(records) == REPLAY[host]
            and not data["provider_values_used"] and all(data[k] == v for k, v in LOCKS.items()),
            "Unrelated units or saved records")
    for path, result in records.items():
        if result["result"] in ("coarse", "exact"):
            require(result["columns"] == (4 if selection[path]["period"].endswith("0930") else 2)
                    and (result["step_fen"] == 1) == (result["result"] == "exact")
                    and len(result["printed"]) == 2 and not any(result["residual"]), "Different reported precision")
        else:
            require("printed" not in result, "Unresolved position used as a field")
    return selection


def report(base, host, folder, *, save=False, progress=False):
    chosen, original = selected(base, host)
    entries = {}
    for scope, paths in chosen.items():
        key, proof, n, pages = POSITIONS[scope]
        inventory = load(base / ROOT / SECTION, proof)["records"]
        selected_rows = dict(scope_rows(base, scope, key))
        require(len(selected_rows) == n and inventory.keys() == selected_rows.keys(), "Different physical scope")
        stores = locations(base, scope)
        for path in paths:
            row = selected_rows[path]
            points = physical(path, row, stores, folder)
            period = row["period"]
            verdict = read(points, period)
            require(describe(row, points) == inventory[path] and dict(original=row["original"], period=period,
                    pages=len(points), source=row["source"], positions=pin(inventory[path]), **verdict)
                    == original[path], "Changed pages or prior exception")
            entries[path] = check(points, period, verdict["status"])
            if progress and not len(entries) % 100:
                print(json.dumps(dict(checked=len(entries), total=len(original))), flush=True)
    data = dict(host=host, paths=pin(chosen), earlier=pin(original), records=entries,
                provider_values_used=False, **LOCKS)
    verify(base, host, data)
    proof = pin(data)
    if save:
        require(persist(base / ROOT / UNIT, data) == proof and load(base / ROOT / UNIT, proof) == data,
                "Changed unit results")
    return dict(proof=proof, host=host, files=len(entries), results=Counter(v["result"] for v in entries.values()),
                found=Counter(v["scale"] for v in entries.values() if "scale" in v),
                step_fen=Counter(v["step_fen"] for v in entries.values() if "printed" in v),
                provider_values_used=False, **LOCKS)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("host", choices=sorted(BATCH))
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--folder", type=Path, required=True)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
