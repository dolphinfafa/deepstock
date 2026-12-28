"""Boundary tests for the December 28 count-only cycle."""
from datetime import date, timedelta
from hashlib import sha256
from pathlib import Path

import numpy as np
import pytest

from deepstock.strategies.cn.auction.forward import _command_lock
from scripts.report_c1_materiality import POLICY, difference, path, turnover
from scripts.report_h7_count import independent, summary


def test_frozen_inputs():
    assert sha256(Path("config/cn_monthly_c1_v2.json").read_bytes()).hexdigest() == POLICY
    assert sha256(Path("config/h7_count_v1.json").read_bytes()).hexdigest() == (
        "433db1c24cc829803ff61b8e0d4f7a6a9ac50c54e78aeac8d583863fb8adfbe1")


def test_traded_day_denominators_and_eligibility():
    rates = np.full((250,5), 3.)
    states = np.ones_like(rates, int)
    states[-5:,0] = 3
    states[-6:,1] = 3
    states[:130,2] = 3
    states[:131,3] = 3
    states[-3,4] = 4
    rates[states != 1] = np.nan
    ratio, known = turnover(rates, states)
    np.testing.assert_allclose(ratio, [1,np.nan,1,np.nan,1], equal_nan=True)
    assert known.tolist() == [True,True,True,True,False]


def test_size_and_price_are_independent():
    shape = (2,200)
    ok = np.ones(shape, bool)
    close = np.full(shape, 15.)
    close[:, -1] = 26.
    x = dict(strict=ok, broad=ok, fixed=ok, good=ok, close=close,
             ep=np.tile(np.arange(200.), (2,1)), ratio=np.ones(shape),
             names=np.tile(np.arange(200).astype(str),(2,1)), floating=np.tile(np.arange(200.), (2,1)))
    arms = path(x, False, roles="ABCDE")
    assert all(arms[k][0,-1] for k in "AC")
    assert all(not arms[k][0,-1] for k in "BDE")
    assert [arms[k][0].sum() for k in "ABCDE"] == [100,100,20,20,20]
    assert difference(arms["C"],arms["E"])["slots"] == 2


def trade(i, buyer, day=None):
    t = date(2020,1,1)+timedelta(days=i)
    return dict(issuer="issuer", buyer=buyer, key=str(i), stamp=t, public=t, entry=i, eligible=True, day=day or t)


def test_do_not_recycle_buys_inside_blackout_or_from_used_pair():
    rows = [trade(i,b) for i,b in [(1,"a"),(2,"b"),(15,"c"),(22,"d"),(23,"e")]]
    raw, events = independent(rows)
    assert len(raw) == 4
    assert [i for i,_,_ in events] == [2,23]
    assert not independent([trade(1,"a"),trade(2,"a")])[1]
    assert not independent([trade(1,"a"),trade(32,"b")])[1]
    assert len(independent([trade(1,"a"),trade(31,"b")])[1]) == 1
    assert not independent([trade(1,"a",date(2019,12,1)),trade(15,"b",date(2019,12,2))])[1]


def test_overlap_discount_and_lock_contention(tmp_path):
    dates = [date(2020,1,1)]*60
    result = summary([(1,"a",1),(11,"b",2)],dates)
    assert result["effective"]["0.02"] == pytest.approx(1.98)
    with _command_lock(tmp_path,"h7") as one:
        with _command_lock(tmp_path,"h7") as two:
            assert one and not two
    with _command_lock(tmp_path,"h7") as again:
        assert again
