"""Two observed endpoints constrain a half-open intersection, including the exact half-fen edges."""
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_band_pairs as pairs


def rounded(value, pct):
    return int((Decimal(value) * pct / 100).to_integral_value(rounding=ROUND_HALF_UP))


@pytest.mark.parametrize("width", [5, 10])
def test_whole_fen_feasibility_against_finite_enumeration(width):
    actual = {(rounded(i, 100 + width), rounded(i, 100 - width)) for i in range(1, 350)}
    for ref in range(11, 300):
        upper, lower = rounded(ref, 100 + width), rounded(ref, 100 - width)
        for a, b in [(0, 0), (0, -1), (-1, 0), (1, 0), (0, 1), (2, 2), (-2, -1)]:
            if upper + a <= lower + b:
                continue
            fit = pairs.fits(upper + a, lower + b, ref, width)
            assert fit["integer"] == ((upper + a, lower + b) in actual)
            assert fit["exact"] == (a == b == 0)
            assert fit["upper"] == (a == 0) and fit["lower"] == (b == 0)
            assert not fit["integer"] or fit["feasible"]
            assert not fit["exact"] or fit["rounds_to_daily"]


@pytest.mark.parametrize("width", [5, 10])
def test_fractional_feasibility_and_daily_rounding(width):
    # Hit every boundary and one interior point of each cell independently.
    fine = set()
    for pct in (100 + width, 100 - width, 100):
        fine |= {Fraction(100 * v + 50, pct) for v in range(70)}
    ends = sorted(fine)
    fine |= {(x + y) / 2 for x, y in zip(ends, ends[1:])}
    feasible, triples = set(), set()
    for ref in fine:
        u, l, d = ((ref * n + 50) // 100 for n in (100 + width, 100 - width, 100))
        feasible.add((u, l))
        triples.add((u, l, d))
    for high in range(3, 55):
        for low in range(max(1, high - 16), high):
            for check in [(high + low) // 2, (high + low + 1) // 2, high]:
                out = pairs.fits(high, low, check, width)
                assert out["feasible"] == ((high, low) in feasible)
                assert out["rounds_to_daily"] == ((high, low, check) in triples)


@pytest.mark.parametrize("args", [(12, 11, 0, 10), (1, 2, 1, 5), (5, 1, True, 5), (5, 1, 3, 20)])
def test_out_of_contract(args):
    with pytest.raises(DataQualityError):
        pairs.fits(*args)


def test_keep_raw_reference_states_separate():
    bar = dict(pre_close=10.05)
    pair = dict(pre_close=Decimal("10.0500"), up_limit=Decimal("11.06"), down_limit=Decimal("9.05"))
    assert pairs.limits(bar, pair)["same"] and pairs.limits(bar, pair)["method"] == "pct10"
    for raw, expected in [(None, "missing"), (0, "nonpositive"), (Decimal("10.051"), "fractional")]:
        v = pairs.limits(bar, dict(pair, pre_close=raw))
        assert not v["same"] and v["method"] == "reference_" + expected
    with pytest.raises(DataQualityError):
        pairs.price(10.05)
    assert pairs.limits(bar, dict(pair, down_limit=Decimal("9.0499")))["method"] == "sub_fen_observation"


def test_prior_even_when_a_newer_price_would_fit():
    before = dict(reference="same", symbol="600012.SH", prior_day="20141204")
    pair = dict(ts_code=before["symbol"], up_limit=Decimal(11), down_limit=Decimal(9))
    old = dict(pair, trade_date="20141204")
    for value, tag in [(None, "missing"), (old, "both"), (dict(old, down_limit=8.9), "upper")]:
        assert pairs.nearby(before, value, pair, "20141205", "20141204") == tag
    for bad in [dict(old, ts_code="600013.SH"), dict(old, trade_date="20141203"), dict(old, trade_date="20141208")]:
        with pytest.raises(DataQualityError):
            pairs.nearby(before, bad, pair, "20141205", "20141204")
    for key in ["listing", "unavailable"]:
        assert pairs.nearby(dict(before, reference=key), old, pair, "20141205", None) == key
