"""M3 development kill tests for the 8-K hypotheses H1, H2, H3 and H5.

Evidence only: no signals, plans or orders. Every run is restricted to the
development window of ``us_sec_event_history_v1``; any event after it makes
the run fail. Inputs come from the gated history build, so an events file
whose audit lacks a calibrated live lag is refused.

Primary variants (``v1_horizon``) as preregistered:

* H1: every 8-K Item 4.02 event, short (direction -1).
* H2: Item 5.02 events whose filed text passes the rule baseline
  ``rules.departure_rule`` as an abrupt CEO/CFO departure, short.
* H3: Item 2.02 events in the top (long) or bottom (short) decile of the
  earnings-announcement return. EAR is the beta-adjusted close-to-close
  return from the session before the first reaction session through the
  session after the decision session; entry is the next open. Decile
  breakpoints use only earlier events whose EAR window ended at least
  ``EMBARGO`` sessions before (expanding window, at least ``MIN_HISTORY``).
* H5: every 8-K Item 2.06 event, short.

Window discipline (owner review of ``0b9d3c6``): the whole evaluation stays
inside the development window. Prices are cut at the window's last session
(``window_prices``), every trade (real or placebo) must enter on or after the
first session and exit, after ``hold`` sessions, on or before the last one
(``admissible_entries``), and H3's reaction window must start inside the
window. Only the pre-entry beta estimate may read earlier sessions.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import numpy as np
import pandas as pd

from deepstock.research import calendar_time, gates, nulls
from deepstock.research.eventstudy import BetaPolicy, CostPolicy, event_study, shrunk_beta, window_abnormal_return
from deepstock.research.stats import clustered_mean
from deepstock.strategies.us.sec_events.rules import departure_rule

WEEK6_HYPOTHESES = ("H1", "H2", "H3", "H5")
FAMILY = ("H1", "H2", "H3", "H4", "H5", "H6", "H7")
HYPOTHESIS_ITEMS = {"H1": "4.02", "H2": "5.02", "H3": "2.02", "H5": "2.06"}
EMBARGO = 5
MIN_HISTORY = 200
DECILE = 0.10
FACTOR_COLUMNS = ("Mkt-RF", "SMB", "HML", "RMW", "CMA", "MOM")


@dataclass(frozen=True)
class StudyConfig:
    dev_start: pd.Timestamp
    dev_end: pd.Timestamp
    costs: CostPolicy
    beta: BetaPolicy
    hold: int
    slot_weight: float
    draws: int
    seed: int
    terminal_haircut: float
    terminal_report_threshold: float

    @classmethod
    def from_policy(cls, policy: dict, *, draws: int | None = None, seed: int = 20261208) -> "StudyConfig":
        dev = policy["evaluation"]["development"]
        beta = policy["benchmark"]["beta_shrinkage"]
        terminal = policy["universe"]["terminal_rule"]
        return cls(pd.Timestamp(dev["start"]), pd.Timestamp(dev["end"]), CostPolicy.from_policy(policy["costs"]),
                   BetaPolicy(window=policy["benchmark"]["beta_window_sessions"], weight=beta["weight_estimate"],
                              prior=beta["prior"], min_obs=policy["benchmark"]["beta_window_sessions"]),
                   policy["horizon"]["sessions"], policy["m3"]["calendar_slot_weight"],
                   draws if draws is not None else policy["statistics"]["nulls"]["pseudo_event"]["draws"], seed,
                   terminal["stress_haircut_adverse"], terminal["report_both_if_affected_share_above"])


def load_events(path: Path) -> pd.DataFrame:
    """Read an events file written by the gated ``events`` stage, refusing ungated files."""
    path = Path(path)
    audit_path = path.with_name(path.name.replace(".csv.gz", "-audit.json"))
    if not audit_path.exists():
        raise ValueError("Events audit missing; only files from the gated events stage are accepted")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if (audit.get("live_lag") or {}).get("status") != "calibrated":
        raise ValueError("Events were not built with a calibrated live lag")
    frame = pd.read_csv(path, parse_dates=["session", "prior_session", "public_session"])
    frame.attrs["audit"] = audit
    return frame


def development_events(events: pd.DataFrame, config: StudyConfig) -> pd.DataFrame:
    """Development-window events only (decision session inside the window)."""
    inside = events[(events["session"] >= config.dev_start) & (events["session"] <= config.dev_end)]
    return inside.sort_values(["session", "symbol", "accession"]).reset_index(drop=True)


def with_item(events: pd.DataFrame, hypothesis: str) -> pd.DataFrame:
    """Events whose trigger items include the hypothesis item (a filing can carry several),
    one per (symbol, decision session), earliest accession first."""
    item = HYPOTHESIS_ITEMS[hypothesis]
    mask = events["items"].fillna("").astype(str).map(lambda raw: item in raw.split(","))
    chosen = events[mask].sort_values(["session", "symbol", "accession"])
    return chosen.drop_duplicates(["symbol", "session"]).copy()


def assert_development_only(frame: pd.DataFrame, config: StudyConfig, column: str = "session") -> None:
    late = frame[pd.to_datetime(frame[column]) > config.dev_end]
    if len(late):
        raise ValueError(f"{len(late)} rows fall after the development window; the holdout stays untouched")


def window_prices(prices: dict[str, pd.DataFrame], config: StudyConfig) -> dict[str, pd.DataFrame]:
    """Every price frame cut at the development window's end, so no later bar can be read."""
    return {symbol: frame.loc[: config.dev_end] for symbol, frame in prices.items()}


