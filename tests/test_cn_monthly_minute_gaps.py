import pytest

from deepstock.data.store import DataQualityError

from scripts.cn_monthly_minute_gaps import CLOCK, counts, detail, pin, publish


SYMBOL, DAY = "600039.SH", "20120306"


def sample(skip=None):
    return [(t, 100 if t == 632 else 300 if t == 900 else 0) for t in CLOCK if t != skip]


def test_historical_missing_stamp_and_counterfactuals_retain_no_amounts():
    result = detail(SYMBOL, DAY, sample(631))
    assert result["omitted"] == [631] and result["variants"]["auction"] == []
    assert result["variants"]["first"] == [pin([SYMBOL, DAY, x]) for x in (300, 500)]
    assert result["variants"]["last"] == [pin([SYMBOL, DAY, x]) for x in (100, 700)]
    assert set(result) == {"day", "source", "omitted", "variants"}


@pytest.mark.parametrize("skip", [570, 630, 631, 690, 781, 899, 900, None])
def test_exact_clock(skip):
    result = detail(SYMBOL, DAY, sample(skip))
    assert result["omitted"] == ([] if skip is None else [skip])
    assert (result["variants"]["auction"] is None) is (skip == 570)
    if skip == 900:
        assert result["variants"]["last"] == result["variants"]["first"]


@pytest.mark.parametrize("values", [[], [(630, 0)], [(630, 1), (630, 2)], [(631, 2), (630, 1)], [(780, 2)]])
def test_no_ambiguous_clock(values):
    with pytest.raises(DataQualityError):
        detail(SYMBOL, DAY, values)


def test_missing_security_not_an_empty_day(tmp_path):
    row = detail(SYMBOL, DAY, sample(631))
    packet = dict(records=[dict(observations=[row, dict(day="20120131", source="a")])])
    result = counts(packet)
    assert result["observed"] == 1 and result["labels"] == {631: 1}
    with pytest.raises(DataQualityError):
        publish(tmp_path, packet)
