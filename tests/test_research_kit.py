"""Research kit v1: statistics, event returns, nulls, ledger, PIT guards, factors, lexicon.

The synthetic recovery and false-positive tests are the M1 acceptance checks
(a) and (b) of the US SEC event history plan.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import math

import numpy as np
import pandas as pd
import pytest

from deepstock.research import calendar_time, factors, gates, ledger, lexicon, nulls, pit, stats
from deepstock.research.eventstudy import BetaPolicy, CostPolicy, event_return, event_study, prepare_prices


# ---------- synthetic market ----------

def synthetic_panel(n_symbols=40, n_days=700, seed=1, betas=None):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2015-01-02", periods=n_days)
    market_ret = rng.normal(0.0004, 0.01, n_days)
    panel = {"SPY": _frame(dates, market_ret, rng, gap_sd=0.002)}
    symbols = [f"S{i:03d}" for i in range(n_symbols)]
    for i, symbol in enumerate(symbols):
        beta = 1.0 if betas is None else betas[i]
        ret = beta * market_ret + rng.normal(0, 0.02, n_days)
        panel[symbol] = _frame(dates, ret, rng)
    return panel, symbols, dates


def _frame(dates, ret, rng, gap_sd=0.004):
    close = 50 * np.cumprod(1 + ret)
    open_ = close / (1 + ret) * (1 + rng.normal(0, gap_sd, len(ret)))  # open near prior close
    open_ = np.where(open_ > 0, open_, close)
    frame = pd.DataFrame({"date": dates, "open": open_, "close": close, "adjusted_open": open_,
                          "adjusted_close": close, "volume": 1e6})
    return prepare_prices(frame)


def inject(panel, symbol, session, effect, hold=5):
    """Add ``effect`` to the open(t)->close(t+hold-1) return by scaling closes from t on."""
    frame = panel[symbol]
    pos = frame.index.get_loc(session)
    end = pos + hold - 1
    factor = 1 + effect
    cols = ["close", "adjusted_close"]
    frame.iloc[end:, [frame.columns.get_loc(c) for c in cols]] *= factor
    later = ["open", "adjusted_open"]
    frame.iloc[end + 1:, [frame.columns.get_loc(c) for c in later]] *= factor


def random_events(symbols, dates, n, rng, start=80, tail=10):
    rows = []
    for _ in range(n):
        rows.append({"symbol": symbols[int(rng.integers(len(symbols)))],
                     "session": dates[int(rng.integers(start, len(dates) - tail))]})
    return pd.DataFrame(rows).drop_duplicates(["symbol", "session"]).reset_index(drop=True)


# ---------- stats ----------

def test_clustered_mean_matches_iid_when_singletons():
    x = np.random.default_rng(0).normal(1, 2, 400)
    r = stats.clustered_mean(x)
    assert r.mean == pytest.approx(x.mean())
    assert r.se == pytest.approx(x.std(ddof=1) / math.sqrt(400), rel=0.02)


def test_clustered_mean_widens_for_common_shocks():
    rng = np.random.default_rng(1)
    clusters = np.repeat(np.arange(50), 10)
    x = rng.normal(0, 1, 50)[clusters] + rng.normal(0, 0.2, 500)
    assert stats.clustered_mean(x, clusters).se > 2.5 * stats.clustered_mean(x).se


def test_small_samples_refused():
    with pytest.raises(ValueError):
        stats.clustered_mean([1.0] * 10)


def test_ols_recovers_coefficients_and_hac_runs():
    rng = np.random.default_rng(2)
    x = rng.normal(size=500)
    y = 0.5 + 2.0 * x + rng.normal(scale=0.1, size=500)
    r = stats.ols(y, x, ["x"], hac_lags=stats.newey_west_lags(500))
    assert r.get("const")["coef"] == pytest.approx(0.5, abs=0.02)
    assert r.get("x")["coef"] == pytest.approx(2.0, abs=0.02)


def test_holm_and_bh_reference_values():
    p = [0.01, 0.04, 0.03, 0.005]
    assert stats.holm(p) == pytest.approx([0.03, 0.06, 0.06, 0.02])
    assert stats.benjamini_hochberg(p) == pytest.approx([0.02, 0.04, 0.04, 0.02])


def test_deflated_sharpe_falls_with_trials():
    one = stats.deflated_sharpe(0.1, 1000, 1, 0.002)
    many = stats.deflated_sharpe(0.1, 1000, 50, 0.002)
    assert one["probability"] > many["probability"]
    assert many["benchmark_sharpe"] > 0


def test_minimum_detectable_effect_matches_plan_table():
    assert stats.minimum_detectable_effect(0.045, 150) == pytest.approx(0.011, abs=0.0005)
    assert stats.minimum_detectable_effect(0.045, 2000) == pytest.approx(0.003, abs=0.0002)


# ---------- event returns ----------

def test_event_return_beta_and_costs():
    panel, symbols, dates = synthetic_panel(n_symbols=1, betas=[1.5])
    r = event_return(panel, symbols[0], dates[200])
    assert r.status == "ok"
    assert r.beta == pytest.approx(0.67 * 1.5 + 0.33, abs=0.25)
    assert r.exit_session == dates[204].date().isoformat()
    costs = CostPolicy()
    assert costs.round_trip("base", False, 5, False) == pytest.approx(0.0020)
    assert costs.round_trip("stress", False, 5, False) == pytest.approx(0.0045)
    assert costs.round_trip("base", True, 5, False) == pytest.approx(0.0060)
    assert costs.round_trip("base", False, 5, True) > 0.0020


def test_event_return_statuses_are_explicit():
    panel, symbols, dates = synthetic_panel(n_symbols=1)
    assert event_return(panel, symbols[0], dates[10]).status == "beta_insufficient"
    assert event_return(panel, symbols[0], dates[-2]).status == "horizon_incomplete"
    assert event_return(panel, "MISSING", dates[200]).status == "no_price_history"
    panel[symbols[0]] = panel[symbols[0]].drop(dates[200])
    assert event_return(panel, symbols[0], dates[200]).status == "unpriceable_entry"


def test_delisting_truncates_and_terminal_stress_is_adverse():
    panel, symbols, dates = synthetic_panel(n_symbols=1)
    panel[symbols[0]] = panel[symbols[0]].loc[: dates[202]]
    events = pd.DataFrame({"symbol": [symbols[0]], "session": [dates[200]]})
    long_ = event_study(events, panel, direction=1).iloc[0]
    short = event_study(events, panel, direction=-1).iloc[0]
    assert bool(long_["truncated"]) and long_["exit_session"] == dates[202].date().isoformat()
    assert long_["signed_terminal_stress_net"] < long_["signed_net_stress"]
    assert short["signed_terminal_stress_net"] < short["signed_net_stress"]


def test_injected_effect_is_recovered_with_expected_t():
    """M1 acceptance (a): 0.5% effect on about 2,000 events; t within +/-0.5 of theory."""
    panel, symbols, dates = synthetic_panel(n_symbols=200, n_days=900, seed=3)
    rng = np.random.default_rng(4)
    events = random_events(symbols, dates, 2100, rng)
    for record in events.to_dict("records"):
        inject(panel, record["symbol"], record["session"], 0.005)
    out = event_study(events, panel)
    ok = out[out.status == "ok"]
    test = stats.clustered_mean(ok["signed_gross"], ok["session"])
    sd = ok["signed_gross"].std(ddof=1)
    theory = 0.005 / (sd / math.sqrt(len(ok)))
    assert test.mean == pytest.approx(0.005, abs=0.0015)
    assert abs(test.t - theory) <= 0.5 + abs(test.mean - 0.005) / test.se


def test_false_positive_rate_near_nominal():
    """M1 acceptance (b): with no effect, |t| > 1.96 in about 5% of 200 runs (+/- 1.5pp tolerance band widened for MC error)."""
    rng = np.random.default_rng(5)
    rejections = 0
    for _ in range(200):
        x = rng.normal(0, 0.045, 400)
        rejections += abs(stats.clustered_mean(x).t) > 1.96
    rate = rejections / 200
    assert 0.02 <= rate <= 0.08  # Monte Carlo SE of a 5% rate with 200 runs is 1.5pp


def test_event_level_false_positive_rate_on_synthetic_prices():
    panel, symbols, dates = synthetic_panel(n_symbols=100, n_days=700, seed=6)
    rng = np.random.default_rng(7)
    rejections, runs = 0, 60
    for _ in range(runs):
        events = random_events(symbols, dates, 300, rng)
        ok = event_study(events, panel).query("status == 'ok'")
        rejections += abs(stats.clustered_mean(ok["signed_gross"], ok["session"]).t) > 1.96
    assert rejections / runs <= 0.15


# ---------- nulls ----------

def test_pseudo_events_respect_guard_and_radius():
    panel, symbols, dates = synthetic_panel(n_symbols=3, n_days=600)
    events = pd.DataFrame({"symbol": [symbols[0]] * 2, "session": [dates[300], dates[320]]})
    exclusions = {symbols[0]: set(events["session"])}
    draw = nulls.pseudo_event_sessions(events, dates, exclusions, np.random.default_rng(0), radius=50, guard=10)
    position = {d: i for i, d in enumerate(dates)}
    for session, real in zip(draw["session"], draw["real_session"]):
        assert abs(position[session] - position[real]) <= 50
        assert all(abs(position[session] - position[e]) > 10 for e in exclusions[symbols[0]])


def test_null_percentile_detects_real_effect():
    null = np.random.default_rng(1).normal(0, 1, 1000)
    assert nulls.null_percentile(3.0, null)["passes_p95"]
    assert not nulls.null_percentile(0.0, null)["passes_p95"]
    assert nulls.null_percentile(-3.0, null, direction=-1)["passes_p95"]


# ---------- ledger ----------

def test_ledger_chain_budget_and_tamper_detection(tmp_path):
    path = tmp_path / "trials.jsonl"
    base = {"stage": "stage1", "policy_id": "p", "data_versions": ["v"], "code_commit": "c", "result": {"t": 1}}
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "a"}, budgets={"H1": 2})
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "b"}, budgets={"H1": 2})
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "secondary"}, budgets={"H1": 2})
    with pytest.raises(ledger.LedgerError, match="budget"):
        ledger.append(path, {**base, "hypothesis": "H1", "variant": "c"}, budgets={"H1": 2})
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "c", "amendment_id": "A1"}, budgets={"H1": 2},
                  amendments={"A1": {"hypothesis": "H1"}})
    with pytest.raises(ledger.LedgerError, match="preregistered"):
        ledger.append(path, {**base, "hypothesis": "H9", "variant": "a"}, budgets={"H1": 2})
    assert ledger.trial_count(path) == 3
    lines = path.read_text().splitlines()
    row = json.loads(lines[1]); row["result"] = {"t": 9}
    lines[1] = json.dumps(row)
    path.write_text("\n".join(lines) + "\n")
    with pytest.raises(ledger.LedgerError):
        ledger.verify(path)


# ---------- PIT guards ----------

def test_leakage_guards_fail_on_deliberate_leak():
    """M1 acceptance (d): the assertions fail on a deliberately leaked fixture."""
    frame = pd.DataFrame({"available": ["2020-01-02T14:00:00Z", "2020-01-03T13:59:00Z"],
                          "cutoff": ["2020-01-02T14:00:00Z", "2020-01-03T14:00:00Z"]})
    with pytest.raises(pit.LeakageError):
        pit.assert_available_before(frame, "available", "cutoff")
    pit.assert_available_before(frame.iloc[1:], "available", "cutoff")
    with pytest.raises(pit.LeakageError):
        pit.assert_prices_not_before(["2020-01-02", "2020-01-06"], "2020-01-03")
    membership = {"A": [{"start": "2019-01-01", "end": "2019-12-31"}]}
    pit.assert_members(pd.DataFrame({"symbol": ["A"], "session": ["2019-06-03"]}), membership)
    with pytest.raises(pit.LeakageError):
        pit.assert_members(pd.DataFrame({"symbol": ["A"], "session": ["2020-01-02"]}), membership)


@pytest.mark.parametrize("day", [
    pd.Timestamp("2019-01-01"), pd.Timestamp("2019-12-31 22:00", tz="America/New_York"),
    np.datetime64("2019-12-31"), datetime(2019, 6, 3), datetime(2019, 6, 3).date(), "2019-06-03",
])
def test_inclusive_membership_preserves_session_label(day):
    assert pit.is_member([{"start": "2019-01-01", "end": "2019-12-31"}], day)


def test_event_frame_uses_real_timestamp_dtype_and_missing_membership_fails():
    members = {"A": [{"start": "2019-01-01", "end": "2019-12-31"}]}
    frame = pd.DataFrame({"symbol": ["A", "A"], "session": pd.to_datetime(["2019-01-01", "2019-12-31"])})
    pit.assert_members(frame, members)
    for bad in (pd.Timestamp("2020-01-01"), pd.NaT, None, "NaT"):
        with pytest.raises(pit.LeakageError):
            pit.assert_members(frame.assign(session=bad), members)


# ---------- gates and calendar time ----------

def test_stage1_gate_passes_strong_effect_and_kills_none():
    panel, symbols, dates = synthetic_panel(n_symbols=200, n_days=900, seed=8)
    rng = np.random.default_rng(9)
    events = random_events(symbols, dates, 1500, rng)
    for record in events.to_dict("records"):
        inject(panel, record["symbol"], record["session"], 0.02)
    strong = gates.stage1(event_study(events, panel), null={"passes_p95": True}, calendar_alpha_t=3.0)
    assert strong["passes_before_family_control"]
    panel2, symbols2, dates2 = synthetic_panel(n_symbols=200, n_days=900, seed=10)
    none = gates.stage1(event_study(random_events(symbols2, dates2, 1500, rng), panel2),
                        null={"passes_p95": False}, calendar_alpha_t=0.1)
    assert not none["passes_before_family_control"]
    family = gates.family_gate({"H1": strong, "H2": none})
    assert family["H1"]["passes"] and not family["H2"]["passes"]


def test_calendar_time_alpha_on_injected_drift():
    panel, symbols, dates = synthetic_panel(n_symbols=100, n_days=700, seed=11)
    rng = np.random.default_rng(12)
    events = random_events(symbols, dates, 1200, rng)
    for record in events.to_dict("records"):
        inject(panel, record["symbol"], record["session"], 0.01)
    out = event_study(events, panel).query("status == 'ok'").assign(direction=1)
    rf = pd.Series(0.0, index=dates)
    book = calendar_time.simulate_book(out, panel, rf, slot_weight=0.02, costs=CostPolicy())
    spy = panel["SPY"]["adjusted_close"].pct_change().rename("Mkt-RF").to_frame().assign(RF=0.0)
    result = calendar_time.factor_alpha(book["ret"], spy)
    assert result["alpha_daily"] > 0 and result["alpha_t"] > 2


def _flat_panel(prices_by_symbol, dates):
    panel = {}
    for symbol, (opens, closes) in prices_by_symbol.items():
        frame = pd.DataFrame({"date": dates, "open": opens, "close": closes, "adjusted_open": opens,
                              "adjusted_close": closes, "volume": 1e6})
        panel[symbol] = prepare_prices(frame)
    return panel


def test_book_accounting_costs_cash_days_and_exit_at_close():
    dates = pd.bdate_range("2020-01-06", periods=6)
    panel = _flat_panel({"SPY": ([100] * 6, [100] * 6),
                         "A": ([10, 10, 10, 11, 11, 11], [10, 10, 11, 11, 12, 12])}, dates)
    rf = pd.Series(0.0001, index=dates)
    positions = pd.DataFrame([{"symbol": "A", "session": dates[1], "exit_session": dates[4], "direction": 1,
                               "large_gap": False, "truncated": False},
                              {"symbol": "SPY", "session": dates[0], "exit_session": dates[0], "direction": 1,
                               "large_gap": False, "truncated": False}])
    costs = CostPolicy()
    book = calendar_time.simulate_book(positions, panel, rf, slot_weight=0.5, costs=costs)
    assert list(book.index) == list(dates[:5])  # span from first entry to last exit, cash days included
    # Day 0: SPY round trip at 100 -> 100 pays entry 12.5 bp + exit 7.5 bp on 0.5 notional, cash earns rf.
    nav0 = 1.0 * 1.0001 - 0.5 * 0.00125 - 0.5 * 0.00075
    assert book["nav"].iloc[0] == pytest.approx(nav0)
    # Day 1: A bought at the open (10) with half of NAV, marked at 10.
    notional = 0.5 * nav0
    cash1 = nav0 * 1.0001 - notional * (1 + 0.00125)
    assert book["nav"].iloc[1] == pytest.approx(cash1 + notional)
    # Day 4: A sold at the official close (12), paying exit costs.
    cash4 = cash1 * 1.0001 ** 3 + notional * 1.2 * (1 - 0.00075)
    assert book["nav"].iloc[4] == pytest.approx(cash4)
    assert book["positions"].iloc[4] == 0 and book["invested"].iloc[2] > 0


def test_book_short_borrow_capacity_and_terminal_stress():
    dates = pd.bdate_range("2020-01-06", periods=4)
    panel = _flat_panel({"SPY": ([100] * 4, [100] * 4), "B": ([20] * 4, [20, 18, 18, 18]),
                         "C": ([50] * 4, [50] * 4)}, dates)
    rf = pd.Series(0.0, index=dates)
    short = pd.DataFrame([{"symbol": "B", "session": dates[0], "exit_session": dates[1], "direction": -1,
                           "large_gap": False, "truncated": False}])
    whole = calendar_time.simulate_book(short, panel, rf, slot_weight=1.0, costs=CostPolicy())
    assert whole.attrs["skipped"] == 1  # a 100% slot cannot also pay its entry cost: never levered
    book = calendar_time.simulate_book(short, panel, rf, slot_weight=0.5, costs=CostPolicy())
    borrow = 50 / 10_000 / 252
    expected = 1 + 0.5 * (-0.00125 - 2 * borrow + 0.1 - 0.9 * 0.00075)
    assert book["nav"].iloc[-1] == pytest.approx(expected)
    crowded = pd.DataFrame([{"symbol": s, "session": dates[0], "exit_session": dates[2], "direction": 1,
                             "large_gap": False, "truncated": False} for s in ("B", "C")])
    full = calendar_time.simulate_book(crowded, panel, rf, slot_weight=0.9, costs=CostPolicy())
    assert full.attrs["skipped"] == 1  # no leverage: the second position does not fit
    truncated = crowded.iloc[[1]].assign(truncated=True)
    base = calendar_time.simulate_book(truncated, panel, rf, slot_weight=0.5, costs=CostPolicy(), tier="base")
    stress = calendar_time.simulate_book(truncated, panel, rf, slot_weight=0.5, costs=CostPolicy(), tier="stress")
    assert stress["nav"].iloc[-1] < base["nav"].iloc[-1] - 0.5 * 0.29


def test_book_requires_risk_free_for_every_session():
    dates = pd.bdate_range("2020-01-06", periods=3)
    panel = _flat_panel({"SPY": ([100] * 3, [100] * 3)}, dates)
    positions = pd.DataFrame([{"symbol": "SPY", "session": dates[0], "exit_session": dates[2], "direction": 1,
                               "large_gap": False, "truncated": False}])
    with pytest.raises(ValueError, match="Risk-free"):
        calendar_time.simulate_book(positions, panel, pd.Series(0.0, index=dates[:2]), slot_weight=0.5, costs=CostPolicy())


# ---------- factors and lexicon ----------

FRENCH = """This file was created by CMPT_ME_BEME_OP_INV_RETS_DAILY using the 202610 CRSP database.
The 1-month TBill rate data until 202405 ...

