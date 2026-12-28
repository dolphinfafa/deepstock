from collections import Counter

import numpy as np
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_monthly_indicator_replay import (
    DAILY, FLAGS, FLOATS, GAP, audit, compare, counts, detached, pin, reconstruct, replay,
)


def arrays():
    return {**{k: np.array([np.nan, 1.]) for k in FLOATS}, **{k: np.zeros(2, bool) for k in FLAGS}}


@pytest.mark.parametrize("k", FLOATS + FLAGS)
def test_differences_are_limited_to_the_requested_field_and_name(k):
    a, b = arrays(), arrays()
    assert compare(a, b, 0, []) == []
    b[k][0] = 1
    assert compare(a, b, 0, [k]) == [k]
    with pytest.raises(DataQualityError):
        compare(a, b, 0, [])
    b[k][1] = 0 if k in FLOATS else 1
    with pytest.raises(DataQualityError):
        compare(a, b, 0, [k])


def test_reasons_are_not_fungible():
    old = Counter(invalid_basic=1, withheld_opens=2)
    audit(old, Counter(withheld_opens=2), "exercise")
    assert old["invalid_basic"] == 1
    for new, label in [(Counter(withheld_opens=1), "exercise"), (old, "exercise"),
                       (Counter(withheld_opens=2), "restriction")]:
        with pytest.raises(DataQualityError):
            audit(old, new, label)


def test_single_session_repair_retains_blocked_open():
    day, sym = "20200930", "603882.SH"
    key = dict(ts_code=sym, trade_date=day)
    bar = dict(key, open=1., low=1., high=1., close=1., vol=4594875.77, amount=50.)
    basic = dict(key, total_share=45788.4577, float_share=45948.7577, turnover_rate=100.,
                 total_mv=45788.4577, circ_mv=45948.7577)
    raw = {k: [] for k in DAILY}
    raw.update(daily=[bar], daily_basic=[basic], suspend_d=[dict(key, suspend_type="S", suspend_timing=None)])
    p = reconstruct(bar, basic, as_of=day)
    row = dict(symbol=sym, day=day, before=basic, proposed=detached(bar, basic, p, as_of=day),
               direct=True, bar=pin(bar), daily=True, issue="exercise")
    args = (sym, day, raw, [sym], np.array([True]))
    result = replay(*args, row)
    assert result["old"]["invalid_basic"] == 1 and not result["new"].get("invalid_basic")
    assert counts([result])["withheld"] == 1 and counts([result])["cutoff"]["turnover"] == 1
    for stale in [None, dict(row, daily=False), dict(row, proposed=basic), dict(row, bar="changed")]:
        with pytest.raises(DataQualityError):
            replay(*args, stale)


def test_halt_is_never_filled():
    sym, day = GAP
    raw = {k: [] for k in DAILY}
    raw["suspend_d"] = [dict(ts_code=sym, trade_date=day, suspend_type="S", suspend_timing=None)]
    args = sym, day, raw, [sym], np.array([True]), None
    assert replay(*args)["status"] == "halt"
    raw["suspend_d"].clear()
    with pytest.raises(DataQualityError):
        replay(*args)
