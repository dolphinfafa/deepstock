import pytest

from deepstock.data.store import DataQualityError

from datetime import time

from scripts.report_cn_monthly_minute_boundaries import boundaries, inside, trace


def test_endpoints_and_interior_are_distinct():
    v = inside(570*60, 630*60, [570, 571, 572, 629, 630, 900])
    assert v["literal_start"] and v["literal_end"] and not v["before"] and v["after"]
    assert v["one_after"] == [571*60] and v["one_before"] == [629*60]
    assert v["as_end"] == [572*60, 629*60] and v["as_start"] == [571*60, 572*60]
    assert v["both"] == [572*60] and not v["auction"]


@pytest.mark.parametrize("start,stop,robust", [
    (570*60, 572*60, False), (570*60-1, 572*60, False), (570*60, 572*60+1, False),
    (570*60-1, 572*60+1, True), (570*60+3, 573*60+4, False),
])
def test_second_precision(start, stop, robust):
    row = inside(start, stop, [571])
    assert bool(row["both"]) == robust


def test_no_combination_across_touching_intervals():
    spans = [(time(9, 30), time(10, 31)), (time(10, 31), time(13, 2))]
    inputs = [570, 571, 631, 632, 782]
    result = trace(boundaries(spans, inputs), inputs)
    assert result["multi"] and result["touches"] == 1 and result["literal"] and not result["robust"]
    assert not trace([], inputs)["timed"]


@pytest.mark.parametrize("start,stop,labels", [(15, 15, [575]), (15, 1, [575]), (0, 86400, [575]),
                                               (1, 50000, [700, 700]), (1, 50000, [700, 680])])
def test_bad_period(start, stop, labels):
    with pytest.raises(DataQualityError):
        inside(start, stop, labels)


def test_disagreeing_previous_boundary_is_an_error():
    span = boundaries([(time(9, 30), time(10, 30))], [570])
    with pytest.raises(DataQualityError):
        trace(span, [571])
