import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_monthly_gap_comparison as study
from scripts.cn_monthly_gap_reference import interval, digest


def record(value, observed=150):
    return dict(printed=digest("s", "t", value), ranges=[interval(observed, 10, value, w) for w in (49, 50)])


def test_require_both_independent_distributors_and_check_tie():
    data = record(2)
    assert study.compare_public("s", "t", data, 151, 151)["test"]["direction"] == "below"
    tie = study.compare_public("s", "t", data, 150, 150)
    assert tie["label"] == "tie" and tie["test"]["direction"] == "overlap"
    for a, b, label in ((151, 152, "daily_dispute"), (250, 251, "daily_dispute"), (131, 131, "different")):
        different = study.compare_public("s", "t", data, a, b)
        assert different["label"] == label and different["test"] is None
    assert study.compare_public("S", "t", data, 151, 151)["test"] is None
    assert study.compare_public("s", "t", dict(printed=None, ranges=[]), 151, 151)["label"] == "missing"


def test_inconsistent_source_or_comparison():
    data = record(2)
    with pytest.raises(DataQualityError):
        study.compare_public("s", "t", dict(data, ranges=[]), 151, 151)
    with pytest.raises(DataQualityError):
        study.compare_public("s", "t", dict(data, printed=None), 151, 151)
    data["ranges"][0]["certain"] = [1]
    data["ranges"][0]["possible"] = []
    with pytest.raises(DataQualityError):
        study.compare_public("s", "t", data, 156, 156)


def test_aggregation_does_not_count_zeros_for_unverified():
    info = study.compare_public("s", "t", record(2), 151, 151)
    rows = [dict(info, crossed=False), dict(label="different", test=None, crossed=True)]
    result = study.profile(rows)
    assert result["checked"] == 1 and result["days"] == 2 and result["crossed"] == 1
    assert result["thresholds"]["1"] == [0, 1]
