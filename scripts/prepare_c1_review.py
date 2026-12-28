"""Build a private, development-only month-end input cache. No rankings, orders or returns."""
import sqlite3
from collections import Counter
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import numpy as np

from deepstock.data.cn_panel import DAILY
from deepstock.research.portfolio.adapters.cn import _join
from scripts.report_cn_activity_masks import masks
from scripts.report_cn_turnover_windows import DEFAULT, calendar, pinned_sessions, POSITIVE, ZERO, require
from scripts.report_cn_monthly_overlap import EXTRA, EVIDENCE, DEVELOPMENT, replay
from scripts.report_cn_comparative_alerts import amounts

ROOT = DEFAULT.parent
CACHE = ROOT / "c1-review-20261228"


def save(name, **fields):
    CACHE.mkdir(exist_ok=True, mode=0o700)
    path = CACHE / (name + ".npz")
    if not path.exists():
        with path.open("xb") as f:
            np.savez_compressed(f, **fields)
    else:
        with np.load(path, allow_pickle=False) as old:
            require(set(old.files) == fields.keys() and all(np.array_equal(old[k], v, equal_nan=True)
                                                           for k, v in fields.items()), "Cache mismatch")
    print(name, sha256(path.read_bytes()).hexdigest(), flush=True)


def market():
    days, axis, states, flags, _ = masks(ROOT)
    cuts, _, groups = calendar(days, axis, states)
    _, dates, names, read = pinned_sessions(DEFAULT)
    symbols = [a[0] for a in axis]
    require(dates == days and symbols == [n["ts_code"] for n in names], "Axis mismatch")
    master = set(symbols)
    rates = np.full(states.shape, np.nan)
    shape = groups["mature"].shape
    close, total, floating = (np.full(shape, np.nan) for _ in range(3))
    rows = {i: k for k, i in enumerate(cuts)}
    for i in range(cuts[0]-249, cuts[-1]+1):
        d = days[i]
        data = {k: [] for k in DAILY}
        data["daily_basic"] = read(d, "daily_basic")
        if i in rows:
            data["daily"] = read(d, "daily")
        src, _ = _join(d, data, master, Counter())
        for j in np.flatnonzero((states[i] == POSITIVE) | (states[i] == ZERO)):
            code = symbols[j]
            r = src["daily_basic"][code]
            rates[i, j] = r["turnover_rate"]
            if i in rows:
                k = rows[i]
                close[k, j] = src["daily"][code]["close"]
                total[k, j] = r["total_mv"]
                floating[k, j] = r["circ_mv"]
        if i % 500 == 0:
            print("session", i, flush=True)
    save("market", rates=rates, close=close, total=total, floating=floating)


def earnings():
    days, axis, states, _, _ = masks(ROOT)
    cuts, _, groups = calendar(days, axis, states)
    row = {days[i]: k for k, i in enumerate(cuts)}
    col = {a[0]: j for j, a in enumerate(axis)}
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA temp_store=MEMORY")
        audit = replay(db, DEFAULT, ROOT / EXTRA.name, ROOT / EVIDENCE.name, "development", False)
        require(audit["packet_sha256"] == DEVELOPMENT, "Changed fiscal replay")
        print("timeline verified", flush=True)
        values, _ = amounts(db, DEFAULT, ROOT / EXTRA.name)
        primary, supplement, restated = (np.full(groups["mature"].shape, np.nan) for _ in range(3))
        for c, cut, src, role, stamp, token, later, alt in db.execute(
                "SELECT c,cut,src,role,stamp,token,later_date,later_value FROM detail ORDER BY role='current' DESC"):
            require((not stamp or stamp < cut) and (not later or later < cut), "Look-ahead")
            i, j = row[cut], col[c]
            sign = -1 if role == "interim" else 1
            targets = [(primary, token)] if src == "1" else [
                (supplement, token), (restated, alt if role == "interim" and later and stamp and later >= stamp else token)]
            for a, key in targets:
                a[i, j] = (0 if role == "current" else a[i, j]) + sign * values.get(key, np.nan)
        require(np.isfinite(primary).sum() == 247445 and np.isfinite(supplement).sum() == 253480,
                "Fiscal coverage mismatch")
        save("income", primary=primary, supplement=supplement, restated=restated)


if __name__ == "__main__":
    market()
    earnings()
