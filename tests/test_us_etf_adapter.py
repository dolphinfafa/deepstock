"""No live data. Exercise the US panel registration and admission checks."""
from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from deepstock.data.store import DataStore, DataQualityError
from deepstock.research.portfolio.adapters.us import etf_panel, registered_frame
from deepstock.research.portfolio.panel import Panel, PanelError
from deepstock.strategies.us.defensive import frozen_defensive_config
from scripts.prepare_us_sector_panel import check_roundtrip, policy, write_once
from scripts.validate_portfolio_compatibility import check

DAYS = ["2016-09-16", "2016-09-19", "2016-09-20", "2016-09-21"]
NAMES = ["A", "B"]


def frame():
    records = []
    for d in DAYS:
        for name in [*NAMES, "C"]:
            if name == "C" and d == DAYS[0]:
                continue
            child = name == "A" and d == DAYS[1]
            records.append(dict(date=d, symbol=name, open=11., close=12., volume=20., turnover=240.,
                                high=13., low=10., adjusted_open=5.5, adjusted_close=6.,
                                units="0.139146" if child else "", payable=DAYS[-1] if child else "",
                                child="C" if child else ""))
    return pd.DataFrame(records)


def build(data):
    return etf_panel(data, DAYS, NAMES, "C", DAYS[1:], {"input": "sample"})


def test_registered_roundtrip_and_source_identity(tmp_path):
    store = DataStore(tmp_path)
    path = tmp_path / "prices.csv"
    frame().to_csv(path, index=False)
    version = store.import_file(path, dict(market="US", restricted=True, endpoint="sector_etf_development_v1"))
    data = registered_frame(path, version["id"])
    panel, actions = build(data)
    assert panel.shape == (4, 3)
    assert np.isnan(panel["open"][0, 2])
    assert panel["open"][0, 0] == 11 and panel["adj"][1, 1] == .5
    assert len(actions) == 1 and actions[0].per_share == Decimal(".139146")
    assert actions[0].child == "C" and actions[0].symbol == "A"
    panel.save(tmp_path / "panel")
    check_roundtrip(panel, Panel.load(tmp_path / "panel"))
    with pytest.raises(PanelError, match="quality"):
        registered_frame(path, store.import_file(path, {"market": "US"})["id"])
    path.write_bytes(b"changed")
    with pytest.raises(DataQualityError):
        registered_frame(path, version["id"])


@pytest.mark.parametrize(("key", "value"), [("volume", 0), ("close", 10), ("symbol", "UNKNOWN"),
                                              ("date", "2000-12-15"), ("low", 12),
                                              ("adjusted_open", 6), ("units", "1")])
def test_broken_slice_refused(key, value):
    raw = frame()
    raw.at[0, key] = value
    with pytest.raises(ValueError):
        build(raw)


def test_frozen_policy_and_write_once(tmp_path):
    spec = policy()
    assert spec["variant_budget"] == 1 and spec["cutoff"] == "2024-12-31"
    path = tmp_path / "audit.json"
    write_once(path, b"one")
    write_once(path, b"one")
    with pytest.raises(ValueError, match="overwrite"):
        write_once(path, b"two")
    assert path.read_bytes() == b"one"


def test_constant_weight_compatibility_on_independent_synthetic_series():
    dates = pd.bdate_range("2014-01-02", periods=320)
    data = np.random.default_rng(55).normal(0, .01, (len(dates), 7))
    prices = pd.DataFrame(100 * np.exp(np.cumsum(data, axis=0)), index=dates,
                          columns=frozen_defensive_config().symbols)
    assert check(prices)["passed"]
