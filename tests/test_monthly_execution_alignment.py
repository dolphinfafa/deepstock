"""Independent small-account fixtures for next-open execution and constrained controls."""
import numpy as np
import pandas as pd
import pytest

from deepstock.research.portfolio import construct, evaluate, execution, nulls, synthetic
from deepstock.research.portfolio.panel import Panel


def test_size_probe_exercises_only_synthetic_data():
    from scripts.benchmark_monthly_kit import run
    result = run(smoke=True)
    assert result["smoke"] and result["synthetic"] and result["real_returns_evaluated"] is False
    assert result["monthly_decisions"] == 5 and result["fast_controls"] == 3
    assert result["peak_resident_bytes"] > 0 and result["fills"] > 0


def market(**changes):
    dates = pd.bdate_range("2018-04-24", periods=7)
    names = pd.Index(["600000.SH", "600001.SH"])
    flat = np.ones((len(dates), 2))
    fields = dict(open=flat * 10, close=flat * 10, adj=flat, volume=flat * 1e6, amount=flat * 1e7)
    fields.update(changes)
    return Panel(dates, names, fields, pd.Series(pd.Timestamp("2010-01-04"), index=names),
                 pd.Series(pd.NaT, index=names), pd.Series("main", index=names), {"synthetic": True})


def test_first_overnight_excluded_and_previous_book_receives_the_rebalance_gap():
    opens, closes = np.full((7, 2), 10.), np.full((7, 2), 10.)
    opens[1, 0], closes[1:3, 0] = 20, 22
    opens[3, 0], closes[3:, 0] = 33, 10
    opens[3, 1], closes[3:, 1] = 12, 15
    panel = market(open=opens, close=closes)
    returns = evaluate.equal_weight_benchmark(panel, {0: np.array([True, False]), 2: np.array([False, True])}, 5)
    assert returns.index.equals(panel.dates[1:6])
    assert returns.to_numpy() == pytest.approx([.1, 0., 1.5 * 1.25 - 1, 0., 0.])


def test_missing_open_with_a_valid_close_cannot_fund_a_benchmark_or_strategy_fill():
    opens, closes = np.full((7, 2), 10.), np.full((7, 2), 10.)
    opens[1, 0], closes[1, 0] = np.nan, 25.
    panel = market(open=opens, close=closes)
    b = evaluate.equal_weight_benchmark(panel, {0: np.array([True, False])}, 2)
    result = execution.simulate(panel, [(0, np.array([1., 0.]))], execution.ExecConfig(10000),
                                synthetic.ZeroCost(), end=2)
    assert b.attrs["blocked_entries"] == 1 and not b.any()
    assert result.cash.loc[panel.dates[1]] == 10000
    assert result.blocked.iloc[0]["reason"] == "no_open"
    assert result.trades["date"].tolist() == [panel.dates[2]]


def test_monthly_eligible_benchmark_holds_units_and_unfilled_entries_stay_in_cash():
    closes = np.full((7, 2), 10.)
    closes[1, 0] = 20
    closes[2:, 0] = 40
    flags = np.zeros((7, 2), bool)
    flags[1, 1] = True
    closes[1:, 1] = 500
    panel = market(close=closes, limit_up_open=flags)
    b = evaluate.equal_weight_benchmark(panel, {0: np.array([True, True])}, 2)
    assert b.to_numpy() == pytest.approx([.5, 2 / 3])
    assert b.attrs["blocked_entries"] == 1


def test_locked_sale_keeps_existing_exposure_without_raising_cash():
    closes = np.full((7, 2), 10.)
    closes[3:, 1] = 80
    flags = np.zeros((7, 2), bool)
    flags[3, 0] = True
    panel = market(close=closes, limit_down_open=flags)
    b = evaluate.equal_weight_benchmark(panel, {0: np.array([True, False]), 2: np.array([False, True])}, 4)
    assert b.attrs["blocked_exits"] == 1 and np.allclose(b, 0)


def test_fast_controls_do_not_manufacture_entry_or_exit_for_a_halt():
    opens = np.full((7, 2), 10.)
    opens[3, 0] = np.nan
    controls = nulls.period_returns(market(open=opens), [0, 2], 5)
    assert np.isnan(controls[:, 0]).all()
    with pytest.raises(ValueError, match="execution"):
        nulls.fast_path(controls, [np.array([False, True])] * 2, [np.array([True, True])] * 2, 0., 1)


def test_action_while_suspended_does_not_double_the_marked_account():
    opens, closes, adj = np.full((7, 2), 10.), np.full((7, 2), 10.), np.ones((7, 2))
    opens[2:4, 0] = closes[2:4, 0] = np.nan
    opens[4:, 0] = closes[4:, 0] = 5.
    adj[2:, 0] = 2.
    panel = market(open=opens, close=closes, adj=adj)
    sim = execution.simulate(panel, [(0, np.array([1., 0.]))], execution.ExecConfig(capital=100_000),
                             synthetic.ZeroCost())
    assert sim.nav.to_numpy() == pytest.approx(np.full(7, 100_000))
    with pytest.raises(ValueError, match="signal close"):
        execution.simulate(panel, [(2, np.array([1., 0.]))], execution.ExecConfig(capital=100_000),
                           synthetic.ZeroCost())


def test_reinvested_distributions_do_not_create_fractional_purchase_orders():
    adj = np.ones((7, 2))
    adj[2:, 0] = 1.013
    cfg = execution.ExecConfig(capital=100_000)
    sim = execution.simulate(market(adj=adj), [(0, np.array([.25, 0.])), (2, np.array([.65, 0.]))],
                             cfg, synthetic.ZeroCost())
    assert len(sim.trades) == 2 and not (sim.trades["shares"] % 100).any()


def test_matched_null_uses_real_fill_rules_and_rejects_quantile_ties():
    panel = market(limit_up_open=np.ones((7, 2), bool))
    mask = {0: np.array([True, True])}
    bench = pd.Series(0., index=panel.dates[1:])
    null = nulls.simulated_distribution(panel, mask, construct.BookRule(n=1, exit_rank=2), bench,
                                        execution.ExecConfig(10000), synthetic.ZeroCost(), draws=4, seed=1)
    assert np.array_equal(null, np.zeros(4))
    assert nulls.compare(0., null)["passes_p95"] is False
    assert nulls.compare(0.01, null)["passes_p95"] is True
    with pytest.raises(ValueError):
        nulls.compare(0.01, np.array([.1, np.nan]))
    with pytest.raises(ValueError):
        nulls.simulated_distribution(panel, mask, construct.BookRule(n=1), bench.iloc[1:],
                                     execution.ExecConfig(10000), synthetic.ZeroCost(), draws=4, seed=1)


def test_gate_requires_consecutive_complete_years_and_actual_quantile():
    gate = {"excess_t_min": 2., "null_percentile_min": .95, "positive_year_share_min": .7,
            "gross_over_cost_multiple": 2., "require_stress": True, "development_years": 9}
    summary = {"excess_t_hac": 3., "excess_mean_annual": .04, "positive_year_share": 1.,
               "cost_drag_annual": {"total": .01}, "yearly_excess": {y: .035 for y in range(2012, 2021)}}
    control = {"p95": .039, "passes_p95": True, "percentile": .95}
    check = lambda: evaluate.stage1_gate(summary, .95, gate, stress_summary=summary, null_comparison=control)
    assert check()["passed"]
    control["p95"] = .04
    assert not check()["checks"]["strict_null_quantile"]
    control["p95"] = .039
    summary["yearly_excess"][2021] = summary["yearly_excess"].pop(2018)
    assert not check()["checks"]["yearly_coverage"]
