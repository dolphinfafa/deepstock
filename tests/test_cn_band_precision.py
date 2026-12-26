"""Separate arithmetic sensitivity from official limits and execution."""
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_band_precision as band


def test_integer_arithmetic_matches_independent_decimal_rounding():
    for ref in range(1, 2001):
        for pct in (110, 90, 105, 95, 120, 80, 144, 64):
            want = int((Decimal(ref) * pct / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
            assert band.rounded(ref, pct) == want
    assert band.as_fen(11.06) == 1106 and band.as_fen(None) == 0 and band.as_fen(1.001) == -1
    for bad in (float("nan"), True, "12.34"):
        with pytest.raises(DataQualityError):
            band.as_fen(bad)


@pytest.mark.parametrize("base,up,lo,case", [(1005, 1106, 904, "size10"), (1010, 1061, 959, "size5")])
def test_change_size_and_direct_endpoint_rounding_remain_distinct(base, up, lo, case):
    assert band.compare(base, up, lo) == (case, (up, lo + 1))
    assert band.compare(base, up, lo + 1)[0] in {"pct5", "pct10"}
    counts = Counter()
    for value in (up, lo, lo + 1, up + 1):
        observed = band.examination(dict(open=value / 100, pre_close=base / 100),
                                    dict(up_limit=up / 100, down_limit=lo / 100))
        band.note(counts, *observed)
    assert counts["edge_changed"] == counts["edge_agreement"] == 2
    assert counts["lower_to_below"] == 1 and counts["inside_to_lower"] == 1
    assert counts["on_upper"] == 1 and counts["on_lower"] == 1 and counts["above"] == 1


def test_ambiguous_wide_and_ordinary_pairs_do_not_create_flags():
    assert band.compare(10, 11, 9) == ("ambiguous", None)
    assert band.compare(1500, 10000000, 1) == ("wide_pair", None)
    assert band.compare(1500, 10000000, 2) == ("unexplained", None)
    assert band.compare(1000, 1440, 640) == ("day", (1440, 640))
    assert band.compare(1000, 1200, 800) == ("call", (1200, 800))
    assert band.compare(-1, 1200, 800) == ("sub_fen_reference", None)
    assert band.compare(0, 1200, 800) == ("missing_reference", None)
    with pytest.raises(DataQualityError):
        band.examination(dict(open=1.001, pre_close=1), dict(up_limit=1.1, down_limit=.9))

def test_sub_fen_provided_limit_is_retained_without_rounding():
    x = band.examination(dict(open=.1, pre_close=.2), dict(up_limit=.22, down_limit=.001))
    assert x == ("sub_fen_observation", "inside", None)
    with pytest.raises(DataQualityError):
        band.examination(dict(open=.1, pre_close=.2), dict(up_limit=.001, down_limit=.18))