def admissible_entries(sessions: pd.DatetimeIndex, config: StudyConfig) -> pd.DatetimeIndex:
    """Entry sessions whose full holding period lies inside the development window."""
    inside = pd.DatetimeIndex(sessions)[(sessions >= config.dev_start) & (sessions <= config.dev_end)]
    return inside[: max(0, len(inside) - (config.hold - 1))]


def restrict_to_window(selected: pd.DataFrame, sessions: pd.DatetimeIndex, config: StudyConfig) -> tuple[pd.DataFrame, int]:
    """Drop trades whose entry or exit would fall outside the window; returns (kept, dropped)."""
    if selected.empty:
        return selected, 0
    allowed = set(admissible_entries(sessions, config))
    keep = pd.to_datetime(selected["session"]).isin(allowed)
    return selected[keep].copy(), int((~keep).sum())


def assert_inside_window(results: pd.DataFrame, config: StudyConfig) -> None:
    """Hard check on computed trades: entry and exit both inside the development window."""
    if results.empty:
        return
    entries = pd.to_datetime(results["session"])
    exits = pd.to_datetime(results.loc[results["status"] == "ok", "exit_session"])
    if (entries < config.dev_start).any() or (entries > config.dev_end).any() or (exits > config.dev_end).any():
        raise ValueError("A trade enters or exits outside the development window")


def select_simple(events: pd.DataFrame, hypothesis: str) -> pd.DataFrame:
    chosen = with_item(events, hypothesis)
    chosen["direction"] = -1
    return chosen


def select_h2(events: pd.DataFrame, text_for) -> tuple[pd.DataFrame, dict]:
    """Abrupt CEO/CFO departures per the rule baseline; missing text is counted, never guessed."""
    candidates = with_item(events, "H2")
    rows, missing, no_section_ids = [], 0, []
    for record in candidates.to_dict("records"):
        text = text_for(record["accession"])
        if text is None:
            missing += 1
            continue
        rule = departure_rule(text)
        if not rule["section_found"]:
            no_section_ids.append(record["accession"])
            continue
        if rule["abrupt"]:
            rows.append({**record, **{f"rule_{k}": v for k, v in rule.items()}, "direction": -1})
    selected = pd.DataFrame(rows, columns=[*candidates.columns, "direction"]) if not rows else pd.DataFrame(rows)
    return selected, {"candidates": int(len(candidates)), "missing_text": missing,
                      "missing_item_502_section": len(no_section_ids), "missing_item_502_accessions": no_section_ids,
                      "selected": int(len(selected))}


