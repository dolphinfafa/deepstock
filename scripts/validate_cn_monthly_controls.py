"""Synthetic C1 mechanics only. No data files, network, trial ledger or broker access."""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd

from deepstock.research.portfolio import synthetic
from deepstock.research.portfolio.asof import Fundamentals
from deepstock.research.portfolio.fundamentals import EARNINGS_TTM
from deepstock.research.portfolio.panel import Panel
from deepstock.strategies.cn.monthly_c1 import validate_controls


def fixture(size=240, seed=20261224):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2010-01-01", "2020-12-31")
    src = synthetic.make_panel(size, len(dates), seed=seed, start="2010-01-01",
                               gamma=0.0, price_range=(5., 14.), idio_vol=.20, market_vol=.12)
    f = dict(src.fields)
    f["total_mcap"] = src["close"] * rng.uniform(2e9, 4e9, size)
    f["float_mcap"] = f["total_mcap"] * rng.uniform(.25, .95, size)
    f["turnover"] = rng.lognormal(-4.0, .4, src.shape)
    f["st"] = rng.random(src.shape) < .02
    f["st_known"] = np.ones(src.shape, bool)
    f["suspended"] = rng.random(src.shape) < .005
    f["limit_known"] = ~f["suspended"]
    limit_draw = rng.random(src.shape)
    f["limit_up_open"] = (limit_draw < .01) & f["limit_known"]
    f["limit_down_open"] = (limit_draw > .99) & f["limit_known"]
    for name in ("open", "close", "amount", "volume", "turnover"):
        f[name] = np.where(f["suspended"], np.nan, f[name])
    panel = Panel(dates, src.symbols, f, src.list_date, src.delist_date, src.board,
                  {"market": "CN", "synthetic": True, "seed": seed})
    rows = [{"symbol": symbol, "field": EARNINGS_TTM, "period_end": f"{year}-12-31",
             "announced_at": f"{year + 1}-04-30 23:59:59", "value": rng.normal(1e9, 5e8)}
            for year in range(2009, 2020) for symbol in src.symbols]
    return panel, Fundamentals(pd.DataFrame(rows))


def main():
    start = time.monotonic()
    panel, fundamentals = fixture()
    print(json.dumps({"synthetic": True, "shape": panel.shape}), flush=True)
    summary = validate_controls(panel, fundamentals)
    print(json.dumps({**summary, "elapsed_seconds": round(time.monotonic() - start, 2)}), flush=True)


if __name__ == "__main__":
    main()
