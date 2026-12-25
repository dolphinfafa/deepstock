"""Synthetic checks for the fixed Defensive attribution."""
import numpy as np
import pandas as pd
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_defensive_attribution import benchmark_context, daily_components, summarize, windows


def reports():
    dates = pd.date_range("2020-01-01", periods=3)
    prices = pd.DataFrame(100., dates, columns="SPY QQQ IWM TLT IEF GLD SHY".split())
    prices["GLD"] = [100., 120., 108.]
    prices["SPY"] = [100., 110., 121.]
    target = prices * 0.
    target["GLD"], target["SHY"] = 0.2, 0.8
    executed = target.shift(1, fill_value=0.)
    table = pd.DataFrame({
        "portfolio_gross_return": [0, .04, -.02], "transaction_cost": [0, .0005, 0],
        "turnover": [0, .5, 0], "portfolio_net_return": [0, .0395, -.02],
        "portfolio_equity": [1, 1.0395, 1.0395 * .98], "benchmark_equity": [1, 1.1, 1.21]}, index=dates)
    return prices, target, executed, table


def test_linking_uses_start_of_day_capital_and_prior_close():
    pieces = daily_components(*reports())
    row = summarize(pieces.iloc[1:])
    assert row["benchmark"] == pytest.approx(.21)
    assert row["net"] == pytest.approx(1.0395 * .98 - 1)
    assert row["gross"] == pytest.approx(1.04 * .98 - 1)
    assert row["contribution"]["gold"] == pytest.approx(.04 - 1.0395 * .02)
    assert row["contribution"]["fees"] == pytest.approx(-.0005)
    assert row["contribution"]["equities"] == 0.
    assert sum(row["contribution"].values()) == pytest.approx(row["net"])


@pytest.mark.parametrize("which,column,value", [
    (0, "SPY", np.nan), (0, "TLT", 0), (1, "GLD", .22), (2, "SHY", .5),
    (3, "transaction_cost", 0), (3, "portfolio_equity", 1), (3, "turnover", 0),
])
def test_inconsistent_artifacts_stop(which, column, value):
    items = reports()
    items[which].loc[items[which].index[1], column] = value
    with pytest.raises(DataQualityError):
        daily_components(*items)


def test_misaligned_clocks_and_missing_windows_stop():
    prices, targets, executed, daily = reports()
    with pytest.raises(DataQualityError):
        daily_components(prices.iloc[::-1], targets, executed, daily)
    with pytest.raises(DataQualityError):
        windows(daily_components(*reports()), pd.DataFrame())


def test_benchmark_sign_includes_ties_and_gross_losses():
    rows = [dict(benchmark=-.08, gross=-.02, net=-.03), dict(benchmark=0, gross=.01, net=0),
            dict(benchmark=.05, gross=0, net=-.01)]
    groups = benchmark_context(rows)
    assert groups["down"] == dict(windows=1, negative_net=1, negative_gross=1, ahead=1)
    assert groups["flat"] == dict(windows=1, negative_net=0, negative_gross=0, ahead=0)
    assert groups["up"] == dict(windows=1, negative_net=1, negative_gross=0, ahead=0)
    with pytest.raises(DataQualityError):
        benchmark_context([dict(benchmark=float("nan"), gross=0, net=0)])
