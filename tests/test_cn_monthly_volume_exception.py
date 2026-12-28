import pytest

from deepstock.data.store import DataQualityError

from datetime import time

from scripts import cn_monthly_volume_exception as v


@pytest.mark.parametrize("shares,nearest,truncated", [(1, 0, 0), (50, 0, 0), (51, 1, 0), (150, 2, 1),
                                                      (249, 2, 2), (250, 2, 2), (251, 3, 2)])
def test_original_whole_lot_formats(shares, nearest, truncated):
    assert v.lot(shares) == {"nearest": nearest, "floor": truncated}


def test_small_difference_can_disappear_at_whole_lots():
    a, b = [v.volume(q, v.print_hash(2)) for q in (170, 178)]
    assert a["nearest"] and b["nearest"] and not a["floor"] and not b["floor"]
    assert a["shares"] != b["shares"]


@pytest.mark.parametrize("q", [True, None, 0, -1, 20.5])
def test_bad_shares(q):
    with pytest.raises(DataQualityError):
        v.lot(q)


def test_two_isolated_periods_and_exact_endpoints():
    mask = hex(sum(1 << (t-570) for t in (570, 572, 573, 630, 690, 781, 900)))
    periods = [(time(9, 32), time(10, 30)), (time(13), time(14, 57))]
    r = v.interval(mask, periods)
    assert r["before_1030"] == 3 and r["inside"] == [1, 1] and r["first"] == "09:30:00"
    assert r["last"] == "15:00:00"


def test_no_extra_day_or_request(tmp_path):
    with pytest.raises(DataQualityError):
        v.path(tmp_path, v.JOBS[1][:-1]+["unselected"])
    with pytest.raises(DataQualityError):
        v.acquire(tmp_path, approval=None)
