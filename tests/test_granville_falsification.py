from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from deepstock.research_control import research_pause
from deepstock.strategies.both.granville_portfolio import (
    PortfolioDataError, make_panel, random_ranking_keys, run_stock_portfolio,
)
from deepstock.strategies.us.granville_falsification import (
    H2_WINDOW_IDS, h1_decision, h2_decision, h3_decision, h3_gate_open, listed_audit_windows,
    monte_carlo_p, overall_decision, validate_config, window_attestation,
)
from test_granville_portfolio import inputs, panel_fixture

ROOT = Path(__file__).resolve().parents[1]


def registration():
    return json.loads((ROOT / "config/granville_falsification_v1.json").read_text(encoding="utf-8"))


def test_registration_is_locked_and_scope_is_narrow():
    reg = validate_config(registration())
    assert reg["h1_ranking_null"]["seeds"] == {"first": 0, "count": 300}
    for path, value in [(("h1_ranking_null", "seeds", "count"), 299), (("h2_history_windows", "gates", "mean_base_excess_min"), .02),
                        (("h3_trigger_ablation", "gates", "min_positive_pairs_of_20"), 14), (("paper_authorized",), True)]:
        changed = deepcopy(reg)
        target = changed
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = value
        with pytest.raises(ValueError, match="boundary changed"):
            validate_config(changed)
    changed = deepcopy(reg)
    changed["h2_history_windows"]["windows"][0]["test_start"] = "2009-01-06"
    with pytest.raises(ValueError, match="boundary changed"):
        validate_config(changed)
    changed = deepcopy(reg)
    changed["h2_history_windows"]["benchmark_version"] = "0" * 64
    with pytest.raises(ValueError, match="boundary changed"):
        validate_config(changed)
    assert research_pause("granville_stock_portfolio", ROOT, "us_falsification_v1")["status"] == "paused_research_review"
    assert research_pause("granville_stock_portfolio", ROOT)["status"] == "paused_research_review"
    assert research_pause("granville_stock_portfolio", ROOT, "parameter_search") is not None


def test_monte_carlo_p_counts_ties_and_bounds_blocked_paths():
    assert monte_carlo_p(.10, [.05] * 299 + [.10], 0, pessimistic=True) == 2 / 301
    assert monte_carlo_p(.10, [.05] * 290, 10, pessimistic=True) == 11 / 301
    assert monte_carlo_p(.10, [.05] * 290, 10, pessimistic=False) == 1 / 301
    with pytest.raises(ValueError):
        monte_carlo_p(float("nan"), [], 0, pessimistic=True)


def null(values, blocked=0):
    return {"completed": values, "blocked": blocked}


def test_h1_decision_top_five_percent_gate():
    reg = registration()
    strong = h1_decision(reg, {"base": .2, "stress": .1}, {"base": null([0.] * 300), "stress": null([0.] * 300)})
    assert strong["decision"] == "pass" and strong["base"]["p_pessimistic"] == 1 / 301
    # 15 of 300 null paths at or above the principal: p = 16/301 > 0.05.
    weak = h1_decision(reg, {"base": .2, "stress": .1}, {"base": null([.3] * 15 + [0.] * 285), "stress": null([0.] * 300)})
    assert weak["decision"] == "fail"
    # 14 at or above: p = 15/301 <= 0.05.
    edge = h1_decision(reg, {"base": .2, "stress": .1}, {"base": null([.3] * 14 + [0.] * 286), "stress": null([0.] * 300)})
    assert edge["decision"] == "pass"
    blocked = h1_decision(reg, {"base": .2, "stress": .1}, {"base": null([0.] * 269, 31), "stress": null([0.] * 300)})
    assert blocked["decision"] == "inconclusive"
    with pytest.raises(ValueError, match="Every registered seed"):
        h1_decision(reg, {"base": .2, "stress": .1}, {"base": null([0.] * 10), "stress": null([0.] * 300)})


def windows(base, stress, statuses=None):
    statuses = statuses or ["completed"] * 8
    return [{"id": i, "status": s, "base_excess": b, "stress_excess": t}
            for i, s, b, t in zip(H2_WINDOW_IDS, statuses, base, stress)]


def test_h2_decision_requires_breadth_cost_survival_and_no_single_year():
    reg = registration()
    assert h2_decision(reg, windows([.05] * 8, [.01] * 8))["decision"] == "pass"
    assert h2_decision(reg, windows([.05] * 8, [-.01] * 8))["decision"] == "fail"
    assert h2_decision(reg, windows([.05] * 4 + [-.01] * 4, [.01] * 8))["decision"] == "fail"
    # One window dominates the positive excess.
    assert h2_decision(reg, windows([.5, .01, .01, .01, .01, -.1, -.1, -.1], [.01] * 8))["decision"] == "fail"
    blocked = windows([.05] * 8, [.01] * 8, ["completed"] * 5 + ["execution_blocked"] * 3)
    assert h2_decision(reg, blocked)["decision"] == "inconclusive"
    with pytest.raises(ValueError):
        h2_decision(reg, windows([.05] * 7, [.01] * 7))


