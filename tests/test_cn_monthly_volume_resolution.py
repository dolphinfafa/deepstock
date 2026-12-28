import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_volume_resolution as study
from scripts.cn_monthly_minute_source import CLOCK


def test_keep_the_unexpected_close():
    entries = [(i, int(i <= 690)*100 + int(i == 900)*3) for i in CLOCK]
    row = study.project("x", "t", entries)
    assert row["only_close"] and row["close_odd"] and row["odd_labels"] == 1 and row["odd_total"]
    assert row["shares"] == study.pin(["x", "t", 12103])
    assert row["bucket"] == study.bucket("x", "t", 19999)
    partial = study.project("x", "t", [r for r in entries if r[0] != 631])
    assert partial["grid"] == "partial" and partial["shares"] != row["shares"]


@pytest.mark.parametrize("labels,expected", [
    ((570, 870, 900), False), ((900,), False), ((690, 900), True),
    ((690, 781), False), ((690,), False),
])
def test_end_only_after_morning(labels, expected):
    values = [(i, int(i in labels)*100) for i in CLOCK]
    result = study.project("x", "t", values)
    assert result["only_close"] is expected and not result["odd_total"]


def test_bucket_identity_and_limit():
    assert study.bucket("x", "t", 9999) != study.bucket("x", "t", 10000)
    assert study.bucket("x", "t", 10000) == study.bucket("x", "t", 19999)
    assert study.bucket("x", "t", 10000) != study.bucket("x", "u", 10000)
    for v in (True, 0, -1, 100.0):
        with pytest.raises(DataQualityError):
            study.bucket("x", "t", v)


def test_no_date_or_amount_substitutions():
    entries = [(i, int(i == 690)) for i in CLOCK]
    item = study.project("x", "t", entries)
    original = study.summary("x", "t", entries)
    study.verify_values([item], ["t"], dict(observations=[original]))
    with pytest.raises(DataQualityError):
        study.verify_values([dict(item, shares="")], ["t"], dict(observations=[original]))
    with pytest.raises(DataQualityError):
        study.paired("x", "t", [(i, 1.1, 0) for i in CLOCK[1:]])
    with pytest.raises(DataQualityError):
        study.project("x", "t", [(i, 0) for i in CLOCK])
