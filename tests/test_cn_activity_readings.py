"""Check the distinction between evidence of an empty interval and insufficient data."""
from datetime import time

import pytest

from deepstock.data.store import DataQualityError
from scripts import report_cn_activity as activity


def test_only_complete_grids_can_support_exact_volume():
    v = dict.fromkeys(activity.STAMPS, 0)
    v["1035"] = 100
    x = activity.volume_checks(v, "1E+2")
    assert x["comparison"] == "complete_equal" and x["opening"] == "explicit_zero_then_positive"
    assert x["early_zeros"] == 12 and x["first"] == "1035"
    assert activity.volume_checks(v, "100.01")["comparison"] == "complete_different"
    v.pop("0935")
    v["1000"] = None
    y = activity.volume_checks(v, "100")
    assert y["early_zeros"] == 10 and y["early_missing"] == y["early_blanks"] == 1
    assert y["comparison"] == "partial_equal" and y["opening"] == "incomplete_then_positive"
    assert activity.volume_checks({"1030": None}, "100")["shares_observed"] is None
    assert activity.volume_checks({}, "100")["comparison"] == "no_observations"
    assert activity.volume_checks({"1030": 0}, "100")["comparison"] == "partial_different"
    assert activity.volume_checks({"1030": 13}, "100")["opening"] == "at_1030_only"
    v["1025"] = 1
    assert activity.volume_checks(v, "101")["opening"] == "before_1030"
    for bad in [{"1000": -1}, {"1000": True}, {"1200": 100}]:
        with pytest.raises(DataQualityError):
            activity.volume_checks(bad, "100")


def test_time_boundary_is_separate_from_interior_or_partial_overlap():
    v = dict.fromkeys(activity.STAMPS, 0)
    v.update({"0935": 1, "1030": 2, "1035": 3, "1305": 5})
    x, = activity.boundaries(v, [(time(9, 30), time(10, 30))])
    assert x["boundary"] == dict(positive=2, zeros=0, bins=2)
    assert x["interior"] == dict(positive=0, zeros=10, bins=10) and x["straddling"]["bins"] == 0
    v.pop("1000")
    v["0945"] = None
    y, z = activity.boundaries(v, [(time(9, 31), time(10, 31)), (time(11, 25), time(13, 5))])
    assert y["straddling"] == dict(positive=2, zeros=0, bins=2)
    assert y["interior"] == dict(positive=1, zeros=8, bins=11)
    assert z["boundary"] == dict(positive=1, zeros=1, bins=2) and z["interior"]["bins"] == 0
    assert activity.boundaries(v, None) == []
    review = activity.review_bounds([dict(boundaries=[x]), dict(boundaries=[y, z]), dict(boundaries=[])])
    assert review["interior_all_zero"] == 1 and review["interior_positive"] == 1
    assert review["timed"] == 2 and review["boundary_positive"] == 2 and review["no_intervals"] == 1
    with pytest.raises(DataQualityError):
        activity.boundaries(v, [(time(13), time(10))])


def test_control_and_target_records_do_not_infer_a_fill():
    bins = dict.fromkeys(activity.STAMPS, 0)
    bins["1035"] = 123
    rows = [dict(activity=activity.volume_checks(sample, "123"), boundaries=[]) for sample in
            (bins, {}, {"1035": 123}, {"1030": 123}, {"1305": 123}, {"0935": 123}, {"1105": 123})]
    out = activity.assess(rows)
    assert out["complete"] == 1 and out["empty"] == 1 and out["corroborated_1035"] == 1
    assert out["first"] == {"1035": 2, "none": 1, "1030": 1, "afternoon": 1, "0935": 1, "1040_to_1130": 1}
    assert not {"eligible", "executable", "fill", "signal"}.intersection(out)

def test_missing_request_has_no_observations_and_no_timing_evaluation():
    unrequested = dict(activity=None, boundaries=None)
    empty = dict(activity=activity.volume_checks({}, "100"), boundaries=[])
    x = activity.assess([unrequested, empty])
    assert x["days"] == 2 and x["requested"] == x["unrequested"] == x["empty"] == 1
    assert x["first"] == {"none": 1} and x["intervals"] == {"no_intervals": 1}
    assert not activity.assess([unrequested])["intervals"]

def test_first_bin_is_retained_separately_from_later_resumption_and_gaps():
    bins = dict.fromkeys(activity.STAMPS, 0)
    bins.update({"0935": 37, "1005": 14, "1500": 343})
    x = activity.window_shape(bins, "4E+2")
    assert x == dict(positive_count=3, endpoints=["0935", "1005", "1500"], zeros_after_first=5,
                     discrepancy_shares="-6")
    row = dict(shape=x, kind="delayed_open", activity=activity.volume_checks(bins, "4E+2"))
    assert activity.profiles([row])["windows"]["delayed_open"] == {"0935_1005_1500_all": 1}
    assert activity.window_shape({"0935": 1, "1005": 2}, "3") is None
    assert activity.window_shape(dict(bins, **{"0945": None}), "394") is None
    assert activity.window_shape(dict.fromkeys(activity.STAMPS, 0), "400")["zeros_after_first"] is None
    with pytest.raises(DataQualityError):
        activity.profiles([dict(row, shape=dict(x, discrepancy_shares="0"))])
