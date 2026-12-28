"""Synthetic-only execution checks for the five C1 designs. No private data or return reports."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from deepstock.research.portfolio import book, costs, execution
from deepstock.research.portfolio.asof import AsOf
from deepstock.research.portfolio.fundamentals import EARNINGS_TTM
from scripts.report_c1_materiality import POLICY, path, turnover, require
from scripts.validate_cn_monthly_controls import fixture


def controls():
    raw = Path("config/cn_monthly_c1_v2.json").read_bytes()
    require(sha256(raw).hexdigest() == POLICY, "Changed C1 policy")
    policy = json.loads(raw)
    panel, facts = fixture(500)
    require(panel.manifest.get("synthetic") and panel.dates[-1].year == 2020, "Synthetic development only")
    rows = book.month_end_rows(panel.dates, pd.Timestamp("2011-12-01"), pd.Timestamp("2020-12-31"))
    require(len(rows) == 108, "Wrong synthetic calendar")
    active = np.where(panel["suspended"], 3, 1)
    ratio = np.stack([turnover(panel["turnover"][i-249:i+1], active[i-249:i+1])[0] for i in rows])
    ep = np.stack([AsOf(panel, i, facts).fundamental(EARNINGS_TTM) for i in rows]) / panel["total_mcap"][rows]
    eligible = ~panel["st"][rows] & np.isfinite(panel["close"][rows])
    valid = np.isfinite(ratio) & np.isfinite(ep)
    fields = dict(strict=eligible, broad=eligible, fixed=valid, good=valid, ep=ep, ratio=ratio,
                  floating=panel["float_mcap"][rows], close=panel["close"][rows],
                  names=np.tile(panel.symbols.to_numpy(str), (len(rows), 1)))
    selections = path(fields, False, roles="ABCDE")
    counts = {}
    for key, selected in selections.items():
        size, _, cap = policy["portfolios"][key]
        require(np.all(selected.sum(1) == size), "Incorrect synthetic portfolio size")
        if cap:
            require(np.all(fields["close"][selected] <= cap), "Cap violated")
        targets = list(zip(rows, selected.astype(float)/size, strict=True))
        scenarios = [("base", 0), ("stress", 0)] if key != "E" else [
            ("base", policy["commission_min"]), ("stress", policy["commission_min"]), ("base", 0)]
        for tier, minimum in scenarios:
            cfg = execution.ExecConfig(200000, tier=tier, fractional=key != "E", persistent_exits=True,
                                        terminal_haircut=.3 if tier == "stress" else 0.)
            result = execution.simulate(panel, targets, cfg, costs.CNCost(policy["commission_rate"], minimum))
            trades = result.trades
            require(len(trades) and result.cash.min() >= -1e-6 and np.isfinite(result.nav).all(), "Bad execution")
            if key == "E":
                require((trades.loc[trades.side=="buy","shares"] % 100 == 0).all(), "Non-lot buy")
            counts[f"{key}-{tier}-{minimum}"] = dict(
                fills=len(trades), commission=round(float(trades.commission.sum()), 2))
    return counts


if __name__ == "__main__":
    print(json.dumps(controls(), sort_keys=True))