def select_h3(events: pd.DataFrame, prices: dict[str, pd.DataFrame], beta: BetaPolicy, config: StudyConfig,
              market_symbol: str = "SPY") -> tuple[pd.DataFrame, dict]:
    """EAR deciles with expanding, embargoed breakpoints. Entry two sessions after the decision session.

    The EAR window must start on or after the window's first session and the
    trade must enter and exit inside the window; other events are dropped
    (``outside_window``) before breakpoints are computed.
    """
    sessions = prices[market_symbol].index
    position = {d: i for i, d in enumerate(sessions)}
    allowed = set(admissible_entries(sessions, config))
    candidates = with_item(events, "H3")
    rows, skipped = [], {"no_prices": 0, "no_beta": 0, "no_window": 0, "outside_window": 0, "insufficient_history": 0}
    for record in candidates.to_dict("records"):
        decision = pd.Timestamp(record["session"])
        first_reaction = decision if record["timing"] == "overnight" else pd.Timestamp(record["prior_session"])
        if decision not in position or first_reaction not in position or record["symbol"] not in prices:
            skipped["no_prices"] += 1
            continue
        i_first, i_decision = position[first_reaction], position[decision]
        if i_first < 1 or i_decision + 2 >= len(sessions):
            skipped["outside_window"] += 1
            continue
        if sessions[i_first - 1] < config.dev_start or sessions[i_decision + 2] not in allowed:
            skipped["outside_window"] += 1
            continue
        b, _ = shrunk_beta(prices[record["symbol"]], prices[market_symbol], sessions, i_first, beta)
        if b is None:
            skipped["no_beta"] += 1
            continue
        start, end, entry = sessions[i_first - 1], sessions[i_decision + 1], sessions[i_decision + 2]
        ear = window_abnormal_return(prices, record["symbol"], start, end, b, market_symbol)
        if ear is None:
            skipped["no_window"] += 1
            continue
        rows.append({**record, "ear": ear, "ear_end": end, "ear_end_pos": i_decision + 1,
                     "entry_pos": i_decision + 2, "session": entry, "decision_session": decision})
    frame = pd.DataFrame(rows).sort_values(["entry_pos", "symbol"]).reset_index(drop=True) if rows else pd.DataFrame()
    selected = []
    if len(frame):
        ears, ends = frame["ear"].to_numpy(), frame["ear_end_pos"].to_numpy()
        for i, record in enumerate(frame.to_dict("records")):
            history = ears[ends <= record["entry_pos"] - EMBARGO]
            if len(history) < MIN_HISTORY:
                skipped["insufficient_history"] += 1
                continue
            low, high = np.quantile(history, DECILE), np.quantile(history, 1 - DECILE)
            if record["ear"] >= high:
                selected.append({**record, "direction": 1, "leg": "top"})
            elif record["ear"] <= low:
                selected.append({**record, "direction": -1, "leg": "bottom"})
    out = pd.DataFrame(selected)
    return out, {"candidates": int(len(candidates)), "with_ear": int(len(frame)), "selected": int(len(out)), **skipped}


def run_study(selected: pd.DataFrame, prices: dict[str, pd.DataFrame], config: StudyConfig) -> pd.DataFrame:
    if selected.empty:
        return pd.DataFrame()
    parts = [event_study(group.drop(columns=["direction"]), prices, hold=config.hold, direction=int(direction),
                         costs=config.costs, beta_policy=config.beta,
                         terminal_haircut=config.terminal_haircut).assign(direction=int(direction))
             for direction, group in selected.groupby("direction")]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


def terminal_report(results: pd.DataFrame, config: StudyConfig) -> dict:
    """Share of priced events truncated by a terminal event and both registered stress results.

    The denominator is the hypothesis's priced event count. The comparison keeps
    the stress cost tier fixed, so the only change is the adverse terminal
    haircut on truncated positions.
    """
    ok = results[results["status"] == "ok"].copy()
    truncated = ok.get("truncated", pd.Series(False, index=ok.index)).fillna(False).astype(bool)
    affected = int(truncated.sum())
    priced = int(len(ok))
    share = affected / priced if priced else 0.0
    report = {
        "affected": affected,
        "priced_events": priced,
        "affected_share": share,
        "threshold": config.terminal_report_threshold,
        "report_both": bool(share > config.terminal_report_threshold),
        "stress_haircut_adverse": config.terminal_haircut,
        "affected_accessions": ok.loc[truncated, "accession"].astype(str).head(50).tolist() if "accession" in ok else [],
        "last_close_stress": None,
        "terminal_haircut_stress": None,
    }
    if priced:
        sessions = pd.to_datetime(ok["session"])
        last_close = clustered_mean(ok["signed_net_stress"], sessions)
        haircut = clustered_mean(ok["signed_terminal_stress_net"], sessions)
        report["last_close_stress"] = last_close.__dict__
        report["terminal_haircut_stress"] = haircut.__dict__
    return report


