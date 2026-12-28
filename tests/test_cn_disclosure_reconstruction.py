"""Synthetic point-in-time tests. No actual market prices or filing bytes."""
from dataclasses import FrozenInstanceError, replace

import pytest

from deepstock.data.store import DataQualityError
from deepstock.research.portfolio.adapters.cn_disclosures import (
    WINDOWS, detached, rate_fits, reconstruct, source_for,
)


def example(i, day=None):
    w = WINDOWS[i]
    key = dict(ts_code=w.symbol, trade_date=day or w.last)
    full = 457884577 if i == 3 else w.issued
    cap = full if i == 0 else w.floating
    unit = 10 if i in (1, 2) else 1
    bar = dict(key, close=1., vol=w.floating / 100)
    basic = dict(key, total_share=unit*full/10000, float_share=unit*cap/10000,
                 total_mv=full/10000, circ_mv=cap/10000, turnover_rate=100.)
    return bar, basic


@pytest.mark.parametrize("i,fields", [(0, ("float_share", "circ_mv")), (1, ("float_share", "total_share")),
                                      (2, ("float_share", "total_share")), (3, ("total_share", "total_mv"))])
def test_detached_proposals(i, fields):
    bar, raw = example(i)
    cut = bar["trade_date"]
    old = raw.copy()
    p = reconstruct(bar, raw, as_of=cut)
    assert p.changes == fields
    result = detached(bar, raw, p, as_of=cut)
    assert result["turnover_rate"] == raw["turnover_rate"]
    assert result["float_share"] == result["circ_mv"] == WINDOWS[i].floating/10000
    assert result["total_share"] == result["total_mv"] == WINDOWS[i].issued/10000
    assert raw == old and result is not raw
    with pytest.raises(FrozenInstanceError):
        p.day = "20100812"
    with pytest.raises(DataQualityError):
        detached(bar, raw, replace(p, after=p.before), as_of=cut)
    with pytest.raises(DataQualityError):
        detached(bar, result, p, as_of=cut)
    with pytest.raises(DataQualityError):
        detached(bar, raw, p, as_of="20201231")


@pytest.mark.parametrize("i,later", [(0, "20140417"), (2, "20200820")])
def test_same_day_and_future(i, later):
    w = WINDOWS[i]
    bar, raw = example(i, w.first)
    assert reconstruct(bar, raw, as_of=w.published) is None
    assert reconstruct(bar, raw, as_of=later).source == w
    with pytest.raises(DataQualityError):
        reconstruct(bar, raw, as_of="20130101")


@pytest.mark.parametrize("symbol,day", [
    ("002563.SZ", "20140415"), ("002563.SZ", "20140704"), ("002563.SZ", "20150312"),
    ("002862.SZ", "20200701"), ("002862.SZ", "20200825"), ("603882.SH", "20200918"),
    ("603882.SH", "20200921"), ("603882.SH", "20200926"), ("603882.SH", "20201021"),
    ("603882.SZ", "20201020"),
])
def test_no_application_outside_date_or_identity(symbol, day):
    assert source_for(symbol, day) is None


@pytest.mark.parametrize("field,bad", [
    ("float_share", 0), ("total_share", True), ("total_mv", float("nan")), ("circ_mv", 22),
    ("total_share", "67000"), ("turnover_rate", 100.00001), ("trade_date", "20200917"),
    ("ts_code", "000033.SZ"), ("turnover_rate", 5.1),
])
def test_unverified_row(field, bad):
    bar, raw = example(0)
    with pytest.raises(DataQualityError):
        reconstruct(bar, {**raw, field: bad}, as_of=bar["trade_date"])


@pytest.mark.parametrize("i", range(4))
def test_wrong_quote_or_unavailable_as_of(i):
    bar, raw = example(i)
    for change in [dict(close=1.001), dict(close=1.02), dict(vol=0), dict(vol=0.001)]:
        with pytest.raises(DataQualityError):
            reconstruct(dict(bar, **change), raw, as_of=bar["trade_date"])
    with pytest.raises(DataQualityError):
        reconstruct(bar, raw, as_of="20201301")


def test_positive_half_up_uses_exact_shares():
    assert rate_fits(35, 1, 70000000)
    assert not rate_fits(105, 1, 70000000)
    assert rate_fits(105, 2, 70000000)