,Mkt-RF,SMB,HML,RMW,CMA,RF
20150102,  -0.12,  -0.34,   0.10,  0.05, -0.02,  0.000
20150105,  -1.84,   0.30,  -0.66,  0.20,  0.11,  0.000

Copyright 2026 Kenneth R. French
"""


def test_french_parser_scales_percent_and_stops_at_blank():
    frame = factors.parse_french_daily(FRENCH)
    assert list(frame.columns) == ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF"]
    assert frame.loc["2015-01-05", "Mkt-RF"] == pytest.approx(-0.0184)
    assert len(frame) == 2


def test_lexicon_respects_as_of_year():
    master = "Word,Negative,Positive,Uncertainty,Litigious,Strong_Modal,Weak_Modal,Constraining\n" \
             "LOSS,2009,0,0,0,0,0,0\nGAIN,0,2009,0,0,0,0,0\nNEWBAD,2020,0,0,0,0,0,0\nOLDBAD,-2018,0,0,0,0,0,0\n"
    lex = lexicon.Lexicon.from_master_csv(master)
    assert lex.words("Negative", 2016) == {"LOSS", "OLDBAD"}
    assert lex.words("Negative", 2021) == {"LOSS", "NEWBAD"}
    result = lexicon.tone("Gain gain, loss and newbad.", lex, 2016)
    assert result["positive"] == 2 and result["negative"] == 1
    assert result["net_tone"] == pytest.approx(1 / 3)


def test_ledger_one_shot_holdout(tmp_path):
    path = tmp_path / "trials.jsonl"
    budgets = {"H1": 4, "H2": 4}
    base = {"policy_id": "p", "data_versions": ["v"], "code_commit": "c", "result": {"t": 3.1}}
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "stage1"}, budgets=budgets)
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "b", "stage": "stage1"}, budgets=budgets)
    with pytest.raises(ledger.LedgerError, match="prior freeze"):
        ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "holdout", "policy_sha256": "x"},
                      budgets=budgets)
    with pytest.raises(ledger.LedgerError, match="policy_sha256"):
        ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "freeze"}, budgets=budgets)
    with pytest.raises(ledger.LedgerError, match="evaluated in development"):
        ledger.append(path, {**base, "hypothesis": "H1", "variant": "z", "stage": "freeze", "policy_sha256": "x"},
                      budgets=budgets)
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "freeze", "policy_sha256": "x"},
                  budgets=budgets)
    for stage in ("stage1", "secondary", "ai", "freeze"):
        with pytest.raises(ledger.LedgerError, match="frozen"):
            ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": stage, "policy_sha256": "x"},
                          budgets=budgets)
    with pytest.raises(ledger.LedgerError, match="frozen variant"):
        ledger.append(path, {**base, "hypothesis": "H1", "variant": "b", "stage": "holdout", "policy_sha256": "x"},
                      budgets=budgets)
    with pytest.raises(ledger.LedgerError, match="frozen variant"):
        ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "holdout", "policy_sha256": "y"},
                      budgets=budgets)
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "holdout", "policy_sha256": "x"},
                  budgets=budgets)
    with pytest.raises(ledger.LedgerError, match="Holdout already run"):
        ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "holdout", "policy_sha256": "x"},
                      budgets=budgets)
    ledger.append(path, {**base, "hypothesis": "H1", "variant": "a", "stage": "post_cutoff"}, budgets=budgets)
    ledger.append(path, {**base, "hypothesis": "H2", "variant": "a", "stage": "stage1"}, budgets=budgets)
    with pytest.raises(ledger.LedgerError, match="Unknown stage"):
        ledger.append(path, {**base, "hypothesis": "H2", "variant": "a", "stage": "replay"}, budgets=budgets)
    assert len(ledger.verify(path)) == 6


# ---------- SEC fair access ----------

class _Resp:
    def __init__(self, status):
        self.http_status, self.capture_version, self.observed_at, self.body = status, "cap", None, ""


class _SecStub:
    def __init__(self, statuses):
        self.statuses, self.requests = list(statuses), 0

    def enabled(self):
        return True, "ok"

    def get(self, endpoint, url):
        self.requests += 1
        return _Resp(self.statuses.pop(0))


def _fair(tmp_path, statuses, clock=None):
    from deepstock.strategies.us.sec_events.fair_access import FairAccessClient
    sleeps = []
    now = clock or (lambda: datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc))
    return FairAccessClient(_SecStub(statuses), tmp_path / "cool.json", sleep=sleeps.append, now=now), sleeps


def test_fair_access_403_stops_and_cools_down(tmp_path):
    from deepstock.strategies.us.sec_events.fair_access import SecAccessStopped
    client, sleeps = _fair(tmp_path, [403, 200])
    with pytest.raises(SecAccessStopped, match="403"):
        client.get("daily-form-index", "https://www.sec.gov/x")
    assert client.client.requests == 1 and sleeps == []
    with pytest.raises(SecAccessStopped, match="cool-down"):
        client.get("daily-form-index", "https://www.sec.gov/x")
    assert client.client.requests == 1  # no request inside the cool-down
    later, _ = _fair(tmp_path, [200], clock=lambda: datetime(2026, 12, 8, 15, 16, tzinfo=timezone.utc))
    assert later.get("x", "https://www.sec.gov/x").http_status == 200


def test_fair_access_429_backs_off_then_stops(tmp_path):
    from deepstock.strategies.us.sec_events.fair_access import SecAccessStopped
    client, sleeps = _fair(tmp_path, [429, 503, 200])
    assert client.get("x", "https://www.sec.gov/x").http_status == 200 and sleeps == [60, 120]
    client, sleeps = _fair(tmp_path / "b", [429] * 5)
    with pytest.raises(SecAccessStopped, match="429"):
        client.get("x", "https://www.sec.gov/x")
    assert sleeps == [60, 120, 240, 480] and (tmp_path / "b" / "cool.json").exists()


def test_fair_access_server_error_fails_item_only(tmp_path):
    from deepstock.data.sec_edgar import SecRequestFailed
    client, sleeps = _fair(tmp_path, [500] * 5)
    with pytest.raises(SecRequestFailed):
        client.get("x", "https://www.sec.gov/x")
    assert not (tmp_path / "cool.json").exists() and client.get is not None
    ok, _ = _fair(tmp_path, [404])
    assert ok.get("x", "https://www.sec.gov/x").http_status == 404
