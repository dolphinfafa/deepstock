"""Phase 1 acceptance tests for the monthly portfolio research kit (synthetic data only).

1. Injected premium recovered without bias; no false positives without one.
2. Point-in-time: future rows and same-time announcements are refused.
3. Cost arithmetic: minimum commission, dated stamp duty, transfer fee, lots, blocked fills.
4. The random-portfolio null inherits the lot-rule price tilt.
Plus: fast path tracks the exact simulator, panel hashing, universe and construction rules.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
import pytest

from deepstock.research import stats
from deepstock.research.pit import LeakageError
from deepstock.research.portfolio import book, construct, costs, evaluate, execution, nulls, synthetic, universe
from deepstock.research.portfolio.asof import AsOf, Fundamentals
from deepstock.research.portfolio.panel import Panel, PanelError

RULE = construct.BookRule(n=20)
STEPS = [universe.Step("present", universe.present)]


def run_exact(panel, rule=RULE, signal=synthetic.z_signal, cost_model=None, capital=1e9, lot=1, steps=STEPS):
    rows = book.month_end_rows(panel.dates)[:-1]
    plan = book.build_targets(panel, signal, steps, rule, rows)
    end = len(panel.dates) - 1
    cfg = execution.ExecConfig(capital=capital, lot=lot, capacity_fraction=1.0)
    sim = execution.simulate(panel, plan.targets, cfg, cost_model or synthetic.ZeroCost(), end=end)
    bench = evaluate.equal_weight_benchmark(panel, plan.eligible, end)
    return plan, sim, bench, end


def truth_excess(panel, plan, gamma):
    """Expected annual excess implied by the generator: gamma * (mean z of book - mean z of universe)."""
    z = panel["z"]
    gaps = [float(z[t][plan.selected[t]].mean() - z[t][plan.eligible[t]].mean()) for t in plan.rows]
    return gamma * float(np.mean(gaps))


# ---------- 1. injected premium and false positives ----------

def test_injected_premium_is_recovered_without_bias():
    zs = []
    for seed in range(20):
        gamma = 0.03
        panel = synthetic.make_panel(200, 1008, gamma=gamma, seed=seed)
        plan, sim, bench, _ = run_exact(panel)
        summary = evaluate.summarise(sim.nav, bench)
        se = summary["excess_mean_annual"] / summary["excess_t_hac"]
        zs.append((summary["excess_mean_annual"] - truth_excess(panel, plan, gamma)) / se)
    zs = np.array(zs)
    assert abs(zs.mean()) < 0.5, zs
    assert 0.5 < zs.std(ddof=1) < 1.5, zs


def test_no_false_positives_without_a_premium():
    rejections, sims = 0, 600
    signal = synthetic.trailing_return_signal(60)
    for seed in range(sims):
        panel = synthetic.make_panel(120, 756, gamma=0.0, seed=10_000 + seed, persistence=0.5)
        rows = book.month_end_rows(panel.dates)[:-1]
        plan = book.build_targets(panel, signal, STEPS, construct.BookRule(n=15), rows)
        returns = nulls.period_returns(panel, plan.rows, len(panel.dates) - 1)
        fast = nulls.fast_path(returns, [plan.selected[t] for t in rows], [plan.eligible[t] for t in rows], 0.0, 15)
        test = stats.clustered_mean(fast["book"] - fast["benchmark"])
        rejections += abs(test.t) > 1.96
    rate = rejections / sims
    assert 0.035 <= rate <= 0.075, rate   # nominal 5%; small-sample t vs normal adds ~0.5pp


# ---------- 2. point-in-time ----------

def test_asof_refuses_future_rows_and_leaky_signals():
    panel = synthetic.make_panel(30, 120, seed=1)
    view = AsOf(panel, 50)
    assert view.history("close", 10).shape == (10, 30)
    with pytest.raises(LeakageError):
        view.row("close", offset=-1)
    with pytest.raises(LeakageError):
        view.at("close", 51)

    def leaky(v):
        return v.at("close", v.t + 1)
    with pytest.raises(LeakageError):
        book.build_targets(panel, leaky, STEPS, construct.BookRule(n=5), book.month_end_rows(panel.dates)[:-1])


def test_fundamentals_visible_only_after_announcement():
    table = pd.DataFrame([
        {"symbol": "A", "field": "np", "period_end": "2019-12-31", "announced_at": "2020-04-20 18:00", "value": 1.0},
        {"symbol": "A", "field": "np", "period_end": "2020-03-31", "announced_at": "2020-04-28 18:00", "value": 2.0},
        {"symbol": "A", "field": "np", "period_end": "2019-12-31", "announced_at": "2020-06-01 18:00", "value": 1.5},
    ])
    store = Fundamentals(table)
    assert store.as_of("np", pd.Timestamp("2020-04-20 18:00")).empty            # equal time is not before
    assert store.as_of("np", pd.Timestamp("2020-04-21")).loc["A"] == 1.0
    assert store.as_of("np", pd.Timestamp("2020-05-01")).loc["A"] == 2.0         # latest period wins
    assert store.as_of("np", pd.Timestamp("2020-07-01")).loc["A"] == 2.0         # restated older period doesn't override
    with pytest.raises(LeakageError):
        Fundamentals(table.assign(announced_at=[None, "2020-04-28", "2020-06-01"]))


def test_asof_rejects_negative_absolute_indexes_and_evening_filings():
    panel = synthetic.make_panel(3, 12, start="2024-01-02")
    with pytest.raises(LeakageError):
        AsOf(panel, 0).at("close", -1)
    with pytest.raises(LeakageError):
        AsOf(panel, 0, cutoff=pd.Timestamp("2024-01-03 09:00"))
    table = pd.DataFrame({"symbol": panel.symbols, "field": "income", "period_end": "2023-12-31",
                          "announced_at": ["2024-01-02 14:59", "2024-01-02 15:00", "2024-01-02 18:30"],
                          "value": [1., 2., 3.]})
    filings = Fundamentals(table)
    got = AsOf(panel, 0, filings).fundamental("income")
    assert got[0] == 1 and np.isnan(got[1:]).all()
    assert AsOf(panel, 1, filings).fundamental("income").tolist() == [1., 2., 3.]
    with pytest.raises(LeakageError):
        Fundamentals(pd.concat([table, table.iloc[:1].assign(value=4.)]))


def test_newer_blank_statement_cannot_resurrect_an_older_profit():
    table = pd.DataFrame({"symbol": "A", "field": "np", "period_end": ["2022-12-31", "2023-03-31"],
                          "announced_at": ["2023-04-01 15:01", "2023-04-15 15:01"], "value": [2., np.nan]})
    store = Fundamentals(table)
    assert np.isnan(store.as_of("np", pd.Timestamp("2023-05-01")).loc["A"])
    table.loc[0, "value"] = 9.
    assert store.as_of("np", pd.Timestamp("2023-04-15")).loc["A"] == 2.


def test_signal_cannot_modify_data_or_forge_month_end():
    panel = synthetic.make_panel(5, 50, start="2024-01-02")
    view = AsOf(panel, 5)
    with pytest.raises(ValueError):
        view.row("close")[0] = 20.
    with pytest.raises(TypeError):
        panel.fields["close"] = panel["open"]
    assert book.month_end_rows(panel.dates, end="2024-01-22") == []
    with pytest.raises(ValueError):
        book.build_targets(panel, synthetic.z_signal, STEPS, RULE, [10, 2])


# ---------- 3. cost arithmetic and execution rules ----------

def test_cn_costs_minimum_commission_and_dated_stamp_duty():
    cn = costs.CNCost()
    buy = cn.order_cost(costs.BUY, 1000, 10.0, "2023-08-25", symbol="600000.SH")
    assert buy.commission == 5.0 and buy.taxes == 0.0 and buy.fees == pytest.approx(0.1)
    assert buy.slippage == pytest.approx(10.0)
    assert cn.order_cost(costs.SELL, 1000, 10.0, "2023-08-25").taxes == pytest.approx(10.0)
    assert cn.order_cost(costs.SELL, 1000, 10.0, "2023-08-28").taxes == pytest.approx(5.0)
    assert cn.order_cost(costs.BUY, 1000, 10.0, "2008-09-18").taxes == pytest.approx(10.0)
    assert cn.order_cost(costs.BUY, 1000, 10.0, "2008-09-19").taxes == 0.0
    big = cn.order_cost(costs.BUY, 10000, 10.0, "2024-01-02")
    assert big.commission == pytest.approx(25.0)
    pre = cn.order_cost(costs.BUY, 1000, 10.0, "2014-06-03", symbol="600000.SH")
    assert pre.fees == pytest.approx(1.0)           # Shanghai 0.6/1000 shares, minimum CNY 1
    assert cn.order_cost(costs.BUY, 1000, 10.0, "2014-06-03", symbol="000001.SZ").fees == 0.0
    with pytest.raises(ValueError):
        cn.order_cost(costs.BUY, 100, 10.0, "2004-12-31")
    assert set(cn.provisional) == {"commission_rate", "commission_min"}


def test_us_costs_minimum_and_cap():
    us = costs.USCost()
    assert us.order_cost(costs.BUY, 10, 50.0).commission == 1.0
    assert us.order_cost(costs.BUY, 1000, 50.0).commission == pytest.approx(5.0)
    assert us.order_cost(costs.BUY, 300, 0.2).commission == pytest.approx(0.6)   # 1% cap
    assert us.order_cost(costs.SELL, 100, 50.0).fees > 0 and us.order_cost(costs.BUY, 100, 50.0).fees == 0


def test_lot_rounding():
    assert costs.lot_shares(10_000, 33.0, 100) == 300
    assert costs.lot_shares(10_000, 120.0, 100) == 0
    assert costs.lot_shares(10_000, 10.0, 100, cost_rate=0.003) == 900


def _tiny_panel(limit_up=None, open_nan=None, delist=None):
    dates = pd.bdate_range("2024-01-29", periods=8)
    symbols = pd.Index(["600000.SH", "600001.SH"])
    close = np.full((8, 2), 10.0)
    open_ = close.copy()
    if open_nan:
        for d, j in open_nan:
            open_[d, j] = np.nan
    flags = np.zeros((8, 2), dtype=bool)
    if limit_up:
        for d, j in limit_up:
            flags[d, j] = True
    fields = {"open": open_, "close": close, "adj": np.ones((8, 2)), "volume": np.full((8, 2), 1e7),
              "amount": np.full((8, 2), 1e8), "limit_up_open": flags}
    delist_date = pd.Series(pd.NaT, index=symbols, dtype="datetime64[ns]")
    if delist:
        delist_date.iloc[delist[1]] = dates[delist[0]]
    return Panel(dates, symbols, fields, pd.Series(pd.Timestamp("2010-01-04"), index=symbols), delist_date,
                 pd.Series("main", index=symbols))


def test_limit_up_buy_is_retried_and_logged():
    panel = _tiny_panel(limit_up=[(2, 0)])
    cfg = execution.ExecConfig(capital=100_000, lot=100)
    sim = execution.simulate(panel, [(1, np.array([0.5, 0.0]))], cfg, costs.CNCost())
    assert list(sim.blocked["reason"]) == ["limit_up"]
    buys = sim.trades[sim.trades["side"] == costs.BUY]
    assert len(buys) == 1 and buys["date"].iloc[0] == panel.dates[3] and buys["reason"].iloc[0] == "retry"
    assert buys["shares"].iloc[0] % 100 == 0 and buys["shares"].iloc[0] == 4900


def test_unfillable_order_is_dropped_after_retries():
    panel = _tiny_panel(open_nan=[(d, 1) for d in range(2, 8)])
    cfg = execution.ExecConfig(capital=100_000, lot=100, max_retry_sessions=3)
    sim = execution.simulate(panel, [(1, np.array([0.0, 0.5]))], cfg, costs.CNCost())
    assert sim.trades.empty
    assert list(sim.blocked["reason"]) == ["no_open", "no_open", "no_open", "dropped_after_retries"]


def test_partial_fills_expire_and_nonfinite_weights_are_refused():
    panel = _tiny_panel()
    cfg = execution.ExecConfig(capital=100_000, max_retry_sessions=2, capacity_fraction=0.00001)
    sim = execution.simulate(panel, [(1, np.array([0.5, 0.0]))], cfg, costs.CNCost())
    assert sim.trades["shares"].tolist() == [100., 100.]
    assert sim.blocked.iloc[-1]["reason"] == "dropped_after_retries"
    assert sim.blocked.iloc[-1]["shares"] == 4700
    with pytest.raises(ValueError):
        execution.simulate(panel, [(1, np.array([np.nan, 0.]))], cfg, costs.CNCost())
    with pytest.raises(ValueError):
        execution.ExecConfig(capital=100_000, lot=0)


def test_no_post_delisting_fills_or_terminal_future_quotes():
    panel = _tiny_panel(delist=(4, 0))
    close = panel["close"].copy()
    close[5:, 0] = 100.
    panel = Panel(panel.dates, panel.symbols, dict(panel.fields, close=close), panel.list_date,
                  panel.delist_date, panel.board)
    cfg = execution.ExecConfig(capital=100_000)
    terminal = execution.simulate(panel, [(1, np.array([0.5, 0.]))], cfg, costs.CNCost())
    assert terminal.trades.iloc[-1]["price"] == 10.
    late = execution.simulate(panel, [(4, np.array([0.5, 0.]))], cfg, costs.CNCost())
    assert late.trades.empty


def test_gate_fails_closed_when_cost_or_stress_evidence_is_missing():
    summary = {"excess_t_hac": 3., "excess_mean_annual": .04, "positive_year_share": .9}
    gate = {"excess_t_min": 2., "null_percentile_min": .95, "positive_year_share_min": .7,
            "gross_over_cost_multiple": 2., "require_stress": True}
    assert not evaluate.stage1_gate(summary, .99, gate)["passed"]
    summary["cost_drag_annual"] = {"total": .01}
    assert not evaluate.stage1_gate(summary, .99, gate)["passed"]
    assert evaluate.stage1_gate(summary, .99, gate, stress_summary=summary)["passed"]


def test_delisted_holding_closes_at_last_close_with_haircut():
    panel = _tiny_panel(delist=(4, 0))
    cfg = execution.ExecConfig(capital=100_000, lot=100, terminal_haircut=0.3)
    sim = execution.simulate(panel, [(1, np.array([0.5, 0.0]))], cfg, costs.CNCost())
    terminal = sim.trades[sim.trades["reason"] == "terminal"]
    assert len(terminal) == 1 and terminal["date"].iloc[0] == panel.dates[5]
    assert terminal["price"].iloc[0] == pytest.approx(7.0)


def test_cash_account_never_goes_negative_with_costs():
    panel = synthetic.make_panel(60, 300, seed=3)
    _, sim, _, _ = run_exact(panel, rule=construct.BookRule(n=10), cost_model=costs.CNCost(),
                             capital=200_000, lot=100)
    assert (sim.cash >= -1e-6).all()
    assert (sim.trades.loc[sim.trades["side"] == costs.BUY, "shares"] % 100 == 0).all()


# ---------- 4. constrained null ----------

def test_random_null_inherits_lot_rule_price_tilt():
    panel = synthetic.make_panel(300, 260, seed=5, price_range=(2.0, 200.0))
    steps = STEPS + [universe.Step("lot", universe.lot_affordable(10_000, lot=100, max_lot_share=0.25))]
    rows = book.month_end_rows(panel.dates)[:-1]
    plan = book.build_targets(panel, synthetic.z_signal, steps, RULE, rows)
    rng = np.random.default_rng(0)
    sel = nulls.random_selections([plan.eligible[t] for t in rows], panel.symbols, RULE, rng)
    close = panel["close"]
    null_price = np.mean([close[t][s].mean() for t, s in zip(rows, sel)])
    eligible_price = np.mean([close[t][plan.eligible[t]].mean() for t in rows])
    all_price = np.mean([np.nanmean(close[t]) for t in rows])
    assert all(close[t][s].max() <= 25.0 for t, s in zip(rows, sel))
    assert abs(null_price - eligible_price) / eligible_price < 0.1
    assert null_price < 0.5 * all_price


def test_null_percentile_ranks_a_real_premium_high():
    panel = synthetic.make_panel(200, 1008, gamma=0.10, seed=7)
    rows = book.month_end_rows(panel.dates)[:-1]
    plan = book.build_targets(panel, synthetic.z_signal, STEPS, RULE, rows)
    returns = nulls.period_returns(panel, rows, len(panel.dates) - 1)
    eligible = [plan.eligible[t] for t in rows]
    observed = nulls.fast_path(returns, [plan.selected[t] for t in rows], eligible, 0.003, RULE.n)["excess_mean"]
    null = nulls.null_distribution(returns, eligible, panel.symbols, RULE, 0.003, 200, seed=1)
    assert nulls.null_percentile(observed, null) >= 0.95
    assert abs(np.median(null)) < 0.005


# ---------- fast path vs exact, panel, universe, construction ----------

def test_fast_path_tracks_exact_simulator():
    panel = synthetic.make_panel(150, 756, gamma=0.05, seed=11)
    plan, sim, _, end = run_exact(panel)
    returns = nulls.period_returns(panel, plan.rows, end)
    fast = nulls.fast_path(returns, [plan.selected[t] for t in plan.rows], [plan.eligible[t] for t in plan.rows], 0.0, RULE.n)
    exact_total = sim.nav.iloc[-1] / sim.nav.iloc[0] - 1
    fast_total = float(np.prod(1 + fast["book"]) - 1)
    assert abs(math.log1p(exact_total) - math.log1p(fast_total)) < 0.02


def test_panel_roundtrip_and_hash_refusal(tmp_path):
    panel = synthetic.make_panel(10, 30, seed=2)
    manifest = panel.save(tmp_path / "p")
    loaded = Panel.load(tmp_path / "p")
    assert loaded.symbols.equals(panel.symbols) and np.allclose(loaded["close"], panel["close"])
    assert loaded.delist_date.isna().all() and manifest["shape"] == [30, 10]
    raw = bytearray((tmp_path / "p.npz").read_bytes())
    raw[-10] ^= 0xFF
    (tmp_path / "p.npz").write_bytes(bytes(raw))
    with pytest.raises(PanelError):
        Panel.load(tmp_path / "p")


def test_panel_validation():
    panel = synthetic.make_panel(5, 20, seed=0)
    fields = dict(panel.fields, close=-panel["close"])
    with pytest.raises(PanelError):
        Panel(panel.dates, panel.symbols, fields, panel.list_date, panel.delist_date, panel.board)


def test_cn_board_rules_exclude_chinext_star_bse():
    assert universe.cn_board("600000.SH") == "main" and universe.cn_board("000001.SZ") == "main"
    assert universe.cn_board("300750.SZ") == "chinext" and universe.cn_board("301001.SZ") == "chinext"
    assert universe.cn_board("688981.SH") == "star" and universe.cn_board("830799.BJ") == "bse"
    assert universe.cn_board("920001.BJ") == "bse"
    symbols = pd.Index(["600000.SH", "300750.SZ", "688981.SH", "830799.BJ"])
    panel = synthetic.make_panel(4, 10, seed=0)
    panel = Panel(panel.dates, symbols, panel.fields, panel.list_date.set_axis(symbols),
                  panel.delist_date.set_axis(symbols), pd.Series([universe.cn_board(s) for s in symbols], index=symbols))
    mask, report = universe.apply(AsOf(panel, 5), [universe.Step("boards", universe.boards_excluded())])
    assert mask.tolist() == [True, False, False, False] and report[0]["removed"] == 3


def test_universe_report_and_size_percentile():
    panel = synthetic.make_panel(100, 40, seed=4)
    steps = [universe.Step("present", universe.present), universe.Step("size", universe.size_percentile_above(0.3)),
             universe.Step("listed", universe.listed_at_least(365))]
    mask, report = universe.apply(AsOf(panel, 30), steps)
    assert report[1]["removed"] == 30 and mask.sum() == 70


def test_buffer_keeps_holdings_until_exit_rank():
    symbols = [f"S{i}" for i in range(10)]
    eligible = np.ones(10, dtype=bool)
    rule = construct.BookRule(n=3, exit_rank=5)
    held = np.zeros(10, dtype=bool)
    first = construct.select(np.arange(10, 0, -1, dtype=float), eligible, symbols, held, rule)
    assert np.flatnonzero(first).tolist() == [0, 1, 2]
    scores = np.array([6, 5, 4, 10, 9, 8, 3, 2, 1, 0], dtype=float)   # old holdings now rank 4, 5, 6
    second = construct.select(scores, eligible, symbols, first, rule)
    assert np.flatnonzero(second).tolist() == [0, 1, 3]                # rank 6 exits, best new name enters
    assert construct.weights(second, rule).sum() == pytest.approx(1.0)


def test_persistent_exit_survives_rebalance_and_entry_still_expires():
    panel = _tiny_panel(open_nan=[(d, 0) for d in range(3, 7)] + [(d, 1) for d in range(1, 3)])
    cfg = execution.ExecConfig(capital=100_000, max_retry_sessions=2, persistent_exits=True)
    sim = execution.simulate(panel, [(0, np.array([.4, .4])), (2, np.zeros(2)),
                                     (4, np.array([.4, 0.]))], cfg, costs.CNCost())
    assert sim.trades.side.tolist() == ["buy", "sell"]
    assert sim.trades.date.iat[-1] == panel.dates[7]
    assert len(sim.blocked[sim.blocked.reason == "dropped_after_retries"]) == 1
    assert sim.blocked[sim.blocked.reason == "dropped_after_retries"].side.iat[0] == "buy"


def test_fractional_and_account_implementation_costs():
    panel = _tiny_panel()
    targets = [(0, np.array([1., 0.]))]
    cfg = execution.ExecConfig(capital=999, fractional=True, persistent_exits=True)
    fractional = execution.simulate(panel, targets, cfg, costs.CNCost(commission_min=0))
    assert 99 < fractional.trades.shares.iat[0] < 100
    assert fractional.cash.min() >= 0
    account = execution.simulate(panel, targets, execution.ExecConfig(capital=999), costs.CNCost())
    assert account.trades.empty
    for minimum, fee in [(5, 5), (0, 2.5)]:
        assert costs.CNCost(commission_min=minimum).order_cost(
            "buy", 1000, 10., panel.dates[0], "base").commission == fee
