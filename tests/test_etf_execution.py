"""Independent hand calculations for the opt-in whole-share ETF simulator."""
from dataclasses import replace
from decimal import Decimal as D

import numpy as np
import pandas as pd
import pytest

from deepstock.research.portfolio.costs import USCost
from deepstock.research.portfolio.etf_entitlements import Distribution
from deepstock.research.portfolio.etf_execution import Split, simulate_etfs
from deepstock.research.portfolio.execution import ExecConfig, simulate
from deepstock.research.portfolio.panel import Panel
from deepstock.research.portfolio.synthetic import ZeroCost

DATES = pd.bdate_range("2016-09-15", periods=12)
DAY = DATES.date
CFG = ExecConfig(1000, lot=1, max_retry_sessions=1, sizing_cost_buffer=0)


def panel(*, opening=None, ending=None, volume=1e7, adj=1.):
    names = pd.Index(["B", "A", "C"])
    close = np.tile([50., 100., 10.], (len(DATES), 1))
    if ending:
        for i, values in ending.items():
            close[i] = values
    raw = close.copy()
    if opening:
        for i, values in opening.items():
            raw[i] = values
    empty = pd.Series(pd.NaT, index=names)
    return Panel(DATES, names, dict(open=raw, close=close, adj=np.full_like(close, adj),
                                  volume=np.full_like(close, volume), amount=close * volume),
                 empty, empty, pd.Series("ETF", index=names), {"market": "US"})


A = np.array([0., 1., 0.])
B = np.array([1., 0., 0.])


def run(p, targets=None, model=None, end=8, **kwargs):
    return simulate_etfs(p, targets or [(0, A)], CFG, model or ZeroCost(), end=end, **kwargs)


def test_cash_ex_date_sale_prior_shares_and_no_spending_of_claim():
    bars = panel(opening={2: [50, 99, 10]})
    dividends = tuple(Distribution(s, DAY[2], DAY[4], D(1)) for s in ("A", "B"))
    r = run(bars, [(0, A), (1, B)], actions=dividends)
    assert list(r.account.trades.shares) == [10, 10, 19, 19]
    assert list(r.account.trades.symbol) == ["A", "A", "B", "B"]
    assert r.account.blocked.shares.tolist() == [1]
    assert r.receivables.iloc[2:5].tolist() == [10, 10, 10]
    assert r.account.cash.iloc[2:6].tolist() == [40, 40, 40, 50]
    assert r.boundaries.tolist() == [1000, 1000, 1000]
    assert r.transfers[0]["date"] == DAY[5]
    assert len(r.transfers) == 1


def test_child_is_valued_from_ex_date_and_fraction_is_removed_once():
    action = Distribution("A", DAY[2], DAY[4], D("0.139146"), "C")
    prices = panel(opening={5: [50, 100, 12], 7: [50, 100, 11]})
    for unit_price, sale, price in [(0, 5, 12), (100, 5, 12), (0, 7, 11)]:
        r = run(prices, actions=(action,), child_exits={"C": DAY[sale]},
                fraction_prices={"C": D(unit_price)})
        assert r.receivables.iloc[2] == pytest.approx(13.9146)
        assert r.receivables.iloc[5] == 0
        assert r.account.trades.reason.tolist() == ["rebalance", "child", "liquidation"]
        assert r.account.trades.shares.tolist() == [10, 1, 10]
        assert r.account.trades.date.iloc[1] == DAY[sale]
        assert r.account.cash.iloc[-1] == pytest.approx(1000 + price + unit_price * .39146)
        assert len(r.transfers) == 1 and r.transfers[0]["fractions"] == {"C": "0.391460"}
    with pytest.raises(ValueError, match="outstanding"):
        run(prices, actions=(action,), child_exits={"C": DAY[5]})
    with pytest.raises(ValueError, match="disposition"):
        run(prices, actions=(action,), child_exits={"C": DAY[4]})
    with pytest.raises(ValueError, match="direct allocation"):
        run(prices, [(0, 1 - A - B)], child_exits={"C": DAY[5]})


def test_split_crosses_entry_and_exit_without_adjustment_double_count():
    prices = panel(opening={1: [50, 50, 10], 2: [50, 25, 10]}, ending={1: [50, 50, 10]})
    r = run(prices, [(0, A), (1, B)], splits=(Split("A", DAY[1], 2), Split("A", DAY[2], 2)))
    assert r.account.trades.shares.tolist() == [20, 40, 20, 20]
    assert r.boundaries.tolist() == [1000] * 3
    with pytest.raises(ValueError, match="integer"):
        Split("A", DAY[1], .5)
    with pytest.raises(ValueError, match="conflicting"):
        run(prices, actions=(Distribution("A", DAY[2], DAY[3], D("1")),),
            splits=(Split("A", DAY[2], 2),))


def test_costs_paid_both_ways_and_final_close_is_invisible():
    prices = panel(opening={8: [50, 102, 10]}, ending={8: [50, 900, 10]})
    r = run(prices, model=USCost())
    assert r.account.trades.shares.tolist() == [9, 9]
    buy = 1 + .90
    sell = 1 + .918 + 918 * .0000278 + 9 * .000166
    assert r.account.cash.iloc[-1] == pytest.approx(1000 + 18 - buy - sell)
    assert r.periods().iloc[0] == pytest.approx((18 - buy - sell) / 1000)
    assert not r.account.holdings[DATES[8]]
    assert r.account.trades.reason.tolist() == ["rebalance", "liquidation"]


def test_old_and_new_paths_agree_without_distributions_and_fully_fundable():
    prices = panel(opening={1: [48, 95, 10], 4: [48, 102, 10], 8: [51, 100, 10]})
    targets = [(0, .8 * A), (3, .8 * B)]
    current = run(prices, targets, USCost())
    old = simulate(prices, [*targets, (7, A * 0)], CFG, USCost(), end=8)
    np.testing.assert_allclose(old.nav, current.account.nav)
    np.testing.assert_allclose(old.cash, current.account.cash)


def test_cash_limited_buy_priority_and_no_lookahead_in_sizing():
    prices = panel(opening={1: [50, 110, 10]})
    result = run(prices, [(0, (A + B) / 2)])
    assert result.account.trades.symbol.tolist()[:2] == ["A", "B"]
    assert result.account.trades.shares.tolist()[:2] == [5, 9]
    assert result.account.cash.min() == 0
    # A cheaper opening price cannot increase the submitted size.
    assert run(panel(opening={1: [50, 25, 10]})).account.trades.shares.iloc[0] == 10


def test_terminal_claim_capacity_and_invalid_inputs_fail_closed():
    with pytest.raises(ValueError, match="outstanding"):
        run(panel(), actions=(Distribution("A", DAY[2], DAY[8], D(1)),))
    with pytest.raises(ValueError, match="volume cap"):
        run(panel(volume=999))
    with pytest.raises(ValueError, match="quote"):
        run(panel(opening={1: [50, np.nan, 10]}))
    with pytest.raises(ValueError, match="US whole-share"):
        simulate_etfs(panel(), [(0, A)], replace(CFG, fractional=True), USCost(), end=8)
    with pytest.raises(ValueError, match="Invalid target"):
        run(panel(), [(0, A + B)])
    with pytest.raises(ValueError, match="separate exit"):
        run(panel(), [(7, A)])
