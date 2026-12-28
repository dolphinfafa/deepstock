"""Phase 3 scale acceptance. Windows, synthetic panel only, no artifacts or provider I/O."""
import ctypes
from ctypes import wintypes
import json
import os
from time import perf_counter

import numpy as np

from deepstock.research.portfolio import book, construct, costs, execution, nulls, synthetic, universe


def peak_bytes():
    class Memory(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
            (k, ctypes.c_size_t) for k in ("peak", "current", "pp", "p", "pn", "n", "pf", "peak_pf")
        ]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    read = ctypes.WinDLL("psapi", use_last_error=True).GetProcessMemoryInfo
    read.argtypes = (wintypes.HANDLE, ctypes.POINTER(Memory), wintypes.DWORD)
    mem = Memory()
    mem.cb = ctypes.sizeof(mem)
    if not read(kernel.GetCurrentProcess(), ctypes.byref(mem), mem.cb):
        raise ctypes.WinError(ctypes.get_last_error())
    return mem.peak


def main():
    if os.name != "nt":
        raise RuntimeError("Scale receipt requires Windows peak working set")
    start = perf_counter()
    panel = synthetic.make_panel(5500, 4032, seed=20261228, start="2010-01-04")
    rows = book.month_end_rows(panel.dates)
    rule = construct.BookRule(20)
    plan = book.build_targets(panel, synthetic.z_signal, [universe.Step("present", universe.present)],
                              rule, rows)
    account = execution.simulate(panel, plan.targets, execution.ExecConfig(1e6), costs.CNCost())
    if account.trades.empty or account.cash.min() < -1e-6 or not np.isfinite(account.nav).all():
        raise ValueError("Invalid synthetic execution")
    end = len(panel.dates) - 1
    draws = nulls.null_distribution(nulls.period_returns(panel, rows, end),
                                    [plan.eligible[t] for t in rows], panel.symbols,
                                    rule, 0.004, 1000, 20261228)
    peak, elapsed = peak_bytes(), perf_counter() - start
    passed = bool(0 < peak < 4_000_000_000 and elapsed < 600 and len(draws) == 1000
                  and np.isfinite(draws).all() and np.std(draws) > 0)
    print(json.dumps(dict(synthetic=True, shape=panel.shape, decisions=len(rows),
                          draws=len(draws), peak_working_set_bytes=peak,
                          seconds=round(elapsed, 3), passed=passed)))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
