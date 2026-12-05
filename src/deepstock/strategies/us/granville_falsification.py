"""Registered US Granville falsification gates (config/granville_falsification_v1.json).

Pure functions only: configuration boundary checks, Monte Carlo p-values and the
H1/H2/H3/overall decisions. Thresholds are read from the locked configuration,
never from results. Nothing here can authorize paper or live trading.
"""
from __future__ import annotations

import hashlib
import json
import math

EXPERIMENT_ID = "granville-us-falsification-v1-20261205"
SCOPE = "us_falsification_v1"
H2_WINDOW_IDS = ["w2009", "w2010", "w2011", "w2012", "w2013", "w2014", "w2018", "w2019"]
RUNNABLE_AUDIT_STATUS = "coverage_checked_execution_evidence_pending"
REGISTRATION_SEMANTIC_SHA256 = "b678ce0152065acd005450948056ff0c03574548a22c032174c0809b39c297f2"


def validate_config(cfg: dict) -> dict:
    """Reject any drift from the registered boundary before inputs are read."""
    h1, h2, h3 = cfg["h1_ranking_null"], cfg["h2_history_windows"], cfg["h3_trigger_ablation"]
    checks = [
        cfg["strategy_id"] == "granville_stock_portfolio",
        cfg["experiment_id"] == EXPERIMENT_ID,
        cfg["research_scope"] == SCOPE,
        cfg["market"] == "US",
        cfg["registered_before_results"] is True,
        cfg["base_config"] == "config/granville_portfolio_v1.json",
        cfg["principal"] == {"variant": "trend_pullback", "exit_policy": "time_7",
                             "entry_policy": "signal_level", "sizing_policy": "fixed_16pct"},
        cfg["cost_cases"] == ["base", "stress"],
        cfg["comparison_benchmark"] == "buy_hold_80",
        h1["seeds"] == {"first": 0, "count": 300},
        h1["gates"] == {"base_p_pessimistic_max": 0.05, "stress_p_pessimistic_max": 0.10, "max_blocked_fraction": 0.10},
        [w["id"] for w in h2["windows"]] == H2_WINDOW_IDS,
        h2["start_offsets_sessions"] == [0, 5, 10, 15, 20] and h2["primary_offset"] == 0,
        h2["gates"] == {"min_completed_windows": 6, "mean_base_excess_min": 0.03, "mean_stress_excess_min": 0.0,
                        "min_positive_base_windows": 5, "max_single_window_share_of_positive_total": 0.5},
        h3["start_offsets_sessions"] == list(range(20)),
        h3["gates"] == {"min_positive_pairs_of_20": 15},
        cfg["paper_authorized"] is False and cfg["live_authorized"] is False,
    ]
    canonical = json.dumps(cfg, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    if not all(checks) or hashlib.sha256(canonical).hexdigest() != REGISTRATION_SEMANTIC_SHA256:
        raise ValueError("Registered falsification boundary changed; register a new experiment instead")
    return cfg


def monte_carlo_p(principal: float, null: list[float], blocked: int, *, pessimistic: bool) -> float:
    """(1 + #null >= principal) / (N + 1); blocked paths bound the result."""
    if not math.isfinite(principal) or any(not math.isfinite(x) for x in null) or blocked < 0:
        raise ValueError("Finite completed statistics required")
    exceed = sum(x >= principal for x in null) + (blocked if pessimistic else 0)
    return (1 + exceed) / (len(null) + blocked + 1)


def h1_decision(cfg: dict, principal: dict, null: dict) -> dict:
    """principal/null map cost case -> annualized return(s); null[cost] = {"completed": [...], "blocked": n}."""
    gates = cfg["h1_ranking_null"]["gates"]
    total = cfg["h1_ranking_null"]["seeds"]["count"]
    out = {"seeds": total}
    blocked = 0
    for cost in cfg["cost_cases"]:
        values, b = null[cost]["completed"], null[cost]["blocked"]
        if len(values) + b != total:
            raise ValueError("Every registered seed must be reported")
        blocked = max(blocked, b)
        out[cost] = {"principal_annualized_return": principal[cost], "completed": len(values), "blocked": b,
                     "p_pessimistic": monte_carlo_p(principal[cost], values, b, pessimistic=True),
                     "p_optimistic": monte_carlo_p(principal[cost], values, b, pessimistic=False)}
    out["blocked_fraction"] = blocked / total
    if out["blocked_fraction"] > gates["max_blocked_fraction"]:
        out["decision"] = "inconclusive"
    elif (out["base"]["p_pessimistic"] <= gates["base_p_pessimistic_max"]
          and out["stress"]["p_pessimistic"] <= gates["stress_p_pessimistic_max"]):
        out["decision"] = "pass"
    else:
        out["decision"] = "fail"
    return out


def h2_decision(cfg: dict, windows: list[dict]) -> dict:
    """windows: one row per registered window at offset 0 with status and base/stress excess."""
    gates = cfg["h2_history_windows"]["gates"]
    if [w["id"] for w in windows] != H2_WINDOW_IDS:
        raise ValueError("Every registered window must be reported in order")
    done = [w for w in windows if w["status"] == "completed"]
    out = {"completed_windows": len(done), "registered_windows": len(windows),
           "blocked_windows": [{"id": w["id"], "status": w["status"], "reason": w.get("reason")} for w in windows if w["status"] != "completed"]}
    if len(done) < gates["min_completed_windows"]:
        out["decision"] = "inconclusive"
        return out
    base = [w["base_excess"] for w in done]
    stress = [w["stress_excess"] for w in done]
    positive = [x for x in base if x > 0]
    share = max(positive) / sum(positive) if positive else None
    out.update(mean_base_excess=sum(base) / len(base), mean_stress_excess=sum(stress) / len(stress),
               positive_base_windows=len(positive), largest_positive_window_share=share)
    ok = (out["mean_base_excess"] > gates["mean_base_excess_min"]
          and out["mean_stress_excess"] > gates["mean_stress_excess_min"]
          and len(positive) >= gates["min_positive_base_windows"]
          and share is not None and share <= gates["max_single_window_share_of_positive_total"])
    out["decision"] = "pass" if ok else "fail"
    return out


def h3_gate_open(h1: dict, h2: dict) -> bool:
    return h1.get("decision") == "pass" or h2.get("decision") == "pass"


def h3_decision(cfg: dict, pairs: dict, window_pairs: dict | None) -> dict:
    """pairs[cost] = 20 paired differences (principal - ablation) on 2025-2026, offsets 0..19.

    window_pairs[cost] = offset-0 differences for completed H2 windows, or None.
    """
    need = cfg["h3_trigger_ablation"]["gates"]["min_positive_pairs_of_20"]
    for cost in cfg["cost_cases"]:
        if len(pairs[cost]) != 20 or any(not math.isfinite(x) for x in pairs[cost]):
            raise ValueError("Twenty completed paired offsets required per cost case")
    mean = {cost: sum(pairs[cost]) / 20 for cost in cfg["cost_cases"]}
    positive = sum(x > 0 for x in pairs["base"])
    out = {"mean_paired_difference": mean, "positive_base_pairs": positive}
    ok = mean["base"] > 0 and positive >= need and mean["stress"] > 0
    if window_pairs:
        wm = {cost: sum(window_pairs[cost]) / len(window_pairs[cost]) for cost in cfg["cost_cases"] if window_pairs[cost]}
        out["mean_window_paired_difference"] = wm
        ok = ok and len(wm) == 2 and all(v > 0 for v in wm.values())
    out["decision"] = "pass" if ok else "fail"
    return out


def overall_decision(h1: dict, h2: dict) -> str:
    if h2["decision"] == "pass":
        return "continue_research_no_promotion"
    if h2["decision"] == "fail":
        return "retire"
    return "hold_paused" if h1["decision"] == "pass" else "retire"


def window_attestation(cfg: dict, audit: dict, window: dict) -> dict:
    """Bind a registered window to the pinned coverage audit; never relax coverage."""
    h2 = cfg["h2_history_windows"]
    history = audit["history"]
    if history["membership_version"] != h2["membership_version"] or history["inventory_version"] != h2["inventory_version"]:
        raise ValueError("Coverage audit belongs to different membership/inventory evidence")
    rows = [w for w in history["plan"]["windows"] if w["test"]["start"] == window["test_start"]]
    if len(rows) != 1:
        raise ValueError("Registered window absent from coverage audit")
    row = rows[0]
    if (row["history"]["start"] != window["source_start"] or row["test"]["end"] != window["test_end"]
            or row["status"] != RUNNABLE_AUDIT_STATUS):
        raise ValueError("Registered window differs from coverage-checked audit plan")
    for part in ("history", "test"):
        coverage = row[part]["coverage"]
        if coverage["member_missing"] or coverage["unknown_membership"] or coverage["verification_failures"]:
            raise ValueError("Audit window has member coverage failures")
    return {"window_id": window["id"], "membership_version": h2["membership_version"], "inventory_version": h2["inventory_version"],
            "start": window["source_start"], "end": window["test_end"], "audit_status": row["status"]}


def listed_audit_windows(audit: dict) -> list[dict]:
    """All 18 plan windows with run eligibility, for complete reporting."""
    return [{"history_start": w["history"]["start"], "test_start": w["test"]["start"], "test_end": w["test"]["end"],
             "audit_status": w["status"], "eligible_to_run": w["status"] == RUNNABLE_AUDIT_STATUS,
             "run_status": "registered_window" if w["status"] == RUNNABLE_AUDIT_STATUS else "not_run_coverage_blocked"}
            for w in audit["history"]["plan"]["windows"]]
