"""A source date strictly inside a rolling window is not an earlier daily publication."""
import pytest

from deepstock.data.store import DataQualityError


from scripts.report_cn_monthly_document_dates import CATEGORIES, pin, stage, tally, window


@pytest.mark.parametrize("date,tag", [
    ("01", "prior"), ("03", "between"), ("04", "on_cutoff"), ("05", "subsequent"), (None, "unresolved"),
])
def test_chronology(date, tag):
    assert stage("02", "04", date) == tag
    with pytest.raises(DataQualityError):
        stage("04", "02", date)


def test_overlapping_questions_and_short_controls():
    rows = [dict(dated=[[0, 0, "prior"], [1, 19, "between"], [2, 20, "on_cutoff"], [3, 249, "on_cutoff"]]),
            dict(dated=[[1, 10, "between"]]), dict(dated=[[0, 0, "unresolved"]])]
    result = tally(rows, 250)
    assert result["distinct"] == 3 and result["uses"] == 6
    assert result["missing_by_close"] == 2 and result["only_between"] == 1
    assert result["windows"]["on_cutoff"] == 1 and result["labels"]["on_cutoff"] == 2
    assert tally(rows, 20)["missing_by_close"] == 1
    assert tally(rows, 1)["uses"] == 2
    with pytest.raises(DataQualityError):
        tally(rows, 19)
    with pytest.raises(DataQualityError):
        tally([dict(dated=[[1, 0, "same"]])], 20)


ROW = dict(issuer="A", cutoff="04", window=[[0, 1]], normal=True)
DATE = dict(issuer="A", day="02", earliest="03", clock="later")
CLOCKS = {k: [int(k == "later"), int(k == "later"), 0] for k in CATEGORIES}
OLD = dict(source=pin(ROW), clocks=CLOCKS)
DAYS = {"02": 0, "04": 1}


def test_window_requires_original_clock_distance_and_document():
    out = window(ROW, [DATE], DAYS, OLD, True)
    assert out["dated"] == [[0, 1, "between"]] and out["single"]
    for field in (dict(issuer="B"), dict(earliest=None), dict(clock="same_day"), dict(earliest="01")):
        with pytest.raises(DataQualityError):
            window(ROW, [dict(DATE, **field)], DAYS, OLD, True)
    for changed in (dict(source=""), dict(clocks={})):
        with pytest.raises(DataQualityError):
            window(ROW, [DATE], DAYS, dict(OLD, **changed), True)


@pytest.mark.parametrize("data", [[], [[0, 1], [0, 1]], [[-1, 1]], [[0, -1]], [[1, 1]], [[0, 0]]])
def test_window_bad_join(data):
    row = dict(ROW, window=data)
    with pytest.raises(DataQualityError):
        window(row, [DATE], DAYS, dict(OLD, source=pin(row)), False)
