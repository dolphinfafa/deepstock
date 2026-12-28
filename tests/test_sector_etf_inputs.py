"""Synthetic sector ETF admission controls. No licensed files required."""
from datetime import date
from decimal import Decimal as D

import numpy as np
import pandas as pd
import pytest

from deepstock.research.portfolio.etf_entitlements import Distribution, Entitlements, receivable_value
from deepstock.research.portfolio.execution import ExecConfig, simulate
from deepstock.research.portfolio.panel import Panel
from deepstock.research.portfolio.synthetic import ZeroCost
from scripts.report_sector_etf_inputs import IN_KIND, distributions, reconcile

DAYS = tuple(map(date.fromisoformat, ("2016-09-19", "2016-09-20", "2016-09-21",
                                     "2016-09-22", "2016-09-23", "2016-09-26")))


def test_cash_claim_survives_sale_and_never_credits_new_buy():
    book = Entitlements(DAYS, tuple(Distribution(s, DAYS[0], DAYS[1], D(".25")) for s in ("A", "B")))
    ex = book.before_open(DAYS[0], {"A": 8})
    assert ex.cash == 0 and receivable_value(ex.unresolved, {}) == 2
    assert book.before_open(DAYS[1], {"B": 8}) == ex
    paid = book.before_open(DAYS[2], {"B": 8})
    assert paid.cash == 2 and not paid.unresolved
    assert book.before_open(DAYS[3], {}).cash == 0


def test_special_distribution_does_not_create_cash_or_parent_shares():
    event = Distribution("XLF", DAYS[0], DAYS[3], D("0.139146"), "XLRE")
    book = Entitlements(DAYS, (event,))
    ex = book.before_open(DAYS[0], {"XLF": 100})
    with pytest.raises(ValueError, match="valuation"):
        receivable_value(ex.unresolved, {})
    assert receivable_value(ex.unresolved, {"XLRE": D(10)}) == D("139.146")
    for d in DAYS[1:4]:
        assert book.before_open(d, {}) == ex
    paid = book.before_open(DAYS[4], {})
    assert paid.shares == {"XLRE": 13} and paid.cash == 0
    assert paid.unresolved[0].units == D(".9146")
    later = book.before_open(DAYS[5], {})
    assert not later.shares and later.unresolved == paid.unresolved


def test_ledger_refuses_duplicates_skips_and_fractional_prior_units():
    action = Distribution("A", DAYS[0], DAYS[-1], D(1))
    with pytest.raises(ValueError, match="duplicate"):
        Entitlements(DAYS, (action, action))
    ledger = Entitlements(DAYS, (action,))
    with pytest.raises(ValueError, match="Skipped"):
        ledger.before_open(DAYS[1], {})
    with pytest.raises(ValueError, match="whole"):
        ledger.before_open(DAYS[0], {"A": 0.5})
    ledger.before_open(DAYS[0], {})
    with pytest.raises(ValueError, match="repeated"):
        ledger.before_open(DAYS[0], {})


def test_distribution_scope_and_special_units():
    row = dict(B="XLF", D="09/19/2016", F="09/22/2016", G="0.139146", H="", I="")
    allowed = {"2016-09-19"}
    result = distributions([row, dict(B="SPY", D="01/02/2025")], allowed)
    assert result == {IN_KIND: ("2016-09-22", D(".139146"))}
    with pytest.raises(ValueError, match="Unverified"):
        distributions([dict(row, G="1")], allowed)
    with pytest.raises(ValueError, match="duplicate"):
        distributions([row, row], allowed)


def test_adjustment_audit_distinguishes_cash_and_in_kind_and_flags_unexplained():
    days = ["2016-09-16", "2016-09-19", "2016-09-20"]
    def bar(raw, adj):
        return dict(close=D(raw), adjusted_close=D(adj), open=D(raw), adjusted_open=D(adj))
    series = dict(zip(days, [bar(100, 99), bar(99, 99), bar(50, 100)]))
    child = {days[0]: bar(10, 10)}
    actions = {IN_KIND: ("2016-09-22", D(".1")), ("SPY", days[1]): ("2016-09-22", D(1))}
    stats = reconcile(days, [0, 2], {"XLF": series, "SPY": series}, actions, child)
    assert stats["unexplained"] == 2
    assert stats["in_kind_within_mill"] == stats["cash_within_mill"] == 1
    assert stats["pay_after_end"] == stats["unpaid_at_next_open"] == 2


def synthetic_book(price_after):
    symbols = pd.Index(["A"])
    dates = pd.to_datetime(DAYS[:4])
    unknown = pd.Series(pd.NaT, index=symbols)
    prices = np.array([100., 100., price_after, price_after])[:, None]
    panel = Panel(dates, symbols, dict(open=prices, close=prices, adj=100 / prices,
                  volume=prices * 1000, amount=prices ** 2 * 1000), unknown, unknown,
                  pd.Series("ETF", index=symbols))
    return simulate(panel, [(0, np.ones(1)), (1, np.zeros(1))],
                    ExecConfig(capital=1000, lot=1, sizing_cost_buffer=0), ZeroCost())


def test_existing_engine_applies_two_for_one_split_before_exit():
    result = synthetic_book(50.)
    assert result.trades.shares.tolist() == [10, 20]
    assert result.trades.date.tolist() == list(pd.to_datetime(DAYS[1:3]))
    assert result.cash.iloc[-1] == 1000


def test_existing_total_return_engine_is_not_whole_share_cash_accounting():
    # Document the admission blocker even when the model has no trading costs.
    result = synthetic_book(99.)
    assert result.trades.shares.iloc[-1] == pytest.approx(1000 / 99)
    assert result.cash.iloc[2] == pytest.approx(1000)
    book = Entitlements(DAYS, (Distribution("A", DAYS[2], DAYS[3], D(1)),))
    for d in DAYS[:2]:
        book.before_open(d, {})
    ex = book.before_open(DAYS[2], {"A": 10})
    assert ex.cash + 10 * 99 == 990
    assert receivable_value(ex.unresolved, {}) == 10
