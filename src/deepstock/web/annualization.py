"""Comparable annualized slots without turning cohort returns into account CAGR."""
from __future__ import annotations
from sqlalchemy import select
from deepstock.web.models import Metric


def annualization_payload(session, run):
    unavailable = {"value": None, "reason": "Reliable continuous equity after costs is unavailable", "scope": None, "sessions": None, "short_sample": False}
    if run is None:
        return unavailable
    if "auction" in run.strategy_id:
        return {**unavailable, "reason": "Available returns are per cohort and cannot be annualized as a continuous account series", "scope": "forward"}
    if run.details.get("market_results"):
        if set(run.details["market_results"]) == {"US"}:
            return {**unavailable, "reason": "This run annualizes US equities only. A-shares were not rerun. See the original reports for historical results.", "scope": "separate_markets"}
        return {**unavailable, "reason": "See separate annualized results for the two markets. USD/CNY equity are reported separately.", "scope": "separate_markets"}
    if run.status not in {"complete", "completed", "ok"}:
        return {**unavailable, "reason": "More data or a qualifying backtest is required"}
    evidence = run.details.get("annualization")
    if evidence:
        return evidence
    metric = session.scalar(select(Metric).where(Metric.run_id == run.id, Metric.name == "annualized_return"))
    if metric is None or metric.value is None:
        return unavailable
    return {"value": metric.value, "scope": metric.scope, "data_start": run.data_start, "data_end": run.data_end,
            "sessions": None, "short_sample": False, "source": "legacy_report", "reason": "Value reported in the original research. The equity sample count was unavailable for recalculation.", "cost_basis": "Cost basis of the original report"}
