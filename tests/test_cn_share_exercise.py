"""Public share events require correct exchange units, dates, price and denominator."""
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_share_exercise as check


def pair(day, total, floating):
    price = Decimal("25.25")
    lots = Decimal("123456.78")
    bar = dict(ts_code=check.CODE, trade_date=day, close=price, vol=lots)
    indicator = dict(ts_code=check.CODE, trade_date=day, total_share=Decimal(total) / 10000,
                     float_share=Decimal(floating) / 10000, total_mv=price * total / 10000,
                     circ_mv=price * floating / 10000, turnover_rate=check.turnover(lots, floating))
    return bar, indicator


def test_units_and_denominator_are_not_free_float():
    assert check.turnover(Decimal("101.23"), 1000000) == Decimal("1.0123")
    data = check.measure(*pair(check.LISTING, check.ORIGINAL, check.FINAL))
    assert data["label"] == "exception" and not data["old_denominator_fits"] and not data["subtract_lock_fits"]
    with pytest.raises(DataQualityError):
        check.turnover(Decimal("101.231"), 1000000)


def test_stamps_cannot_use_later_disclosures():
    for day, state in [(check.NOTICE, "pre_or_notice_day"), ("20200918", "notice_before_trading")]:
        assert check.measure(*pair(day, check.ORIGINAL, check.ORIGINAL))["label"] == state
    assert check.measure(*pair(check.REFRESH, check.FINAL, check.FINAL))["label"] == "refreshed"
    for day in ("20200921", check.REFRESH, check.QUARTERLY):
        with pytest.raises(DataQualityError):
            check.measure(*pair(day, check.ORIGINAL, check.FINAL))


def test_wrong_identity_rounding_or_turnover_is_rejected():
    bar, data = pair("20200930", check.ORIGINAL, check.FINAL)
    for patch in [dict(ts_code="000001.SZ"), dict(trade_date="20200921"), dict(turnover_rate=1),
                  dict(total_mv=data["total_mv"] + Decimal("0.000051")), dict(float_share=1000)]:
        with pytest.raises(DataQualityError):
            check.measure(bar, {**data, **patch})
    assert check.measure(bar, {**data, "circ_mv": data["circ_mv"] - Decimal("0.00005")})["max_error_fen"] == 50