def test_h3_gate_decision_and_overall_matrix():
    reg = registration()
    assert h3_gate_open({"decision": "pass"}, {"decision": "fail"})
    assert not h3_gate_open({"decision": "fail"}, {"decision": "inconclusive"})
    good = {"base": [.01] * 15 + [-.001] * 5, "stress": [.005] * 20}
    assert h3_decision(reg, good, None)["decision"] == "pass"
    assert h3_decision(reg, {"base": [.01] * 14 + [-.001] * 6, "stress": [.005] * 20}, None)["decision"] == "fail"
    assert h3_decision(reg, good, {"base": [.01, -.03], "stress": [.01]})["decision"] == "fail"
    assert overall_decision({"decision": "fail"}, {"decision": "pass"}) == "continue_research_no_promotion"
    assert overall_decision({"decision": "pass"}, {"decision": "fail"}) == "retire"
    assert overall_decision({"decision": "pass"}, {"decision": "inconclusive"}) == "hold_paused"
    assert overall_decision({"decision": "fail"}, {"decision": "inconclusive"}) == "retire"


def audit_fixture():
    reg = registration()
    spec = reg["h2_history_windows"]
    clean = {"member_missing": 0, "unknown_membership": 0, "verification_failures": 0}
    plan = [{"history": {"start": w["source_start"], "coverage": clean}, "test": {"start": w["test_start"], "end": w["test_end"], "coverage": clean},
             "status": "coverage_checked_execution_evidence_pending"} for w in spec["windows"]]
    plan.append({"history": {"start": "2013-01-07", "coverage": clean}, "test": {"start": "2015-01-07", "end": "2016-01-06", "coverage": {**clean, "member_missing": 2}},
                 "status": "research_input_blocked"})
    return reg, {"history": {"membership_version": spec["membership_version"], "inventory_version": spec["inventory_version"], "plan": {"windows": plan}}}


def test_window_attestation_binds_registered_windows_to_coverage_audit():
    reg, audit = audit_fixture()
    window = reg["h2_history_windows"]["windows"][0]
    assert window_attestation(reg, audit, window)["start"] == "2007-01-04"
    assert sum(w["eligible_to_run"] for w in listed_audit_windows(audit)) == 8
    bad = deepcopy(audit)
    bad["history"]["plan"]["windows"][0]["status"] = "research_input_blocked"
    with pytest.raises(ValueError, match="differs"):
        window_attestation(reg, bad, window)
    other = deepcopy(audit)
    other["history"]["inventory_version"] = "x"
    with pytest.raises(ValueError, match="different membership"):
        window_attestation(reg, other, window)


def ranked_panel():
    p, cfg, rule = panel_fixture("US")
    p.values["strength"][:] = np.arange(len(p.symbols))[None, :] / 10.
    return p, cfg, rule


def test_random_ranking_is_reproducible_and_default_is_unchanged():
    assert random_ranking_keys(0, 0, 3).tolist() == pytest.approx([0.31946125300350303, 0.3971971456985678, 0.4449199776808316], abs=0)
    assert random_ranking_keys(7, 123, 3).tolist() == pytest.approx([0.28883467115505634, 0.6411236537540177, 0.41268098674474263], abs=0)
    p, cfg, rule = ranked_panel()
    _, original, _ = run_stock_portfolio(p, cfg, rule, "US", exit_policy="trend_only")
    assert original.symbol.tolist() == list("HGFED")
    first = p.dates.get_loc(pd.Timestamp(cfg["evaluation_start"]))
    for seed in (0, 1, 2):
        _, a, _ = run_stock_portfolio(p, cfg, rule, "US", exit_policy="trend_only", ranking_seed=seed)
        _, b, _ = run_stock_portfolio(p, cfg, rule, "US", exit_policy="trend_only", ranking_seed=seed)
        assert a.equals(b)
        keys = random_ranking_keys(seed, first, len(p.symbols))
        expected = [p.symbols[j] for j in sorted(range(len(p.symbols)), key=lambda j: (keys[j], p.symbols[j]))[:5]]
        assert a.symbol.tolist() == expected
    with pytest.raises(ValueError):
        run_stock_portfolio(p, cfg, rule, "US", ranking_seed=-1)
    cn, cn_cfg, cn_rule = panel_fixture("CN")
    with pytest.raises(ValueError, match="non-US"):
        run_stock_portfolio(cn, cn_cfg, cn_rule, "CN", ranking_seed=1)


