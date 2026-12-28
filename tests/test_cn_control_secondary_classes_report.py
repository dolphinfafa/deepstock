"""The printed effective date and filing date represent different clocks."""
import pytest

from deepstock.data.store import DataQualityError

from scripts import report_cn_control_secondary_classes as check


def test_wait_for_both_dates():
    first = {"20131231": {"first": [0]}}
    assert check.timing("20140418", first, "first") == "later"
    assert check.timing("20140419", first, "first") == "same_day"
    assert check.timing("20140420", first, "first") == "earlier"
    release = {"20140311": {"first": [1]}}
    assert check.timing("20140310", release, "first") == "later"
    assert check.timing("20140311", release, "first") == "same_day"
    assert check.timing("20140312", {}, "first") == "none"


def test_all_fixed_comparisons_required():
    shape = {d: {"tests": {"sum": {"markers": {str(i): i for i in range(-10, 11)}}}} for d in check.DATED}
    assert len(check.targets(shape, "sum")) == 147
    del shape["20140311"]["tests"]["sum"]["markers"]["9"]
    with pytest.raises(DataQualityError):
        check.targets(shape, "sum")
