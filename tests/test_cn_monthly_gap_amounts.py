from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_gap_amounts as study


def case(amount, public, measured="10000", **kwargs):
    def token(unit, value):
        return study.token("x", "20120306", unit, Decimal(value))
    item = dict(symbol="x", day="20120306", main=True, printed=token("hundreds", public), measured=token("yuan", measured),
                time_conflicts=[], zero_shares=0, zero_amount=0, minutes=240,
                ranges={k: dict(direction="overlap") for k in ("nearest", "floor")})
    old = dict(symbol="x", day="20120306", main=True, label="confirmed", question="20120306", slot=2, normal=True,
               first=632, test=dict(direction="overlap"))
    item.update(kwargs)
    row = dict(ts_code="x", trade_date="20120306", vol=10, amount=amount)
    return study.compare(item, old, row, 1000, 1000)


def test_multiple_interpretations_and_no_cross_checks():
    exact = case(10.0, 100)
    assert exact["exact"] and exact["closest"] and exact["floor"] and not exact["ties"]
    assert case(10.049, 100)["closest"]
    assert case(10.051, 101)["closest"] and not case(10.051, 101)["floor"]
    assert case(10.099, 100)["floor"] and not case(10.099, 100)["closest"]
    different = case(10.0, 102)
    assert not different["results"] and study.profile([different])["neither"] == 1


def test_public_lower_endpoint_not_unconditionally_nearest():
    lower = case(10.05, 100)
    assert lower["ties"] and lower["even"] and not lower["half_up"]
    lower_odd = case(10.15, 101)
    assert lower_odd["ties"] and lower_odd["floor"] and not lower_odd["closest"]
    assert "nearest" not in lower_odd["results"]
    assert case(10.15, 102)["half_up"] and case(10.15, 102)["even"]


@pytest.mark.parametrize("amount", [-3, 0, "NaN", "Infinity"])
def test_invalid_daily(amount):
    with pytest.raises(DataQualityError):
        case(amount, 100)


def test_inconsistent_pair_or_clock():
    for fields in [dict(day="20120307"), dict(symbol="y"), dict(main=False), dict(minutes=241),
                   dict(zero_shares=1), dict(time_conflicts=[830, 830], zero_shares=2)]:
        with pytest.raises(DataQualityError):
            case(10, 100, **fields)
    tests = study.profile([case(10, 100), case(10.15, 101), case(10.15, 102)])
    assert tests["nearest"]["checked"] == tests["truncated"]["checked"] == 2
