"""Stage 1 (development kill test) and holdout gates, as preregistered.

A hypothesis passes Stage 1 only if every criterion holds; the evaluation
returns each criterion so a failure is explainable. Multiple-testing control
(Holm across the primary family) is applied by ``family_gate`` after all
primary hypotheses have run.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

from deepstock.research.eventstudy import CostPolicy
from deepstock.research.stats import clustered_mean, holm, sign_share, trimmed_mean_test

T_HURDLE = 3.0
FOLD_SIGN_SHARE = 0.70
CALENDAR_ALPHA_T = 2.0
COST_MULTIPLE = 2.0


def base_round_trip(costs: CostPolicy, hold: int = 5, short: bool = False) -> float:
    return costs.round_trip("base", False, hold, short)


def stage1(results: pd.DataFrame, *, costs: CostPolicy = CostPolicy(), hold: int = 5, short: bool = False,
           null: dict | None = None, calendar_alpha_t: float | None = None) -> dict:
    """Evaluate the preregistered Stage 1 criteria on priced events (status == 'ok')."""
    ok = results[results["status"] == "ok"].copy()
    sessions = pd.to_datetime(ok["session"])
    gross = clustered_mean(ok["signed_gross"], sessions)
    net = clustered_mean(ok["signed_net_base"], sessions)
    stress = clustered_mean(ok["signed_net_stress"], sessions)
    folds = {year: group["signed_net_base"].to_numpy() for year, group in ok.groupby(sessions.dt.year)}
    share = sign_share(folds)
    trimmed = trimmed_mean_test(ok["signed_net_base"], sessions)
    hurdle = COST_MULTIPLE * base_round_trip(costs, hold, short)
    checks = {
        "net_base_positive": net.mean > 0,
        "gross_above_2x_cost": gross.mean > hurdle,
        "t_at_least_3": net.t >= T_HURDLE,
        "beats_null_p95": None if null is None else bool(null["passes_p95"]),
        "fold_sign_share_70": share >= FOLD_SIGN_SHARE,
        "net_stress_positive": stress.mean > 0,
        "calendar_alpha_t_2": None if calendar_alpha_t is None else calendar_alpha_t >= CALENDAR_ALPHA_T,
        "survives_top1pct_trim": trimmed.mean > 0 and trimmed.t >= CALENDAR_ALPHA_T,
    }
    return {
        "n_events": int(len(ok)), "n_unpriced": int(len(results) - len(ok)),
        "gross": gross.__dict__, "net_base": net.__dict__, "net_stress": stress.__dict__,
        "trimmed": trimmed.__dict__, "fold_sign_share": share, "folds": {int(k): float(np.mean(v)) for k, v in folds.items()},
        "cost_hurdle": hurdle, "checks": checks,
        "complete": all(v is not None for v in checks.values()),
        "passes_before_family_control": all(v is True for v in checks.values()),
    }


def family_gate(evaluations: dict[str, dict], alpha: float = 0.05) -> dict:
    """Apply Holm across the primary family; a hypothesis passes only if it also survives Holm."""
    names = list(evaluations)
    adjusted = holm([evaluations[n]["net_base"]["p"] for n in names])
    out = {}
    for name, p_adj in zip(names, adjusted):
        e = evaluations[name]
        out[name] = {"holm_p": p_adj, "passes": bool(e["passes_before_family_control"] and p_adj < alpha)}
    return out


def holdout_gate(dev: dict, holdout: pd.DataFrame) -> dict:
    """One-shot holdout: same sign, positive net at base cost, inside the development 95% interval."""
    ok = holdout[holdout["status"] == "ok"]
    mean = float(ok["signed_net_base"].mean()) if len(ok) else math.nan
    lo = dev["net_base"]["mean"] - 1.96 * dev["net_base"]["se"]
    hi = dev["net_base"]["mean"] + 1.96 * dev["net_base"]["se"]
    checks = {"net_base_positive": mean > 0, "inside_dev_ci95": lo <= mean <= hi}
    return {"n_events": int(len(ok)), "net_base_mean": mean, "dev_ci95": [lo, hi], "checks": checks,
            "passes": bool(len(ok) and all(checks.values()))}
