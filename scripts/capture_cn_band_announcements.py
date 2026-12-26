"""Capture only pinned public implementation and correction notices, preserving receipt identities."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx

from deepstock.data.store import write_json
from scripts.capture_cn_listing_notices import DEFAULT, pin, receipt, require, valid

FOLDER = "cn-band-announcements-20261227"
SOURCES = "a78d607e298e692a997a0e9ee5a403a555e35c1eca813ec4f3e5d5a5f0a50539"
ARCHIVE = "26cf58c6a72dfc9e13f7ed98fea9fdb664c0312b2857a6ef2d5c2cf4dc40882f"


def collect(base, *, fetch=False, progress=False):
    root = base / FOLDER
    idx = json.loads((root / "subjects.json").read_bytes())
    require(len(idx) == len({valid(k, v, "pdf") for k, v in idx.items()}) == 73 and pin(idx) == SOURCES,
            "Wrong distribution notices")
    target = root / "verified.json"
    files = {}
    size = 0
    with httpx.Client(follow_redirects=False) as client:
        http = client if fetch and not target.exists() else None
        for i, (name, fields) in enumerate(sorted(idx.items()), 1):
            file, version = receipt(root, name, fields, "pdf", http, (32 * 2**20) - size)
            size += file.stat().st_size
            files[name] = version
            if progress and (i == 1 or i % 10 == 0):
                print(json.dumps(dict(documents=i, size=size)), flush=True)
    out = dict(subjects=SOURCES, documents=len(files), bytes=size, versions=pin(files),
               holdout_locked=True, strategy_input_approved=False, outcomes_examined=False)
    require(ARCHIVE == out["versions"], "Changed action notices")
    packet = dict(out, records=files)
    if fetch and not target.exists():
        write_json(target, packet)
    require(json.loads(target.read_bytes()) == packet, "Changed public disclosure archive")
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--progress", action="store_true")
    print(json.dumps(collect(**vars(cli.parse_args())), sort_keys=True))
