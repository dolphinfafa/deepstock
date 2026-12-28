import pytest

from deepstock.data.store import DataQualityError


from scripts import cn_monthly_closing_intervals as audit
from scripts.cn_monthly_closing_minutes import CLOCK, ENTRIES


DAY, SYMBOL = ENTRIES[0]


@pytest.mark.parametrize("amount,expected", [(8, -1), (9, 0), (10, 0), (16, 0), (17, 1)])
def test_inclusive_endpoints(amount, expected):
    assert audit.position(amount, [9, 16]) == expected


@pytest.mark.parametrize("amount,limits", [(True, (0, 1)), (2, (3, 2)), (-1, (0, 1)), (4, (0.0, 1)), (1, (-1, 0))])
def test_malformed_comparison(amount, limits):
    with pytest.raises(DataQualityError):
        audit.position(amount, limits)


def test_retain_only_directions_and_repeated_observations():
    values = [(t, {570: 5, 896: 5, 897: 12, 900: 8}.get(t, 0)) for t in CLOCK]
    earlier = dict(audit.closing(SYMBOL, DAY, values), symbol=SYMBOL)
    limits = dict(day=DAY, symbol=SYMBOL, bounds=[[10, 20], [11, 22]])
    result = audit.check(SYMBOL, DAY, values, earlier, limits)
    assert result["comparisons"] == [[-1, -1], [0, -1], [1, 0], [1, 0], [1, 0], [1, 1]]
    assert set(result) == {"symbol", "day", "source", "limits", "comparisons"}
    with pytest.raises(DataQualityError):
        audit.check(SYMBOL, DAY, values, earlier, dict(limits, day="20200101"))
    earlier["prefix"][4] = earlier["prefix"][1]
    with pytest.raises(DataQualityError):
        audit.check(SYMBOL, DAY, values, earlier, limits)
