"""Synthetic validation of the independent, preregistered CN monthly research rule."""
from __future__ import annotations

from dataclasses import dataclass
import json

import numpy as np
import pandas as pd

from deepstock.data.store import DataQualityError, ROOT
from deepstock.research.portfolio import book, construct, costs, evaluate, execution, nulls, universe
from deepstock.research.portfolio.adapters.cn import exchange_symbol
from deepstock.research.portfolio.asof import AsOf, Fundamentals
from deepstock.research.portfolio.fundamentals import EARNINGS_TTM
from deepstock.research.portfolio.panel import Panel
from deepstock.research.provenance import text_sha256

REGISTRATION = ROOT / "config/cn_monthly_c1_v1.json"
REGISTRATION_SHA = "d8a742a4d235eeada40a65a46e6b3e070242f241958f1d16e19b9a6ef452b81f"


def registration():
    if text_sha256(REGISTRATION) != REGISTRATION_SHA:
        raise DataQualityError("Unrecognized monthly C1 registration")
    return json.loads(REGISTRATION.read_bytes())


@dataclass(frozen=True)
class Snapshot:
    eligible: np.ndarray
    ep: np.ndarray
    abnormal_turnover: np.ndarray
    scores: dict[str, np.ndarray]
    exclusions: list[dict]


def _synthetic_only(panel):
    if panel.manifest.get("synthetic") is not True or panel.manifest.get("market", "CN") != "CN":
        raise DataQualityError("C1 controls require synthetic fixtures until independent data admission")


def snapshot(view: AsOf) -> Snapshot:
    """Assign midranks on the common eligible set using only visible fields."""
    _synthetic_only(view._panel)
    policy = registration()
    p, u = policy["book"], policy["universe"]
    size = len(view.symbols)
    steps = [
        universe.Step("active_main", lambda x: x._panel.board.to_numpy() == "main"),
        universe.Step("present", universe.present),
        universe.Step("listed", universe.listed_at_least(u["listed_calendar_days"])),
        universe.Step("known_non_st", universe.not_st),
        universe.Step("float_cap", universe.size_percentile_above(u["exclude_float_cap_percentile_through"])),
        universe.Step("lot", universe.lot_affordable(p["capital_cny"] / p["n"], p["lot_shares"],
                                                    u["max_lot_share_of_initial_target"])),
    ]
    mask, exclusions = universe.apply(view, steps)
    earnings = view.fundamental(EARNINGS_TTM)
    cap = view.row("total_mcap")
    ep = np.divide(earnings, cap, out=np.full(size, np.nan), where=np.isfinite(cap) & (cap > 0))
    recent, trailing = policy["signal"]["turnover_sessions"]
    history = view.history("turnover", trailing)
    abnormal = np.full(size, np.nan)
    if len(history) == trailing:
        halted = view.history("suspended", trailing)
        missing = ~np.isfinite(view.history("close", trailing))
        observed = np.isfinite(history) & (history >= 0) & ~missing
        usable = (observed | (halted & missing)).all(axis=0)
        rates = np.where(halted & missing, 0., history)
        base = rates.mean(axis=0)
        np.divide(rates[-recent:].mean(axis=0), base, out=abnormal, where=usable & (base > 0))
    before = int(mask.sum())
    mask &= np.isfinite(ep) & np.isfinite(abnormal)
    exclusions.append({"step": "common_inputs", "removed": before - int(mask.sum()), "remaining": int(mask.sum())})
    def midrank(values):
        return pd.Series(np.where(mask, values, np.nan)).rank(method="average").to_numpy()
    value, quiet = midrank(ep), midrank(-abnormal)
    scores = {"combined": value + quiet, "ep_only": value, "turnover_only": quiet}
    return Snapshot(mask, ep, abnormal, scores, exclusions)


