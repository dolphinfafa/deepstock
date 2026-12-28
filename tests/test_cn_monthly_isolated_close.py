import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_isolated_close as study
from scripts.cn_monthly_minute_source import CLOCK


def test_control_and_one_uptick_at_close_are_distinct():
    orig = [(t, int(t <= 690 or t == 900)) for t in CLOCK]
    sec = [(t, int(t <= 690), 0) for t in CLOCK[1:]]
    a = study.primary("s", "d", orig)
    b = study.secondary("s", "d", sec)
    assert a["afternoon"] == 1 and a["afternoon_first"] == a["last"] == 900
    assert b["afternoon"] == 0 and b["afternoon_first"] is None and b["last"] == 690
    assert a["morning_last"] == b["morning_last"] == 690
    assert b["paused"] == b["afternoon_paused"] == 0


def test_no_pause_means_no_stated_pause():
    data = [(t, int(t <= 690), 1 if t >= 781 else 0) for t in CLOCK[1:]]
    assert study.secondary("s", "d", data)["afternoon_paused"] == 120
    assert study.secondary("s", "d", data)["paused_active"] == 0


@pytest.mark.parametrize("entries", [[], [(570, 0)], [(570, 1), (710, 1)]])
def test_unknown_hours_or_absence(entries):
    with pytest.raises(DataQualityError):
        study.labels(entries)


def test_fixed_size_and_private_owner(tmp_path):
    assert sum(row[2] for row in study.SAMPLE) == 169246589
    with pytest.raises(DataQualityError):
        study.capture(tmp_path, None)
