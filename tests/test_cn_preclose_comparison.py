"""Daily and earlier raw references must remain separate."""
from decimal import Decimal

import pytest

from deepstock.data.store import DataQualityError
from scripts.report_cn_preclose import earlier, position


def test_different_bases_for_two_limits_are_not_a_valid_pair():
    reading = position(1000, Decimal("1000.0"), "integer", 1100, 927, 1030)
    assert reading["mixed"]["10"] == dict(today_upper=True, today_lower=False)
    assert reading["same"] and not reading["prior_agrees"]
    assert reading["pair"] == reading["prior"] == "unexplained"
    assert reading["neighbours"] == []


def test_no_rounding_or_bridging():
    assert not position(1000, Decimal("999.9"), "fractional", 1100, 900, None)["same"]
    assert position(1000, None, "missing", 1100, 900, None)["pair"] is None
    assert position(1000, 1000, "integer", 1440, 560, 1000)["symmetric44"]
    assert position(1000, 1000, "integer", 1101, 901, 1000)["neighbours"] == [[10, 1]]
    with pytest.raises(DataQualityError):
        position(1000, Decimal("999.9"), "integer", 1100, 900, 1000)
    days = ["20141203", "20141204", "20141205"]
    listed = {"600182.SH": "20141203"}
    assert earlier(days[-1], "600182.SH", days, listed, lambda d, k: {}) is None
    with pytest.raises(DataQualityError):
        earlier(days[-1], "600182.SH", days, listed, lambda d, k: {"600182.SH": {"trade_date": days[0]}})