def validation_plan(panel: Panel, fundamentals: Fundamentals) -> book.Plan:
    """Build only synthetic monthly targets with the exact registered development boundaries."""
    _synthetic_only(panel)
    reg = registration()
    first, last = map(pd.Timestamp, reg["windows"]["development"])
    if panel.dates[-1] > last:
        raise DataQualityError("Development fixture crosses the holdout boundary")
    rows = book.month_end_rows(panel.dates, first - pd.offsets.MonthBegin(1), last)
    dates = panel.dates[rows]
    expected = pd.period_range(first, last, freq="M")
    if (len(rows) != len(expected) or not (dates.to_period("M") + 1).equals(expected)
            or not panel.dates[np.array(rows) + 1].to_period("M").equals(expected)
            or panel.dates[-1].to_period("M") != last.to_period("M")):
        raise DataQualityError("Incomplete development calendar")
    rule = construct.BookRule(reg["book"]["n"], reg["book"]["exit_rank"])
    held = np.zeros(len(panel.symbols), bool)
    plan = book.Plan(rows, [], {}, {}, {})
    for t in rows:
        view = AsOf(panel, t, fundamentals)
        current = snapshot(view)
        if not current.eligible.any():
            raise DataQualityError("Empty monthly population")
        day = panel.dates[t].strftime("%Y%m%d")
        names = [exchange_symbol(symbol, day) for symbol in panel.symbols]
        if len(set(names)) != len(names):
            raise DataQualityError("Duplicate exchange symbols on the signal date")
        held = construct.select(current.scores[reg["variants"]["primary"]], current.eligible, names, held, rule)
        plan.eligible[t], plan.reports[t], plan.selected[t] = current.eligible, current.exclusions, held
        plan.targets.append((t, construct.weights(held, rule)))
    return plan


def validate_controls(panel: Panel, fundamentals: Fundamentals) -> dict:
    """End-to-end simulator check. Writes no research trial, recommendation or plan."""
    reg = registration()
    p, cost, control = reg["book"], reg["costs"], reg["null"]
    plan = validation_plan(panel, fundamentals)
    rule = construct.BookRule(p["n"], p["exit_rank"])
    fees = costs.CNCost(cost["commission_rate"], cost["commission_min_cny"], cost["slippage_per_side_bp"])
    def scenario(tier):
        return execution.ExecConfig(
            p["capital_cny"], lot=p["lot_shares"], tier=tier, max_retry_sessions=p["max_retry_sessions"],
            capacity_fraction=p["capacity_fraction_prior_volume"], terminal_haircut=p["terminal_haircut"][tier],
            sizing_cost_buffer=p["sizing_cost_buffer"])
    benchmark = evaluate.equal_weight_benchmark(panel, plan.eligible, len(panel.dates) - 1)
    cases = {}
    for tier in ("base", "stress"):
        result = execution.simulate(panel, plan.targets, scenario(tier), fees)
        if (result.cash < -1e-6).any() or (result.trades.loc[result.trades.side == "buy", "shares"] % p["lot_shares"]).any():
            raise DataQualityError("Simulation violated lot or cash rules")
        cases[tier] = evaluate.summarise(result.nav, benchmark, trades=result.trades)
    draws = nulls.simulated_distribution(panel, plan.eligible, rule, benchmark, scenario("base"), fees,
                                         draws=control["draws"], seed=control["seed"])
    comparison = nulls.compare(cases["base"]["excess_mean_annual"], draws)
    gate = evaluate.stage1_gate(cases["base"], comparison["percentile"], reg["stage1"],
                                stress_summary=cases["stress"], null_comparison=comparison)
    if not gate["checks"]["yearly_coverage"] or comparison["draws"] != control["draws"]:
        raise DataQualityError("Missing annual or control observations")
    return {"synthetic": True, "policy_sha256": REGISTRATION_SHA,
            "decisions": len(plan.rows), "sessions": len(benchmark), "years": len(cases["base"]["yearly_excess"]),
            "controls": len(draws), "eligible_min": min(int(m.sum()) for m in plan.eligible.values()),
            "tests_exercised": sorted(gate["checks"]), "real_returns_evaluated": False, "holdout_locked": True}
