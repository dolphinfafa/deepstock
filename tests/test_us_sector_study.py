"""Fixed-scope end-to-end tests with simulated prices on the exchange calendar."""
from datetime import date
from decimal import Decimal
import json

import numpy as np
import pandas as pd
import pytest

from deepstock.research import ledger
from deepstock.research.portfolio.book import month_end_rows
from deepstock.research.portfolio.etf_comparison import decision
from deepstock.research.portfolio.etf_entitlements import Distribution
from deepstock.research.portfolio.panel import Panel
from deepstock.strategies.us.sector_rotation import leadership, matched_random
from scripts import prepare_us_sector_panel as admission
from scripts import run_us_sector_study as study
from scripts.verify_us_sector_study import audit
from scripts.report_us_inventory_fields import calendar


def sample(*, zero=False):
    spec = admission.policy()
    days, ends = calendar()
    dates = pd.DatetimeIndex(days)
    names = pd.Index([*reversed(spec["universe"]), "SPY", "XLRE"])
    shape = (len(days), len(names))
    rng = np.random.default_rng(20261228)
    prices = (np.full(shape, 55.) if zero else
              55 * np.exp(np.cumsum(rng.normal(.0001, .01, shape), axis=0)))
    opening = prices * (1. if zero else np.exp(rng.normal(0, .004, shape)))
    empty = pd.Series(pd.NaT, index=names)
    panel = Panel(dates, names, dict(close=prices, open=opening, volume=np.full(shape, 1.e7),
                                   amount=prices * 1.e7, adj=np.ones(shape)), empty, empty,
                  pd.Series("ETF", index=names), {"market": "US", "synthetic": True})
    rows = month_end_rows(dates, start=spec["signal_start"])
    assert rows == ends[:-1]
    index = dates[rows[0] + 1:rows[-1] + 1]
    factors = pd.DataFrame(rng.normal(0., .01, (len(index), 7)), index=index,
                           columns=["Mkt-RF", "SMB", "HML", "RMW", "CMA", "RF", "MOM"])
    actions = (Distribution("XLF", date(2016, 9, 19), date(2016, 9, 22), Decimal(".139146"), "XLRE"),
               Distribution("SPY", date(2018, 6, 15), date(2018, 7, 31), Decimal("1.23")))
    return panel, actions, factors, rows, spec


def test_leadership_calendar_offsets_ties_and_skip_month():
    p, _, _, rows, spec = sample(zero=True)
    first = rows[0]
    assert {p.symbols[i] for i in leadership(p, [first], spec)[0]} == {"XLB", "XLE", "XLF"}
    fields = dict(p.fields)
    close = fields["close"].copy()
    loc = p.symbols.get_loc("XLY")
    close[p.position("2014-01-31"), loc] /= 2
    close[first:, loc] = 0.001
    close[p.position("2014-12-31"), p.symbols.get_loc("XLU")] *= 3
    close[p.position("2014-12-31"), -2:] *= 5
    modified = Panel(p.dates, p.symbols, dict(fields, close=close), p.list_date, p.delist_date,
                     p.board, p.manifest)
    assert {p.symbols[i] for i in leadership(modified, [first], spec)[0]} == {"XLY", "XLU", "XLB"}
    with pytest.raises(ValueError, match="month"):
        leadership(modified, [first - 1], spec)


def test_random_controls_match_overlap_without_reusing_observed_names():
    observed = [(0, 1, 2), (3, 4, 5), (3, 4, 5), (4, 5, 6), (2, 3, 4)]
    def sample_controls():
        return matched_random(observed, tuple(range(9)), np.random.default_rng(42))
    actual = sample_controls()
    assert actual == sample_controls() and actual != observed
    assert all(len(set(t)) == 3 and set(t) <= set(range(9)) for t in actual)
    assert [len(set(a) & set(b)) for a, b in zip(actual, actual[1:])] == [0, 3, 2, 1]


