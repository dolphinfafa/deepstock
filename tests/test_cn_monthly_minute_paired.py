import pytest

from deepstock.data.store import DataQualityError

from datetime import time

from scripts.report_cn_monthly_minute_paired import clock, cuts


@pytest.mark.parametrize("a,b,plain,merged", [
    ([570, 631], [571, 631], False, True), ([570, 571, 631], [571, 631], True, True),
    ([570, 632], [632], True, False), ([630, 631], [631], False, False),
    ([631, 690], [631, 690], True, True), ([630, 898], [631, 898], False, False),
])
def test_only_the_prespecified_union(a, b, plain, merged):
    result = clock(a, b)
    assert result["literal"] == plain and result["merged"] == merged
    assert result["active_agrees"] == ((a[0] < 630) == (b[0] < 630))


@pytest.mark.parametrize("a,b", [([], [571]), ([570], []), ([570], [570]), ([569], [571]),
                                ([700], [571]), ([650], [571, 571]), ([571, 570], [571])])
def test_different_grid_is_rejected(a, b):
    with pytest.raises(DataQualityError):
        clock(a, b)


def test_no_automatic_minute_shift():
    result = clock([630, 631, 898, 900], [631, 900])
    assert result["with_union"] == result["differences"] == [630, 898]
    assert not result["ten_thirty"] and result["active_agrees"]
    assert not result["joint_start"] and result["identical_last"]


def test_no_optimistic_partial_minute():
    period = [(time(9, 30), time(10, 31))]
    result = cuts(period, [571, 631, 632])
    assert result["literal"] and not result["robust"] and result["end"] == 1
    assert not result["begin"] and result["after"] == 1
    assert not cuts(None, [571])["periods"]
