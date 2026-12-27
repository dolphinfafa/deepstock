"""Distinguish precision, printed zeros and exact agreement."""
import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_paired_rate_scale import printed, rates, rounded


@pytest.mark.parametrize("s,n", [("0.000000", 6), ("6.000010", 1), ("12.345600", 2), ("0.000001", 0)])
def test_printed_zeros(s, n):
    assert printed(s)[0] == n


@pytest.mark.parametrize("s", [None, "0.1234", " 0.123456", "1e-6", "-1.000000", "1.0000001"])
def test_reject_wrong_rate_format(s):
    with pytest.raises(DataQualityError):
        printed(s)


def test_half_up_and_inclusive_interval_are_separate():
    assert rounded(1, 2000000, 4) == (100, True)
    data = rates(1, 2000000, 0)
    assert data["half_four"] and data["wide"] and not data["either"]
    assert rates(1, 2000000, 50)["six"]
    assert rates(5, 1000, 500000)["both"]