def pseudo_null(selected: pd.DataFrame, family_events: pd.DataFrame, prices: dict[str, pd.DataFrame],
                config: StudyConfig) -> dict:
    sessions = admissible_entries(prices["SPY"].index, config)
    exclusions = {s: set(g["session"]) for s, g in family_events.groupby("symbol")}
    observed = run_study(selected, prices, config)
    observed_stat = float(observed.loc[observed["status"] == "ok", "signed_net_base"].mean())

    def draw(rng):
        return nulls.pseudo_event_sessions(selected, sessions, exclusions, rng)

    def statistic(frame):
        out = run_study(frame, prices, config)
        assert_inside_window(out, config)
        ok = out[out["status"] == "ok"] if len(out) else out
        return float(ok["signed_net_base"].mean()) if len(ok) else float("nan")

    null = nulls.null_distribution(statistic, draw, draws=config.draws, seed=config.seed)
    return nulls.null_percentile(observed_stat, null)


def calendar_alpha(results: pd.DataFrame, prices: dict[str, pd.DataFrame], factors: pd.DataFrame,
                   config: StudyConfig) -> dict:
    ok = results[results["status"] == "ok"]
    book = calendar_time.simulate_book(ok, prices, factors["RF"], slot_weight=config.slot_weight, costs=config.costs)
    alpha = calendar_time.factor_alpha(book["ret"], factors, FACTOR_COLUMNS, subtract_rf=True)
    return {**alpha, "skipped_positions": book.attrs["skipped"], "mean_invested": float(book["invested"].mean()),
            "days": int(len(book))}


def evaluate(hypothesis: str, selected: pd.DataFrame, family_events: pd.DataFrame, prices: dict[str, pd.DataFrame],
             factors: pd.DataFrame, config: StudyConfig) -> dict:
    assert_development_only(selected, config)
    prices = window_prices(prices, config)
    selected, dropped = restrict_to_window(selected, prices["SPY"].index, config)
    results = run_study(selected, prices, config)
    assert_inside_window(results, config)
    null = pseudo_null(selected, family_events, prices, config)
    calendar = calendar_alpha(results, prices, factors, config)
    short = bool((selected["direction"] < 0).any())
    stage1 = gates.stage1(results, costs=config.costs, hold=config.hold, short=short, null=null,
                          calendar_alpha_t=calendar["alpha_t"])
    terminal = terminal_report(results, config)
    return {"hypothesis": hypothesis, "variant": "v1_horizon", "stage1": stage1, "null": null,
            "calendar_time": calendar, "dropped_outside_window": dropped,
            "status_counts": results["status"].value_counts().to_dict(),
            "truncated": terminal["affected"], "terminal": terminal}


def week6_decision(evaluations: dict[str, dict]) -> dict:
    """Holm across the full seven-hypothesis family; untested members count as p = 1 (conservative)."""
    padded = {}
    for name in FAMILY:
        if name in evaluations:
            padded[name] = evaluations[name]["stage1"]
        else:
            padded[name] = {"net_base": {"p": 1.0}, "passes_before_family_control": False}
    family = gates.family_gate(padded)
    tested = {k: v for k, v in family.items() if k in evaluations}
    passed = [k for k, v in tested.items() if v["passes"]]
    return {"family": tested, "passed": passed,
            "decision": "continue_8k_line" if passed else "stop_8k_price_reaction_line",
            "rule": "week 6: no 8-K item hypothesis passes Stage 1 -> stop the 8-K price-reaction line"}
