import pytest

from deepstock.data.store import DataQualityError

from scripts import cn_monthly_gap_reference as study


@pytest.mark.parametrize("observed,expected", [(9950, "below"), (9951, "overlap"), (10049, "overlap"), (10050, "above")])
def test_strict_endpoints(observed, expected):
    result = study.interval(observed, 400, 100, 49)
    assert result["direction"] == expected
    assert study.interval(observed, 400, 100, 50)["direction"] == "overlap"


@pytest.mark.parametrize("top,label", [(950, "above"), (951, "straddles"), (1048, "straddles"), (1049, "within")])
def test_unknown_against_largest(top, label):
    out = study.interval(9000, top, 100, 49)
    assert out["largest"] == label and out["certain"] == [1, 5] and out["possible"] == [1, 5, 10]


def test_interval_truth_table_and_strict_thresholds():
    for width in (49, 50):
        for observed in (19, 25, 49, 50, 51, 75, 99, 101, 148):
            refs = range(200-width, 201+width)
            result = study.interval(observed, 10, 2, width)
            assert result["direction"] == "below"
            for p in study.PERCENT:
                tests = [100*(d-observed) > p*d for d in refs]
                assert all(tests) == (p in result["certain"])
                assert any(tests) == (p in result["possible"])


@pytest.mark.parametrize("parts", [(100, 1, 2, 51), (1, 2, 4, 49), (4, 1, 0, 50), (10, 1, True, 50)])
def test_shares_only(parts):
    with pytest.raises(DataQualityError):
        study.interval(*parts)


def test_no_estimation_when_display_absent():
    bars = [(t, int(t >= 632)) for t in study.CLOCK if t != 631]
    item = study.observe("x", "d", bars, printed={})
    assert item["missing"] == [631] and item["ranges"] == [] and item["printed"] is None
    with pytest.raises(DataQualityError):
        study.observe("x", "d", bars[1:], printed={})
    with pytest.raises(DataQualityError):
        study.jobs([])