def test_trend_environment_entry_replaces_only_the_trigger():
    p, cfg, rule = ranked_panel()
    p.signals["trend_pullback"][:] = False
    p.signals["trend_environment"][:] = False
    p.signals["trend_environment"][:, :3] = True
    daily, trades, _ = run_stock_portfolio(p, cfg, rule, "US", exit_policy="trend_only", entry_signal="trend_environment")
    assert set(trades.symbol) == set(p.symbols[:3]) and trades.reason.eq("trend_environment").all()
    _, none, _ = run_stock_portfolio(p, cfg, rule, "US", exit_policy="trend_only")
    assert none.empty
    with pytest.raises(ValueError):
        run_stock_portfolio(p, cfg, rule, "US", entry_signal="trend_pullback")


def gap_inputs(member_until):
    bars, dates, members, _, cfg, rule = inputs("US")
    members.loc[members.symbol.eq("H"), "end"] = dates[member_until]
    gap = dates[240]
    bars = bars.loc[~(bars.symbol.eq("H") & bars.date.eq(gap))]
    return bars, dates, members, cfg, rule


def test_gap_policy_tolerates_only_unheld_outside_eligibility_gaps():
    bars, dates, members, cfg, rule = gap_inputs(230)
    with pytest.raises(PortfolioDataError, match="Unexplained internal quote gaps"):
        make_panel(bars, dates, members, "US", rule, cfg)
    p = make_panel(bars, dates, members, "US", rule, cfg, gap_policy="outside_eligibility_unheld_nan")
    assert p.diagnostics["outside_eligibility_gaps"][0]["symbol"] == "H"
    assert not np.isfinite(p.values["adjusted_close"][240, p.symbols.index("H")])
    # A gap while the security is index-eligible still blocks under the policy.
    bars, dates, members, cfg, rule = gap_inputs(299)
    with pytest.raises(PortfolioDataError, match="Unexplained internal quote gaps"):
        make_panel(bars, dates, members, "US", rule, cfg, gap_policy="outside_eligibility_unheld_nan")
    with pytest.raises(PortfolioDataError, match="non-US"):
        make_panel(bars, dates, members, "CN", rule, cfg, gap_policy="outside_eligibility_unheld_nan")


def test_held_position_over_tolerated_gap_blocks_the_run():
    bars, dates, members, cfg, rule = gap_inputs(230)
    p = make_panel(bars, dates, members, "US", rule, cfg, gap_policy="outside_eligibility_unheld_nan")
    for name in ["trend_pullback", "ready"]:
        p.signals[name][:] = True
    p.signals["trend_exit"][:] = False
    p.values["strength"][:] = 0.
    p.values["strength"][:, p.symbols.index("H")] = 1.
    with pytest.raises(PortfolioDataError, match="Held quote gap"):
        run_stock_portfolio(p, cfg, rule, "US", exit_policy="trend_only")


def test_runner_offsets_window_configs_and_null_task():
    from scripts import run_granville_falsification as runner
    p, cfg, rule = ranked_panel()
    shifted = runner.offset_config(cfg, p.dates, cfg["evaluation_start"], 5)
    first = p.dates.get_loc(pd.Timestamp(cfg["evaluation_start"]))
    assert shifted["evaluation_start"] == str(p.dates[first + 5].date()) and shifted["evaluation_end"] == cfg["evaluation_end"]
    with pytest.raises(ValueError):
        runner.offset_config(cfg, p.dates, cfg["evaluation_start"], 10_000)
    window = registration()["h2_history_windows"]["windows"][0]
    wcfg = runner.window_config(cfg, window)
    assert (wcfg["source_start"], wcfg["evaluation_start"], wcfg["evaluation_end"]) == ("2007-01-04", "2009-01-05", "2010-01-04")
    assert {k: v for k, v in wcfg.items() if k not in {"source_start", "evaluation_start", "evaluation_end", "diagnostic_split"}} == \
        {k: v for k, v in cfg.items() if k not in {"source_start", "evaluation_start", "evaluation_end", "diagnostic_split"}}
    runner._WORKER.update(panel=p, cfg=cfg, rule=rule)
    row = runner._h1_task((3, "stress"))
    assert row["status"] == "completed" and row["periods"]["full"]["trading_days"] == 50
    assert runner._h1_task((3, "stress")) == row


def test_fixed_path_break_even_cost_uses_both_sides_of_turnover():
    from scripts.run_granville_falsification import fixed_path_break_even_bps
    daily = pd.DataFrame({"portfolio_net_return": [.10], "turnover": [.5]})
    assert fixed_path_break_even_bps(daily, .09) == pytest.approx(100)
    assert fixed_path_break_even_bps(daily, .11) == pytest.approx(-100)
    daily["turnover"] = 0
    assert fixed_path_break_even_bps(daily, .09) is None
