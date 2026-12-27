"""Cache and verify the original development activity mask on its licensed host. No quote values."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil

import numpy as np

from scripts.report_cn_turnover_windows import (
    AREA, DAILY_PIN, DEFAULT, REGISTER, control_summary, evidence, pin, pinned_sessions, require, scan,
)


def checked(days, axis, states, flags):
    require(states.shape == flags.shape == (2674, 3086) and states.dtype == np.uint8 and flags.dtype == np.uint16,
            "Unexpected dimensions or types")
    require(pin(control_summary(days, axis, states, flags)) == DAILY_PIN, "Changed daily source")
    packet = evidence(days, axis, states, flags)
    require(pin(packet) == REGISTER, "Original activity window proof changed")
    return packet


def masks(base, *, rebuild=False, progress=False):
    target = base / AREA / "activity" / (DAILY_PIN + ".npz")
    if rebuild:
        days, axis, states, flags = scan(base, progress)
        checked(days, axis, states, flags)
        if not target.exists():
            require(shutil.disk_usage(base).free > 12 * 2**30 + 2**25, "Low disk reserve")
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                np.savez_compressed(out, states=states, flags=flags)
    _, days, names, _ = pinned_sessions(base / DEFAULT.name)
    axis = [[r["ts_code"], r["list_date"], r["delist_date"]] for r in names]
    with np.load(target, allow_pickle=False) as f:
        require(set(f.files) == {"states", "flags"}, "Wrong activity members")
        states, flags = f["states"], f["flags"]
    packet = checked(days, axis, states, flags)
    return days, axis, states, flags, packet


def report(base, *, rebuild=False, progress=False):
    _, _, _, _, packet = masks(base, rebuild=rebuild, progress=progress)
    return dict(proof=pin(packet), mask=pin(packet["daily"]), holdout_locked=True,
                strategy_input_approved=False, outcomes_examined=False, input_changes=0)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=DEFAULT.parent)
    cli.add_argument("--rebuild", action="store_true")
    cli.add_argument("--progress", action="store_true")
    args = cli.parse_args()
    print(json.dumps(report(**vars(args)), sort_keys=True))
