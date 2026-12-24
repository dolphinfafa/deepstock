from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.asof import AsOf, Fundamentals
from deepstock.research.portfolio.fundamentals import EARNINGS_TTM
from deepstock.research.portfolio.panel import Panel
from deepstock.strategies.cn.monthly_c1 import snapshot, validation_plan
from scripts.validate_cn_monthly_controls import fixture


def sample():
    names = pd.Index([f"{600000 + i}.SH" for i in range(10)])
    dates = pd.bdate_range("2017-01-03", periods=260)
    x = np.ones((len(dates), len(names)))
    f = {"open": x * 10, "close": x * 10, "amount": x * 1e5, "volume": x * 1e4,
         "adj": x, "turnover": x * .02, "total_mcap": x * 1e8, "float_mcap": x * np.arange(1, 11) * 1e6,
         "st": np.zeros(x.shape, bool), "st_known": np.ones(x.shape, bool), "suspended": np.zeros(x.shape, bool)}
    f["turnover"][230:250, 9] = .01
    f["turnover"][240, 8] = np.nan
    f["close"][:, 7] = 25.01
    f["close"][:, 6] = 25
    f["st_known"][249, 5] = False
    f["st"][249, 4] = True
    panel = Panel(dates, names, f, pd.Series(pd.Timestamp("20080102"), index=names),
                  pd.Series(pd.NaT, index=names), pd.Series("main", index=names),
                  {"synthetic": True, "market": "CN"})
    rows = [{"symbol": name, "field": EARNINGS_TTM, "period_end": "2016-12-31",
             "announced_at": "2017-04-28 10:00:00", "value": 1e7} for name in names]
    rows.append({**rows[9], "announced_at": dates[249].replace(hour=15), "value": 2e7})
    return panel, Fundamentals(pd.DataFrame(rows))


def test_common_mask_excludes_unknown_st_missing_turnover_and_unaffordable_lot():
    panel, store = sample()
    snap = snapshot(AsOf(panel, 249, store))
    assert np.flatnonzero(snap.eligible).tolist() == [3, 6, 9]
    assert snap.ep[9] == .10
    assert snap.abnormal_turnover[9] == pytest.approx(.01 / ((230 * .02 + 20 * .01) / 250))
    assert snap.scores["ep_only"][snap.eligible].tolist() == [2, 2, 2]
    assert snap.scores["combined"][snap.eligible].tolist() == [3.5, 3.5, 5]
    assert all(np.isfinite(v).tolist() == snap.eligible.tolist() for v in snap.scores.values())
    assert not snapshot(AsOf(panel, 248, store)).eligible.any()
    assert snapshot(AsOf(panel, 250, store)).ep[9] == .20


def test_only_confirmed_halts_supply_zero_turnover_and_future_rows_cannot_change_ranks():
    panel, store = sample()
    f = {k: v.copy() for k, v in panel.fields.items()}
    for name in ("open", "close", "turnover"):
        f[name][240, 8] = np.nan
    unknown = snapshot(AsOf(replace(panel, fields=f), 249, store))
    assert not unknown.eligible[8]
    f["suspended"][240, 8] = True
    known = snapshot(AsOf(replace(panel, fields=f), 249, store))
    assert known.eligible[8]
    assert known.abnormal_turnover[8] == pytest.approx((19 / 20) / (249 / 250))
    f["turnover"][250:, :] = 1000000
    f["total_mcap"][250:, :] = 1
    future = snapshot(AsOf(replace(panel, fields=f), 249, store))
    np.testing.assert_equal(future.scores["combined"], known.scores["combined"])


def test_controls_cannot_open_real_or_sealed_inputs_and_cover_all_development_months():
    panel, store = fixture(size=50)
    plan = validation_plan(panel, store)
    assert len(plan.rows) == 108
    assert panel.dates[plan.rows[0]].strftime("%Y%m") == "201112"
    assert panel.dates[plan.rows[-1] + 1].strftime("%Y%m") == "202012"
    assert all(0 < selected.sum() <= 20 for selected in plan.selected.values())
    assert all(not (plan.selected[t] & ~plan.eligible[t]).any() for t in plan.rows)
    with pytest.raises(DataQualityError, match="synthetic"):
        validation_plan(replace(panel, manifest={"market": "CN"}), store)
    with pytest.raises(DataQualityError, match="holdout"):
        validation_plan(replace(panel, dates=panel.dates.shift(1)), store)
    with pytest.raises(DataQualityError, match="calendar"):
        validation_plan(replace(panel, dates=panel.dates.shift(-60)), store)