def test_thresholds_cannot_substitute_for_each_other():
    spec = admission.policy()
    cases = {c: {n: dict(cagr=.2 if n == "rotation" else .1, drawdown=-.1)
                 for n in study.NAMES} for c in spec["gates"]["positive_cagr_edge_vs_both"]}
    prior = dict(hac_t=2, positive_years=6, arithmetic_excess_pa=.1, n=118,
                 folds={str(i): {} for i in range(2015, 2025)})
    assert decision(cases, prior, [0.] * 1000, spec)["outcome"] == "review_only"
    assert decision(cases, prior, [.1] * 1000, spec)["outcome"] == "shelve"
    assert decision(cases, dict(prior, hac_t=1.99), [0.] * 1000, spec)["outcome"] == "shelve"
    cases["delayed_stress"]["spy"]["cagr"] = .2
    assert decision(cases, prior, [0.] * 1000, spec)["outcome"] == "shelve"
    with pytest.raises(ValueError, match="Incomplete"):
        decision(cases, prior, [0.] * 999, spec)


def test_one_shot_synthetic_ledger_and_offline_verification(tmp_path, monkeypatch):
    panel, actions, factors, rows, spec = sample()
    spec["controls"]["draws"] = 4
    monkeypatch.setattr(admission, "policy", lambda: spec)
    monkeypatch.setattr(admission, "clean_head", lambda: "0" * 40)
    monkeypatch.setattr(admission, "RECEIPT", tmp_path / "admission")
    admission.RECEIPT.write_bytes(b"example")
    monkeypatch.setattr(study, "ADMISSION_SHA", study.digest(admission.RECEIPT))
    monkeypatch.setattr(study, "OUTPUT", tmp_path / "trial")
    monkeypatch.setattr(study, "LEDGER", tmp_path / "test.jsonl")
    monkeypatch.setattr(study, "admission_check", lambda: ({"data_versions": {"synthetic": True}},
                                                          [panel, actions, factors, rows]))
    row = study.run()
    assert row == study.verify()
    assert row["result"]["primary"]["n"] == 118
    assert row["result"]["diagnostics"]["static_triples"]["count"] == 84
    assert row["result"]["matched"]["draws"] == 4
    assert row["result"]["comparisons"]["base"]["equal"]["cost_usd"] > 0
    assert len(row["result"]["checks"]) == 12
    saved = json.loads((study.OUTPUT / "evidence.json").read_bytes())
    assert audit(row, saved, panel, actions, rows, spec)["verified"]
    saved["books"]["stress"]["spy"]["cash"][3] += .01
    with pytest.raises(ValueError, match="cash"):
        audit(row, saved, panel, actions, rows, spec)
    with pytest.raises(ledger.LedgerError, match="duplicate"):
        study.run()
    (study.OUTPUT / "evidence.json").write_text("tampered")
    with pytest.raises(ledger.LedgerError, match="differs"):
        study.verify()


def test_no_restart_on_partial_run(tmp_path):
    study.claim_trial(tmp_path / "ledger", tmp_path / "trial")
    with pytest.raises(ledger.LedgerError):
        study.claim_trial(tmp_path / "ledger", tmp_path / "trial")


def test_recorded_development_receipt_is_bound_to_the_reviewed_panel(tmp_path):
    receipt = admission.pinned(admission.DOCS / "us-sector-admission-20261228.json", study.ADMISSION_SHA)
    aggregate = json.loads((admission.DOCS / "us-sector-results-20261228.json").read_bytes())
    path = tmp_path / "aggregate.jsonl"
    path.write_text(json.dumps(aggregate, allow_nan=False) + "\n", encoding="utf8")
    row, = ledger.verify(path)
    assert row["data_versions"] == receipt["data_versions"]
    assert (row["review_commit"], row["admission_sha256"]) == (study.REVIEW, study.ADMISSION_SHA)
    assert row["policy_sha256"] == admission.POLICY_SHA
    assert row["stage"] == "stage1" and row["sequence"] == 0
    assert row["result"]["outcome"] == "shelve"
    assert row["result"]["primary"]["n"] == 118
    assert row["result"]["matched"]["draws"] == 1000
    assert [key for key, passed in row["result"]["checks"].items() if passed] == ["drawdown"]
