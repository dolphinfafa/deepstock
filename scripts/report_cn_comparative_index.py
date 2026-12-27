"""Build or look up the private C1 evidence index without changing any eligibility or strategy inputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from scripts.audit_cn_statement_timeline import persist
from scripts.capture_cn_comparative_documents import DEFAULT
from scripts.cn_comparative_index import (
    CONTROL, CURRENT, FROZEN, INDEX, JOINED, LOCKS, ROOT, inventory, load, pin, require, slices,
)
from scripts.cn_release_stream import day


REGISTER = "692b5bd020d7f269cb77e7c9ae860e3486d0b71c4e6caf06be8e0baae9cd0494"


def find(data, symbol, cutoff):
    require(re.fullmatch(r"[0-9]{6}\.(?:SH|SZ)", symbol) and day(cutoff) <= "20201130",
            "Select one original development symbol and cutoff")
    matched = [r for r in data["records"] if r["symbol"] == symbol and r["cutoff"] == cutoff]
    require(len(matched) == 1, "No unique historical observation")
    row, = matched
    paths = {p for entry in row["roles"].values() for p in entry["visible"]}
    paths.update(v["path"] for trial in row["variants"].values() for v in trial["affected"].values())
    require(paths <= data["documents"].keys(), "Missing private document reference")
    return dict(record=row, documents={p: data["documents"][p] for p in sorted(paths)},
                unaltered=[k for k in FROZEN if k not in row["variants"]], combined_supplements=False, **LOCKS)


def verify(data):
    require(data["original"] == CURRENT and data["joined"] == JOINED and data["controls"] == CONTROL
            and data["comparisons"] == {k: list(v) for k, v in FROZEN.items()}
            and not data["combined_supplements"] and all(data[k] == v for k, v in LOCKS.items()),
            "Wrong index basis or access")
    require(slices(data["records"], data["documents"]) == (data["groups"], data["residual"]),
            "Different totals from the private records")


def report(base, *, save=False, index=None, symbol=None, cutoff=None):
    if any(v is not None for v in (symbol, cutoff, index)):
        require(not save and symbol and cutoff and index == REGISTER, "Require the exact index and key")
        data = load(base / ROOT / INDEX, index)
        verify(data)
        return dict(proof=index, **find(data, symbol, cutoff))
    data = inventory(base)
    proof = pin(data)
    require(proof == REGISTER, "Changed replay or evidence key")
    if save:
        require(persist(base / ROOT / INDEX, data) == proof, "Different saved register")
        saved = load(base / ROOT / INDEX, proof)
        require(saved == data, "Index did not round-trip")
        verify(saved)
    return dict(proof=proof, **{k: v for k, v in data.items() if k not in ("records", "documents")})


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--save", action="store_true")
    cli.add_argument("--index")
    cli.add_argument("--symbol")
    cli.add_argument("--cutoff")
    print(json.dumps(report(**vars(cli.parse_args())), sort_keys=True))
