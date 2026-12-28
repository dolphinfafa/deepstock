"""Offline compatibility with the previously evaluated Massive Defensive archive only."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from deepstock.data.store import digest, read_clean_csv
from deepstock.research.portfolio import book, execution, synthetic
from deepstock.research.portfolio.panel import Panel
from deepstock.strategies.us.backtest import run_backtest
from deepstock.strategies.us.defensive import frozen_defensive_config, config_hash


ARCHIVE = Path("artifacts/data/massive_adjusted_daily.csv")
VERSION = "5b25922fd768cbdb5e94076b977d9ca0845986c0e05f26ee1c424d1d1f39aba6"


def check(prices):
    """Reconstruct legacy constant daily weights from the actual month-end targets."""
    cfg = frozen_defensive_config()
    reference = run_backtest(prices, cfg)
    prices = prices.loc[:, list(cfg.symbols)]
    closes = prices.to_numpy()
    # Legacy inputs have no open. Their return starts at the prior close.
    previous = np.vstack([closes[:1], closes[:-1]])
    fields = dict(open=previous, close=closes, adj=np.ones_like(closes),
                  volume=np.full_like(closes, 1e10), amount=previous * 1e10)
    empty = pd.Series(pd.NaT, index=prices.columns)
    panel = Panel(prices.index, prices.columns, fields, empty, empty,
                  pd.Series("compatibility", index=prices.columns),
                  {"synthetic_opens": True, "market": "US"})
    rows = set(book.month_end_rows(panel.dates)) | {0}
    targets = []
    for t in range(len(prices) - 1):
        if t in rows:
            weights = reference.target_weights.iloc[t].to_numpy()
        targets.append((t, weights.copy()))
    sim = execution.simulate(panel, targets, execution.ExecConfig(
        100000., lot=1, fractional=True, sizing_cost_buffer=0.), synthetic.ZeroCost())
    # Fees in the original report are charged on changes in target weights only.
    effective = np.vstack([np.zeros(len(cfg.symbols)), [w for _, w in targets]])
    charges = np.abs(np.diff(effective, axis=0, prepend=effective[:1])).sum(axis=1)
    net = sim.nav.pct_change(fill_method=None).fillna(0).to_numpy() - charges * cfg.transaction_cost_bps / 1e4
    daily_error = max(abs(net - reference.daily.portfolio_net_return.to_numpy()))
    gap = abs(float(np.prod(1. + net) - 1) - reference.summary["total_return"])
    return dict(sessions=len(prices), monthly_decisions=len(rows - {0}), config=config_hash(cfg),
                max_day_error=float(daily_error), total_gap_pp=100 * gap,
                passed=bool(gap <= .005 and daily_error < 1e-9))


def main():
    if digest(ARCHIVE) != "8fa8a3292762fa1d6006ebe48385e43b7392dc07125e95af94238f6029d76db4":
        raise ValueError("Unexpected Massive input")
    frame = read_clean_csv(ARCHIVE, version=VERSION, parse_dates=["date"])
    prices = frame.pivot(index="date", columns="symbol", values="adjusted_close").sort_index()
    if prices.shape != (1254, 7):
        raise ValueError("Incomplete legacy archive")
    receipt = check(prices)
    print(json.dumps(dict(version=VERSION, **receipt)))
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
