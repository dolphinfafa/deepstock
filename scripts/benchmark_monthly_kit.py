"""Fixed-size, synthetic-only portfolio kit benchmark. No data reads or trial ledger."""
from __future__ import annotations

import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

from deepstock.research.portfolio import book, construct, costs, evaluate, execution, nulls, synthetic, universe


def peak_resident_bytes():
    if os.name == "nt":
        import ctypes as c
        from ctypes import wintypes as w

        class Counters(c.Structure):
            _fields_ = [("cb", w.DWORD), ("faults", w.DWORD), ("peak", c.c_size_t),
                        ("other", c.c_size_t * 7)]

        kernel = c.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = w.HANDLE
        query = c.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
        query.argtypes = [w.HANDLE, c.POINTER(Counters), w.DWORD]
        counters = Counters(cb=c.sizeof(Counters))
        if not query(kernel.GetCurrentProcess(), c.byref(counters), counters.cb):
            raise c.WinError(c.get_last_error())
        return counters.peak
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


def run(*, smoke=False):
    started = time.perf_counter()
    symbols, draws, end = (100, 3, "2005-06-30") if smoke else (5500, 1000, "2020-12-31")
    dates = pd.bdate_range("2005-01-03", end)
    panel = synthetic.make_panel(symbols, len(dates), start=dates[0], seed=20261224)
    if panel.manifest.get("synthetic") is not True or not dates.equals(panel.dates):
        raise ValueError("Require the fixed artificial calendar")
    built = time.perf_counter()
    rows = book.month_end_rows(panel.dates)
    rule = construct.BookRule(n=20, exit_rank=40)
    steps = [universe.Step("present", universe.present), universe.Step("lot", universe.lot_affordable(10000))]
    plan = book.build_targets(panel, synthetic.z_signal, steps, rule, rows)
    simulation = execution.simulate(panel, plan.targets, execution.ExecConfig(200000), costs.CNCost())
    benchmark = evaluate.equal_weight_benchmark(panel, plan.eligible, len(dates) - 1)
    if (len(rows) != (5 if smoke else 191) or not simulation.nav.index[1:].equals(benchmark.index)
            or not np.isfinite(simulation.nav).all() or (simulation.cash < -1e-6).any()
            or not np.isfinite(benchmark).all() or simulation.trades.empty):
        raise ValueError("Incomplete monthly simulation")
    simulated = time.perf_counter()
    eligible = [plan.eligible[t] for t in rows]
    periods = nulls.period_returns(panel, rows, len(dates) - 1)
    # Convert the symbol axis once. Each draw uses the original tie and buffer rules.
    distribution = nulls.null_distribution(periods, eligible, panel.symbols.to_numpy(dtype=str), rule,
                                            cost_rate=.003, draws=draws, seed=20261224)
    if len(distribution) != draws or not np.isfinite(distribution).all() or not np.ptp(distribution):
        raise ValueError("Incomplete random controls")
    finished = time.perf_counter()
    peak = peak_resident_bytes()
    return {"synthetic": True, "smoke": smoke, "platform": sys.platform, "python": sys.version.split()[0],
            "symbols": symbols, "sessions": len(dates), "cells_per_field": len(dates) * symbols,
            "monthly_decisions": len(rows), "fills": len(simulation.trades), "fast_controls": draws,
            "build_seconds": round(built - started, 3), "simulation_seconds": round(simulated - built, 3),
            "fast_control_seconds": round(finished - simulated, 3), "total_seconds": round(finished - started, 3),
            "peak_resident_bytes": peak, "under_budget": finished - started < 600 and 0 < peak < 4_000_000_000,
            "real_returns_evaluated": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", help="Exercise a small fixture without timing acceptance")
    result = run(smoke=parser.parse_args().smoke)
    print(json.dumps(result))
    return 0 if result["smoke"] or result["under_budget"] else 5


if __name__ == "__main__":
    raise SystemExit(main())
